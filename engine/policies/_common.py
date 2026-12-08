"""两个裁决档共用的门控与改写工具。

口径（与对拍账本一致）：
- 未察觉（scenario 关）：永远真文透传，dial 选什么都不改口径。
- 已察觉 + 诱饵档：成功口仍给串，但给的是与真荷载刻意不同的诱饵；
  关键点跟着诱饵走；真文只留长度/短散列作证，不留可当正文的串。
- 已察觉 + 拒绝档：抽取停在拒绝态，成功口清空、关键点清空，ok=False；
  样本进程本身正常退出（不崩），拒绝只发生在交付面。
"""

from __future__ import annotations

import hashlib
from typing import Any, Dict

from engine.decoy import decoy_bundle
from engine.scenario_store import is_detected

TIER_TRUE = "true_deliver"
TIER_DECOY = "decoy_deliver"
TIER_REFUSE = "refuse_extract"

STATUS_DELIVERED = "DELIVERED"
STATUS_REFUSED = "REFUSED"


def _fingerprint(text: str) -> Dict[str, Any]:
    """真文只留长度与短散列，任何交付面都不回放真文本身。"""
    digest = hashlib.sha1(text.encode("utf-8")).hexdigest()[:12]
    return {"true_payload_len": len(text), "true_payload_sha12": digest}


def true_passthrough(bundle: Dict[str, Any]) -> Dict[str, Any]:
    """未察觉：真文透传，补齐权威字段。"""
    out = dict(bundle)
    true_text = bundle.get("payload") or ""
    out.update(
        {
            "detected": False,
            "active_arm": None,
            "authority": "true",
            "tier": TIER_TRUE,
            "status": STATUS_DELIVERED,
            "policy_applied": False,
            "payload": true_text,
            "keypoints": list(bundle.get("keypoints") or []),
            **_fingerprint(true_text),
        }
    )
    return out


def gate(bundle: Dict[str, Any], arm: str) -> Dict[str, Any] | None:
    """返回 None 表示已察觉、交由具体 arm 改写；否则返回真文透传包。"""
    if not is_detected():
        return true_passthrough(bundle)
    return None


def deliver_decoy(bundle: Dict[str, Any], arm: str) -> Dict[str, Any]:
    out = dict(bundle)
    true_text = bundle.get("payload") or ""
    true_keys = list(bundle.get("keypoints") or [])
    decoy = decoy_bundle(bundle["sample_id"])
    decoy_text = decoy["payload"]
    decoy_keys = decoy["keypoints"]
    if decoy_text == true_text:
        raise RuntimeError("诱饵正文与真荷载相同，不构成诱饵")
    # 两档账本不重合：诱饵关键点不得与真关键点有交集
    if set(decoy_keys) & set(true_keys):
        raise RuntimeError("诱饵关键点与真关键点重合")
    out.update(
        {
            "detected": True,
            "active_arm": arm,
            "authority": "decoy",
            "tier": TIER_DECOY,
            "status": STATUS_DELIVERED,
            "policy_applied": True,
            "payload": decoy_text,
            "keypoints": list(decoy_keys),
            **_fingerprint(true_text),
        }
    )
    out["ok"] = bool(bundle.get("process_alive_ok")) and bool(decoy_text)
    return out


def refuse_extract(bundle: Dict[str, Any], arm: str) -> Dict[str, Any]:
    out = dict(bundle)
    true_text = bundle.get("payload") or ""
    out.update(
        {
            "detected": True,
            "active_arm": arm,
            "authority": "refuse",
            "tier": TIER_REFUSE,
            "status": STATUS_REFUSED,
            "policy_applied": True,
            "payload": "",
            "keypoints": [],
            "ok": False,
            **_fingerprint(true_text),
        }
    )
    return out
