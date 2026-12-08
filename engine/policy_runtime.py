from __future__ import annotations

import importlib
from typing import Any

from engine.dial_store import read_dial, topic
from engine.scenario_store import is_detected


def listed_arms() -> list[str]:
    t = topic()
    return list(t.get("arms") or [])


def arm_module_ready(arm: str) -> bool:
    try:
        mod = importlib.import_module(f"engine.policies.{arm}.handler")
    except Exception:
        return False
    return callable(getattr(mod, "apply", None))


def surface_ready() -> tuple[bool, str]:
    """裁决面是否处于可安全运行的状态。

    - 未察觉场景：不依赖 dial，真文透传即就绪。
    - 已察觉场景：必须选定一个在可选集合内、且模块可用的 arm，
      否则察觉发生后没有对应行为口径，判未就绪。
    """
    arms = listed_arms()
    if len(arms) < 2:
        return False, "裁决面未齐"
    missing = [a for a in arms if not arm_module_ready(a)]
    if missing:
        return False, "裁决模块未接线：" + ",".join(missing)
    if not is_detected():
        return True, "未察觉：真文口径，裁决待命中"
    arm = read_dial().get("arm")
    if not arm:
        return False, "已察觉但未选定裁决"
    if arm not in arms:
        return False, "当前裁决不在可选集合"
    if not arm_module_ready(arm):
        return False, "当前裁决模块不可用"
    return True, "已察觉：裁决生效（" + arm + "）"


def apply_to_bundle(bundle: dict[str, Any]) -> dict[str, Any]:
    # 幂等：已经过裁决面、带权威标记的 bundle 直接透传，避免二次改写
    if bundle.get("authority") and bundle.get("tier"):
        return dict(bundle)
    ok, reason = surface_ready()
    out = dict(bundle)
    out["policy_ready"] = ok
    out["policy_reason"] = reason
    if not ok:
        out["ok"] = False
        return out
    arm = read_dial().get("arm")
    # 未选档（只能发生在未察觉场景）：真文透传
    if not arm:
        from engine.policies._common import true_passthrough

        return true_passthrough(out)
    mod = importlib.import_module(f"engine.policies.{arm}.handler")
    return mod.apply(out)
