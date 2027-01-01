"""ADB 多指触控阶段（与 MaaTools TouchPhase 语义一致）。"""
from enum import IntEnum


class TouchPhase(IntEnum):
    BEGAN = 0
    MOVED = 1
    ENDED = 2
