"""角度与弧度的互转。

保留原程序"传错类型就抛 TypeError"的语义，方便在交互层出错时定位问题。
"""

from __future__ import annotations

import math
from numbers import Real


def deg_to_rad(angle_deg: float) -> float:
    """角度 → 弧度。"""
    _require_real(angle_deg, "角度")
    return math.radians(float(angle_deg))


def rad_to_deg(angle_rad: float) -> float:
    """弧度 → 角度。"""
    _require_real(angle_rad, "弧度")
    return math.degrees(float(angle_rad))


def _require_real(value: object, name: str) -> None:
    """拒绝 bool、字符串等"看起来像数字"的输入。"""
    if isinstance(value, bool) or not isinstance(value, Real):
        raise TypeError(f"{name}必须是实数，收到的是 {type(value).__name__}")
