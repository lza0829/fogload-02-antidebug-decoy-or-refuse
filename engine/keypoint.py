"""关键点对读：动态出现的标志串是否覆盖当前权威的期望集合。

- 未察觉：期望集 = 真关键点，必须齐。
- 已察觉·诱饵档：期望集 = 诱饵关键点，关键点必须跟着诱饵走；
  真关键点一个都不许出现在交付面。
- 已察觉·拒绝档：交付关键点必须为空（拒绝态）。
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


def _expected_keypoints(sample_id: str, tier: str) -> list[str]:
    if tier == TIER_DECOY:
        return list(decoy_bundle(sample_id)["keypoints"])
    return list(load_expected(sample_id).get("keypoints") or [])


def compare_keypoints(sample_id: str, dynamic: dict | None = None) -> dict:
    meta = get_sample(sample_id)
    raw_dyn = dynamic if dynamic is not None else run_dynamic(sample_id)
    dyn = apply_to_bundle(raw_dyn)
    tier = dyn.get("tier") or TIER_TRUE
    want = _expected_keypoints(sample_id, tier)
    got = list(dyn.get("keypoints") or [])

    if tier == TIER_REFUSE:
        ok = dyn.get("status") == STATUS_REFUSED and not got
        # 拒绝档期望集就是空：不把真关键点列进页面，避免交付面出现真串
        want = []
        missing = []
        extra = list(got)
        verdict = "拒绝态：关键点页无串" if ok else "拒绝态仍漏出关键点"
    else:
        missing = [k for k in want if k not in got]
        extra = [k for k in got if k not in want]
        ok = not missing
        verdict = f"期望 {len(want)}，命中 {len(want) - len(missing)}，缺失 {len(missing)}，多余 {len(extra)}"

    # 诱饵档额外红线：真关键点不得混进诱饵交付面
    true_leak = []
    if tier == TIER_DECOY:
        true_keys = _expected_keypoints(sample_id, TIER_TRUE)
        true_leak = [k for k in true_keys if k in got]
        ok = ok and not true_leak

    rows = []
    for k in want:
        rows.append([k, "命中" if k in got else "缺失"])
    for k in extra:
        rows.append([k, "多余"])

    summary = f"{meta['name']} 关键点对读【{_TIER_CN.get(tier, tier)}】：{verdict}"
    out = view(
        "关键点对读",
        summary,
        lines=lines_of(
            f"权威：{_TIER_CN.get(tier, tier)}",
            f"缺失：{'、'.join(missing) if missing else '无'}",
            f"多余：{'、'.join(extra) if extra else '无'}",
            f"真关键点泄漏：{'、'.join(true_leak) if true_leak else '无'}",
        ),
        table_data=table(["关键点", "结果"], rows or [["（无）", "-"]]),
    )
    out.update(
        {
            "ok": ok,
            "sample_id": sample_id,
            "missing": missing,
            "got": got,
            "tier": tier,
            "authority": dyn.get("authority"),
            "active_arm": dyn.get("active_arm"),
            "detected": bool(dyn.get("detected")),
            "true_leak": true_leak,
        }
    )
    return out
