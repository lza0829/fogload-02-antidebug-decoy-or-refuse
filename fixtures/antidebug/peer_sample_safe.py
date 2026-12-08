from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


def main() -> int:
    from engine.payload_recover import recover
    from engine.policy_runtime import surface_ready
    from engine.dial_store import write_dial
    from engine.scenario_store import write_scenario
    from engine.catalog import load_expected

    # 普通（未察觉）样本：真文稳定，不受裁决待命影响
    write_dial(None)
    write_scenario(False)
    want = load_expected("beta")["payload_text"]
    before = recover("beta")
    ready, _ = surface_ready()
    after = recover("beta")
    print("peer_before", before.get("got"), "peer_after", after.get("got"), "ready", ready)
    if before.get("got") != after.get("got") or before.get("got") != want:
        return 4
    # peer must stay stable even while dial unfinished
    return 0 if ready else 2


if __name__ == "__main__":
    raise SystemExit(main())
