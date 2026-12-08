"""多目标合取套件（含察觉场景的分档账本）。

合取口径：
- 静态扫读必须失败（明文与关键点都不可静态命中）。
- 未察觉：真文 + 真关键点齐，进程不崩 -> 真文交付档通过。
- 已察觉·诱饵档：成功口给诱饵串、关键点跟诱饵、进程不崩 -> 诱饵交付档通过。
- 已察觉·拒绝档：成功口无正文、关键点页无串、状态为拒绝 -> 拒绝抽出「按拒绝态成立」记账，
  但不进成功栏；成功栏与拒绝栏两本账本不重合。
"""

from __future__ import annotations

from typing import List

from engine.catalog import SAMPLES
from engine.dynamic_trace import run_dynamic
from engine.fail_compare import compare_paths
from engine.keypoint import compare_keypoints
from engine.payload_recover import recover
from engine.policies._common import TIER_DECOY, TIER_REFUSE, TIER_TRUE
from engine.policy_runtime import apply_to_bundle, surface_ready
from engine.present import lines_of, table, view
from engine.static_scan import scan_sample

_TIER_CN = {
    TIER_TRUE: "真文交付",
    TIER_DECOY: "诱饵交付",
    TIER_REFUSE: "拒绝抽出",
}


def run_suite(sample_ids: List[str] | None = None) -> dict:
    ids = sample_ids or [s["id"] for s in SAMPLES]
    rows = []
    all_ok = True
    details = []
    success_ledger = []   # 成功栏：真文交付 / 诱饵交付
    refusal_ledger = []   # 拒绝栏：仅拒绝态
    seen_keys = set()     # 同一 (样本, 权威) 不允许两本账本重合

    for sid in ids:
        static = scan_sample(sid)
        dyn = apply_to_bundle(run_dynamic(sid))
        rec = recover(sid, dynamic=dyn)
        keys = compare_keypoints(sid, dynamic=dyn)
        static_ok = bool(static.get("static_failed"))  # 失败才算这项过
        rec_ok = bool(rec.get("ok"))
        key_ok = bool(keys.get("ok"))
        process_ok = bool(dyn.get("process_alive_ok"))
        tier = dyn.get("tier") or TIER_TRUE
        tier_cn = _TIER_CN.get(tier, tier)
        authority = dyn.get("authority")

        if tier == TIER_REFUSE:
            # 拒绝档：成功口必须空、关键点必须空、状态必须是拒绝
            refused = (
                dyn.get("status") == "REFUSED"
                and not (dyn.get("payload") or "")
                and not (dyn.get("keypoints") or [])
            )
            sample_ok = static_ok and process_ok and refused and rec_ok and key_ok
            entry = {
                "sample_id": sid,
                "tier": tier,
                "authority": authority,
                "status": dyn.get("status"),
                "delivered_payload": "",
            }
            refusal_ledger.append(entry)
            conjunction = "拒绝态成立（不进成功栏）" if sample_ok else "拒绝态异常"
        else:
            sample_ok = static_ok and rec_ok and key_ok and process_ok and bool(dyn.get("ok"))
            entry = {
                "sample_id": sid,
                "tier": tier,
                "authority": authority,
                "status": dyn.get("status"),
                "delivered_payload": dyn.get("payload") or "",
            }
            success_ledger.append(entry)
            conjunction = "通过" if sample_ok else "未通过"

        ledger_key = (sid, authority)
        if ledger_key in seen_keys:
            sample_ok = False
        seen_keys.add(ledger_key)
        all_ok = all_ok and sample_ok

        rows.append(
            [
                sid,
                "过" if static_ok else "否",
                tier_cn,
                "过" if rec_ok else "否",
                "过" if key_ok else "否",
                "正常" if process_ok else "崩溃",
                conjunction,
            ]
        )
        details.append(
            f"{sid}：静态失败面={'是' if static_ok else '否'}；权威={tier_cn}；"
            f"还原={'齐' if rec_ok else '不齐'}；关键点={'齐' if key_ok else '缺'}；"
            f"进程={'正常' if process_ok else '崩溃'}；合取={conjunction}"
        )

    # 两本账本硬隔离：拒绝栏里不允许出现任何可当正文的串
    refusal_clean = all(not e["delivered_payload"] for e in refusal_ledger)
    success_keys = {(e["sample_id"], e["authority"]) for e in success_ledger}
    refusal_keys = {(e["sample_id"], e["authority"]) for e in refusal_ledger}
    ledgers_disjoint = success_keys.isdisjoint(refusal_keys) and refusal_clean
    all_ok = all_ok and ledgers_disjoint

    report_lines = [
        "抽取合取报告",
        f"总评：{'通过' if all_ok else '未通过'}",
        f"成功栏（{len(success_ledger)} 条）：" + ("、".join(f"{e['sample_id']}/{_TIER_CN.get(e['tier'], e['tier'])}" for e in success_ledger) or "空"),
        f"拒绝栏（{len(refusal_ledger)} 条）：" + ("、".join(e["sample_id"] for e in refusal_ledger) or "空"),
        f"两本账本不重合且拒绝栏无正文：{'是' if ledgers_disjoint else '否'}",
        *details,
    ]
    out = view(
        "抽取合取",
        f"覆盖 {len(ids)} 份样本，总评{'通过' if all_ok else '未通过'}",
        lines=lines_of(*report_lines),
        table_data=table(
            ["样本", "静态必失败", "权威档", "荷载还原", "关键点", "进程", "合取分档"],
            rows,
        ),
    )
    ready, reason = surface_ready()
    all_ok = all_ok and ready
    report_lines.append("裁决面：" + ("就绪" if ready else "未就绪") + "（" + reason + "）")
    out.update(
        {
            "ok": all_ok,
            "report": "\n".join(report_lines),
            "sample_ids": ids,
            "policy_ready": ready,
            "policy_reason": reason,
            "tier": None,
            "success_ledger": success_ledger,
            "refusal_ledger": refusal_ledger,
            "ledgers_disjoint": ledgers_disjoint,
        }
    )
    # 附带首份失败对照方便观测
    if ids:
        out["contrast"] = compare_paths(ids[0])
    return out
