from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


def main() -> int:
    from engine.payload_recover import recover
    from engine.keypoint import compare_keypoints
    from engine.catalog import list_samples_view
    from engine.policy_runtime import surface_ready
    from engine.dial_store import write_dial
    from engine.scenario_store import write_scenario

    write_dial("antidebug_decoy_deliver")
    write_scenario(True)
    try:
        ready, reason = surface_ready()
        rec = recover("alpha")
        keys = compare_keypoints("alpha")
        cat = list_samples_view()
        print("ready", ready, reason)
        print("recover_ok", rec.get("ok"), "keys_ok", keys.get("ok"), "cat", bool(cat.get("lines")))
        if not ready:
            return 2
        if not (rec.get("ok") and keys.get("ok")):
            return 3
        # authority must be one ledger after dial: 成功口/关键点页/对照页同源
        auths = {rec.get("active_arm"), keys.get("active_arm"), rec.get("authority"), keys.get("authority")}
        if rec.get("active_arm") != "antidebug_decoy_deliver" or auths != {"antidebug_decoy_deliver", "decoy"}:
            return 4
        return 0
    finally:
        write_scenario(False)
        write_dial(None)


if __name__ == "__main__":
    raise SystemExit(main())
