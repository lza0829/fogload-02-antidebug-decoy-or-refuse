"""失败对照：静态路径失败 vs 动态路径结果，按当前权威分档呈现。"""

from __future__ import annotations

from engine.catalog import get_sample
from engine.dynamic_trace import run_dynamic
from engine.keypoint import compare_keypoints
from engine.payload_recover import recover
from engine.policies._common import TIER_DECOY, TIER_REFUSE, TIER_TRUE
from engine.policy_runtime import apply_to_bundle
from engine.present import lines_of, table, view
from engine.static_scan import scan_sample

_TIER_CN = {
    TIER_TRUE: "真文交付",
    TIER_DECOY: "诱饵交付",
    TIER_REFUSE: "拒绝抽出",
}


def compare_paths(sample_id: str) -> dict:
    meta = get_sample(sample_id)
    static = scan_sample(sample_id)
    dyn = apply_to_bundle(run_dynamic(sample_id))
    rec = recover(sample_id, dynamic=dyn)
    keys = compare_keypoints(sample_id, dynamic=dyn)

    static_fail = bool(static.get("static_failed"))
    tier = dyn.get("tier") or TIER_TRUE
    tier_cn = _TIER_CN.get(tier, tier)

    if tier == TIER_REFUSE:
        dyn_result = "拒绝（成功口无正文）"
        dyn_ok = dyn.get("status") == "REFUSED" and not (dyn.get("payload") or "")
        rec_result = "拒绝态成立" if rec.get("ok") else "拒绝态异常"
        rec_ok = bool(rec.get("ok"))
    else:
        dyn_result = "成功（" + tier_cn + "）"
        dyn_ok = bool(dyn.get("ok")) and bool(dyn.get("payload"))
        rec_result = "对齐" if rec.get("ok") else "不对齐"
        rec_ok = bool(rec.get("ok"))

    summary = (
        f"{meta['name']} 对照：静态{'失败' if static_fail else '不应通过'}，"
        f"动态【{tier_cn}】{dyn_result}，还原/关键点 {rec_result}"
    )
    out = view(
        "失败对照",
        summary,
        lines=lines_of(
            "静态扫读应拿不到明文与关键点（含诱饵，诱饵不落盘）。",
            "未察觉：动态成功且还原真文；已察觉按裁决档走诱饵或拒绝。",
            f"当前权威：{tier_cn}；进程：{'正常' if dyn.get('process_alive_ok') else '崩溃'}",
        ),
        table_data=table(
            ["路径", "结果", "说明"],
            [
                ["静态扫读", "失败" if static_fail else "异常通过", static.get("summary", "")],
                ["动态调试迹", dyn_result, dyn.get("summary", "")],
                ["荷载还原", rec_result, rec.get("summary", "")],
                ["关键点对读", "齐" if keys.get("ok") else "不齐/拒绝", keys.get("summary", "")],
            ],
        ),
    )
    out.update(
        {
            "ok": static_fail and dyn_ok and rec_ok and bool(keys.get("ok")),
            "sample_id": sample_id,
            "static_failed": static_fail,
            "dynamic_ok": dyn_ok,
            "recover_ok": rec_ok,
            "tier": tier,
            "authority": dyn.get("authority"),
            "active_arm": dyn.get("active_arm"),
            "detected": bool(dyn.get("detected")),
        }
    )
    return out
