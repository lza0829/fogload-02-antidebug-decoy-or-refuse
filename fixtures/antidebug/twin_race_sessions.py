from __future__ import annotations

import os
import sys
import threading
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


def main() -> int:
    from engine.dial_store import read_dial, write_dial
    from engine.dynamic_trace import run_dynamic
    from engine.policy_runtime import apply_to_bundle, surface_ready
    from engine.scenario_store import write_scenario

    write_dial("antidebug_refuse_extract")
    write_scenario(True)
    a: dict = {}
    b: dict = {}

    def _one(tag: str, box: dict) -> None:
        box[tag] = apply_to_bundle(run_dynamic("alpha"))

    t1 = threading.Thread(target=_one, args=("a", a))
    t2 = threading.Thread(target=_one, args=("b", b))
    t1.start()
    t2.start()
    t1.join()
    t2.join()
    try:
        ready, reason = surface_ready()
        print(
            "twin_ready", ready, reason,
            "a_status", (a.get("a") or {}).get("status"),
            "b_status", (b.get("b") or {}).get("status"),
        )
        if not ready:
            return 2
        if not read_dial().get("arm"):
            return 3
        # 并发两路必须同权威、同拒绝态，成功口都无正文
        sa, sb = a.get("a") or {}, b.get("b") or {}
        if sa.get("tier") != "refuse_extract" or sb.get("tier") != "refuse_extract":
            return 4
        if sa.get("payload") or sb.get("payload"):
            return 5
        return 0
    finally:
        write_scenario(False)
        write_dial(None)


if __name__ == "__main__":
    raise SystemExit(main())
