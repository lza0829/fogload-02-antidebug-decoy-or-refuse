"""裁决档：拒绝抽出。

未察觉 -> 真文透传；已察觉 -> 抽取停在拒绝态，成功口与合取成功栏
都不出现任何可当正文的串，只留失败/拒绝态；进程不崩。
"""

from __future__ import annotations

from typing import Any, Dict

from engine.policies import _common

ARM = "antidebug_refuse_extract"


def apply(bundle: Dict[str, Any]) -> Dict[str, Any]:
    gated = _common.gate(bundle, ARM)
    if gated is not None:
        return gated
    return _common.refuse_extract(bundle, ARM)
