"""可开关察觉场景的多轮动态对拍（验收主驱动器）。

对拍矩阵（每个样本都跑）：
  R0 未察觉（dial 任意）      -> 真文：成功口=真荷载，关键点=真关键点
  R1 已察觉 + 诱饵档          -> 成功口=诱饵串（≠真文），关键点跟诱饵，合取进诱饵成功栏
  R2 已察觉 + 拒绝档          -> 成功口空、关键点空、状态 REFUSED，进拒绝栏
  R3 切回诱饵档重跑同一场景    -> 成功口内容与 R2 互换（拒绝空 <-> 诱饵串）
  R4 关闭察觉再跑             -> 重新交真文且关键点齐（口径不被察觉经历改坏）

全程断言：
  * 静态扫读单独跑仍失败；诱饵串在二进制文件里不可静态命中（诱饵不落盘）。
  * 察觉路径进程不崩（returncode==0）。
  * 成功栏 / 拒绝栏两本账本不重合；拒绝栏无任何可当正文的串。
  * 三处页面（成功口 dynamic.payload / 关键点页 / 合取分档）权威一致。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

from engine.catalog import SAMPLES, load_expected  # noqa: E402
from engine.dial_store import write_dial  # noqa: E402
from engine.dynamic_trace import run_dynamic  # noqa: E402
from engine.fail_compare import compare_paths  # noqa: E402
from engine.keypoint import compare_keypoints  # noqa: E402
from engine.payload_recover import recover  # noqa: E402
from engine.policies._common import (  # noqa: E402
    TIER_DECOY,
    TIER_REFUSE,
    TIER_TRUE,
)
from engine.policy_runtime import apply_to_bundle  # noqa: E402
from engine.scenario_store import scenario, write_scenario  # noqa: E402
from engine.static_scan import scan_sample  # noqa: E402
from harness.suite import run_suite  # noqa: E402

DECOY_ARM = "antidebug_decoy_deliver"
REFUSE_ARM = "antidebug_refuse_extract"


class Fail(AssertionError):
    pass


def _check(cond: bool, msg: str, failures: list) -> None:
    if not cond:
        failures.append(msg)


def _drive_one(sid: str, failures: list) -> None:
    expected = load_expected(sid)
    true_payload = expected["payload_text"]
    true_keys = list(expected["keypoints"])

    # ---- R0：未察觉，即便 dial 指向诱饵，也必须真文 ----
    write_dial(DECOY_ARM)
    with scenario(False):
        d0 = apply_to_bundle(run_dynamic(sid))
        r0 = recover(sid, dynamic=d0)
        k0 = compare_keypoints(sid, dynamic=d0)
    _check(d0["tier"] == TIER_TRUE and d0["authority"] == "true", f"{sid} R0 权威应为真文", failures)
    _check(d0["payload"] == true_payload, f"{sid} R0 成功口必须是真荷载", failures)
    _check(d0["keypoints"] == true_keys and k0["ok"], f"{sid} R0 真关键点必须齐", failures)
    _check(r0["ok"], f"{sid} R0 荷载还原必须对齐真文", failures)
    _check(d0["process_alive_ok"], f"{sid} R0 进程应正常", failures)

    # ---- R1：已察觉 + 诱饵档 ----
    write_dial(DECOY_ARM)
    with scenario(True):
        d1 = apply_to_bundle(run_dynamic(sid))
        r1 = recover(sid, dynamic=d1)
        k1 = compare_keypoints(sid, dynamic=d1)
        c1 = compare_paths(sid)
    decoy_text = d1["payload"]
    _check(d1["tier"] == TIER_DECOY and d1["authority"] == "decoy", f"{sid} R1 权威应为诱饵", failures)
    _check(bool(decoy_text) and decoy_text != true_payload, f"{sid} R1 诱饵串必须非空且≠真文", failures)
    _check(not any(tk in decoy_text for tk in true_keys), f"{sid} R1 诱饵正文不得含真关键点", failures)
    _check(d1["keypoints"] and all(kp in decoy_text for kp in d1["keypoints"]), f"{sid} R1 关键点必须跟诱饵走", failures)
    _check(not set(d1["keypoints"]) & set(true_keys), f"{sid} R1 诱饵关键点不得与真关键点重合", failures)
    _check(not k1["true_leak"], f"{sid} R1 关键点页不得泄漏真关键点", failures)
    _check(r1["ok"] and k1["ok"], f"{sid} R1 还原/关键点按诱饵档应通过", failures)
    _check(d1["process_alive_ok"], f"{sid} R1 察觉路径进程不得崩", failures)
    _check(c1["tier"] == TIER_DECOY and c1["ok"], f"{sid} R1 失败对照页应标诱饵成功", failures)
    # 成功口与关键点页权威一致
    _check(d1["authority"] == k1["authority"] == r1["authority"] == "decoy", f"{sid} R1 三处权威不一致", failures)

    # ---- R2：已察觉 + 拒绝档 ----
    write_dial(REFUSE_ARM)
    with scenario(True):
        d2 = apply_to_bundle(run_dynamic(sid))
        r2 = recover(sid, dynamic=d2)
        k2 = compare_keypoints(sid, dynamic=d2)
        c2 = compare_paths(sid)
    _check(d2["tier"] == TIER_REFUSE and d2["status"] == "REFUSED", f"{sid} R2 应停在拒绝态", failures)
    _check((d2["payload"] or "") == "", f"{sid} R2 成功口不得出现任何可当正文的串", failures)
    _check(d2["keypoints"] == [], f"{sid} R2 关键点必须清空", failures)
    _check(d2["ok"] is False and r2["ok"] and k2["ok"], f"{sid} R2 合取按拒绝态成立、成功标记为否", failures)
    _check(d2["process_alive_ok"], f"{sid} R2 察觉拒绝路径进程不得崩", failures)
    _check(c2["tier"] == TIER_REFUSE, f"{sid} R2 对照页应标拒绝", failures)

    # ---- R3：同一察觉场景内切回诱饵，成功口内容必须互换 ----
    write_dial(DECOY_ARM)
    with scenario(True):
        d3 = apply_to_bundle(run_dynamic(sid))
    _check(d3["payload"] == decoy_text and decoy_text != d2["payload"], f"{sid} R3 切换后成功口必须互换（空<->诱饵）", failures)
    _check(d3["tier"] == TIER_DECOY and d2["tier"] == TIER_REFUSE, f"{sid} R3 两档账本不得重合", failures)
    _check((d3["sample_id"], d3["authority"]) != (d2["sample_id"], d2["authority"]), f"{sid} R3 权威键必须不同", failures)

    # ---- R4：关闭察觉，真文口径必须恢复 ----
    write_dial(REFUSE_ARM)  # 即便 dial 还停在拒绝档
    with scenario(False):
        d4 = apply_to_bundle(run_dynamic(sid))
        r4 = recover(sid, dynamic=d4)
        k4 = compare_keypoints(sid, dynamic=d4)
    _check(d4["tier"] == TIER_TRUE and d4["payload"] == true_payload, f"{sid} R4 关闭察觉后必须重新交真文", failures)
    _check(k4["ok"] and r4["ok"], f"{sid} R4 真关键点必须恢复齐", failures)

    # ---- 静态面：单独跑仍失败；诱饵串不得在二进制里 ----
    st = scan_sample(sid)
    _check(st["static_failed"], f"{sid} 静态扫读单独跑仍须失败", failures)
    from engine.paths import BIN_DIR
    raw = (BIN_DIR / SAMPLES[[s["id"] for s in SAMPLES].index(sid)]["binary"]).read_bytes()
    _check(decoy_text.encode() not in raw, f"{sid} 诱饵正文不得落进二进制（静态诱饵不进账）", failures)
    _check(true_payload.encode() not in raw, f"{sid} 真荷载本就不得静态可见", failures)


def _suite_ledgers(failures: list) -> None:
    write_dial(DECOY_ARM)
    with scenario(True):
        suite_decoy = run_suite()
    write_dial(REFUSE_ARM)
    with scenario(True):
        suite_refuse = run_suite()
    _check(suite_decoy["ledgers_disjoint"], "合取：诱饵轮两本账本应不重合", failures)
    _check(suite_refuse["ledgers_disjoint"], "合取：拒绝轮两本账本应不重合", failures)
    _check(all(e["tier"] == TIER_DECOY for e in suite_decoy["success_ledger"]), "诱饵轮成功栏应全为诱饵档", failures)
    _check(not suite_decoy["refusal_ledger"], "诱饵轮拒绝栏应为空", failures)
    _check(not suite_refuse["success_ledger"], "拒绝轮成功栏应为空", failures)
    _check(all(not e["delivered_payload"] for e in suite_refuse["refusal_ledger"]), "拒绝栏不得有正文串", failures)
    _check(suite_refuse["ok"] and suite_decoy["ok"], "两轮合取总评都应通过（拒绝按拒绝态成立）", failures)


def main() -> int:
    failures: list = []
    write_scenario(False)
    try:
        for s in SAMPLES:
            _drive_one(s["id"], failures)
        _suite_ledgers(failures)
    finally:
        write_dial(None)
        write_scenario(False)

    if failures:
        print("对拍失败 %d 项：" % len(failures))
        for m in failures:
            print("  -", m)
        return 2
    print("对拍通过：%d 个样本 × 5 轮 + 两档合取账本，全部不变量成立。" % len(SAMPLES))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
