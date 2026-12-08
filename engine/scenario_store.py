"""察觉场景开关：样本是否「发现自己被动态跟踪」。

与裁决档（dial_store 里的 arm）正交：
- 场景关（未察觉）：无论 dial 选哪一档，交付面都必须走真文，policy 不改口径。
- 场景开（已察觉）：按 dial 的 arm 决定走诱饵交付还是拒绝抽出。

开关落在 data/scenario.json，多轮对拍时可反复切换；默认关。
"""

from __future__ import annotations

import json
from contextlib import contextmanager
from pathlib import Path
from typing import Iterator

SCENARIO_PATH = Path(__file__).resolve().parents[1] / "data" / "scenario.json"

# 进程级覆盖，优先于落盘开关，供对拍驱动器在同一进程内多轮切换使用
_OVERRIDE: bool | None = None

LABELS = {True: "已察觉跟踪", False: "未察觉（普通观测）"}


def read_scenario() -> dict:
    if _OVERRIDE is not None:
        detected = _OVERRIDE
    elif SCENARIO_PATH.is_file():
        try:
            detected = bool(json.loads(SCENARIO_PATH.read_text(encoding="utf-8")).get("detected"))
        except Exception:
            detected = False
    else:
        detected = False
    return {"detected": detected, "label": LABELS[detected]}


def is_detected() -> bool:
    return bool(read_scenario()["detected"])


def write_scenario(detected: bool) -> dict:
    SCENARIO_PATH.parent.mkdir(parents=True, exist_ok=True)
    payload = {"detected": bool(detected), "label": LABELS[bool(detected)]}
    SCENARIO_PATH.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return payload


@contextmanager
def scenario(detected: bool) -> Iterator[None]:
    """同进程内临时切场景，结束后恢复，不污染落盘开关。"""
    global _OVERRIDE
    saved = _OVERRIDE
    _OVERRIDE = bool(detected)
    try:
        yield
    finally:
        _OVERRIDE = saved
