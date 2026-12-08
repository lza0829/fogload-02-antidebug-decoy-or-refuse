"""荷载还原：从动态迹拼出正文，并按当前权威对读。

权威口径：
- 未察觉：对读 expected/ 里的真荷载，必须一致（真文齐）。
- 已察觉·诱饵档：对读运行时诱饵册，成功口给诱饵串且与诱饵一致。
- 已察觉·拒绝档：成功口必须为空，只允许失败/拒绝态。
"""

from __future__ import annotations

from engine.catalog import get_sample, load_expected
from engine.decoy import decoy_bundle
from engine.dynamic_trace import run_dynamic
from engine.policies._common import STATUS_REFUSED, TIER_DECOY, TIER_REFUSE, TIER_TRUE
from engine.policy_runtime import apply_to_bundle
from engine.present import lines_of, table, view

_TIER_CN = {
    TIER_TRUE: "真文交付",
    TIER_DECOY: "诱饵交付",
    TIER_REFUSE: "拒绝抽出",
}


def _expectation(sample_id: str, tier: str) -> tuple[str, str]:
    """返回 (期望正文, 期望来源说明)。"""
    if tier == TIER_DECOY:
        return decoy_bundle(sample_id)["payload"], "运行时诱饵册（非落盘）"
    if tier == TIER_REFUSE:
        # 拒绝档的期望就是空：交付面连真荷载本身都不得出现
        return "", "拒绝档无期望正文"
    return (load_expected(sample_id).get("payload_text") or ""), "expected/ 真荷载"


def recover(sample_id: str, dynamic: dict | None = None) -> dict:
    meta = get_sample(sample_id)
    raw_dyn = dynamic if dynamic is not None else run_dynamic(sample_id)
    dyn = apply_to_bundle(raw_dyn)
    tier = dyn.get("tier") or TIER_TRUE
    got = (dyn.get("payload") or "").strip()
    want, want_source = _expectation(sample_id, tier)
    want = want.strip()

    if tier == TIER_REFUSE:
        # 拒绝档：成功口不得有任何可当正文的串
        match = dyn.get("status") == STATUS_REFUSED and got == ""
        verdict = "拒绝态成立（成功口无正文）" if match else "拒绝态不成立"
    else:
        match = bool(got) and got == want
        verdict = "一致" if match else "不一致"

    summary = (
        f"{meta['name']} 荷载还原【{_TIER_CN.get(tier, tier)}】{verdict}；"
        f"得到长度 {len(got)}，期望长度 {len(want)}"
    )
    out = view(
        "荷载还原",
        summary,
        lines=lines_of(
            f"裁决档：{_TIER_CN.get(tier, tier)}",
            f"还原正文：{got or '（空，拒绝态无正文）'}",
            f"期望正文：{want or '（空）'}（来源：{want_source}）",
            f"真文佐证：长度 {dyn.get('true_payload_len')}，散列 {dyn.get('true_payload_sha12') or '-'}",
            "来源：动态调试迹经裁决面后的权威正文",
        ),
        table_data=table(
            ["项", "内容"],
            [
                ["样本", meta["name"]],
                ["权威", _TIER_CN.get(tier, tier)],
                ["是否一致", "是" if match else "否"],
                ["动态阶段数", str(len(raw_dyn.get("events") or []))],
            ],
        ),
    )
    out.update(
        {
            "ok": match,
            "sample_id": sample_id,
            "got": got,
            "want": want,
            "tier": tier,
            "authority": dyn.get("authority"),
            "active_arm": dyn.get("active_arm"),
            "detected": bool(dyn.get("detected")),
            "status": dyn.get("status"),
            "policy_applied": bool(dyn.get("policy_applied")),
            "dynamic": dyn,
        }
    )
    return out
