from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


def main() -> int:
    from engine.dial_store import write_dial, topic
    from engine.policy_runtime import arm_module_ready, apply_to_bundle
    from engine.dynamic_trace import run_dynamic
    from engine.scenario_store import write_scenario

    t = topic()
    arm = "antidebug_refuse_extract"
    if not arm_module_ready(arm):
        print("missing", arm)
        return 2
    write_dial(arm, (t.get("labels") or {}).get(arm))
    write_scenario(True)
    try:
        bundle = run_dynamic("alpha")
        out = apply_to_bundle(bundle)
        print("applied", out.get("policy_ready"), out.get("active_arm"), out.get("ok"))
        # 拒绝抽出：拒绝态、成功口无串、关键点清空、进程不崩
        ok = (
            out.get("policy_ready")
            and out.get("active_arm") == arm
            and out.get("status") == "REFUSED"
            and not (out.get("payload") or "")
            and out.get("keypoints") == []
            and out.get("process_alive_ok")
        )
        return 0 if ok else 3
    finally:
        write_scenario(False)
        write_dial(None)


if __name__ == "__main__":
    raise SystemExit(main())
