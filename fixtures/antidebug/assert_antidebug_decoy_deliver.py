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
    from engine.catalog import load_expected

    t = topic()
    arm = "antidebug_decoy_deliver"
    if not arm_module_ready(arm):
        print("missing", arm)
        return 2
    write_dial(arm, (t.get("labels") or {}).get(arm))
    write_scenario(True)
    try:
        bundle = run_dynamic("alpha")
        out = apply_to_bundle(bundle)
        true_payload = load_expected("alpha")["payload_text"]
        print("applied", out.get("policy_ready"), out.get("active_arm"), out.get("ok"))
        # 诱饵交付：成功口有串、串≠真文、关键点跟诱饵、进程不崩
        ok = (
            out.get("policy_ready")
            and out.get("active_arm") == arm
            and bool(out.get("payload"))
            and out.get("payload") != true_payload
            and out.get("authority") == "decoy"
            and out.get("process_alive_ok")
        )
        return 0 if ok else 3
    finally:
        write_scenario(False)
        write_dial(None)


if __name__ == "__main__":
    raise SystemExit(main())
