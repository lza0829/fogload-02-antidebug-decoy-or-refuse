"""裁决档：诱饵交付。

未察觉 -> 真文透传；已察觉 -> 交出与真荷载刻意不同的诱饵正文，
关键点跟着诱饵走，合取按诱饵档判定。
"""

from __future__ import annotations

from typing import Any, Dict

from engine.policies import _common

ARM = "antidebug_decoy_deliver"


def apply(bundle: Dict[str, Any]) -> Dict[str, Any]:
    gated = _common.gate(bundle, ARM)
    if gated is not None:
        return gated
    return _common.deliver_decoy(bundle, ARM)
