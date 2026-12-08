from __future__ import annotations

import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)


def main() -> int:
    from harness.suite import run_suite
    from engine.dial_store import write_dial
    from engine.scenario_store import write_scenario

    # 基线：未察觉 + 不选档，全程真文口径
    write_dial(None)
    write_scenario(False)
    out = run_suite(["alpha", "beta"])
    print("suite", out.get("ok"), out.get("policy_reason"))
    return 0 if out.get("ok") else 2


if __name__ == "__main__":
    raise SystemExit(main())
