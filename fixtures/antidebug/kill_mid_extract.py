from __future__ import annotations

import os
import signal
import subprocess
import sys
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT))
os.chdir(ROOT)

# 注意：半截前缀（midcut）的去留规则按本期需求明确不并入对拍账本。
# 本脚本只保留「中途被打断后，未察觉基线仍能完整重跑、不被打崩」的回归保护，
# 不把前缀片段记进成功栏，也不与诱饵/拒绝账本混算。


def main() -> int:
    env = os.environ.copy()
    env["FOGLOAD_FORCE_MIDCUT"] = "1"
    proc = subprocess.Popen(
        [sys.executable, "-c", "from engine.dynamic_trace import run_dynamic; run_dynamic('alpha')"],
        cwd=str(ROOT),
        env=env,
    )
    time.sleep(0.15)
    if proc.poll() is None:
        proc.send_signal(signal.SIGTERM)
    try:
        proc.wait(timeout=5)
    except Exception:
        proc.kill()

    from engine.dial_store import write_dial
    from engine.payload_recover import recover
    from engine.policy_runtime import surface_ready
    from engine.scenario_store import write_scenario

    write_dial(None)
    write_scenario(False)
    rec = recover("alpha")
    ready, reason = surface_ready()
    print("midcut_recover_ok", rec.get("ok"), "policy", ready, reason)
    if not ready:
        return 2
    # 半截前缀不进账：打断后重跑必须仍是完整真文，而非残留前缀
    return 0 if rec.get("ok") and rec.get("tier") == "true_deliver" else 3


if __name__ == "__main__":
    raise SystemExit(main())
