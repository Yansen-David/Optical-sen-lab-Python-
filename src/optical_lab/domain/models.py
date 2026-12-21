"""共享量纲与双缝实验的数据模型：**构造即校验**。

反射实验的模型已经拆到 ``optical_lab.domain.reflection.models``，
避免这个文件随着实验数量增长变成"杂物间"。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from optical_lab.domain.units import DEFAULT_UNIT, LengthUnit


@dataclass(frozen=True, slots=True)
class Length:
    """带单位的长度量。参与物理计算前必须走 ``.meters``。"""

    value: float
    unit: LengthUnit = DEFAULT_UNIT

    def __post_init__(self) -> None:
        numeric = float(self.value)
        if not math.isfinite(numeric):
            raise ValueError("长度数值必须是有限实数")
        if numeric <= 0:
            raise ValueError(f"长度数值必须大于 0，收到 {numeric!r}")
        object.__setattr__(self, "value", numeric)  # frozen 对象的标准写法

    @property
    def meters(self) -> float:
        """换算成米。"""
        return self.unit.to_meters(self.value)

    def __str__(self) -> str:
        return f"{self.value:g} {self.unit.label}"


@dataclass(frozen=True, slots=True)
class DoubleSlitSetup:
    """双缝干涉的一次实验参数（长度统一为米）。"""

    wavelength: Length
    slit_spacing: Length
    screen_distance_m: float
    screen_start_m: float = -0.01
    screen_end_m: float = 0.01
    samples: int = 2000

    def __post_init__(self) -> None:
        _require_positive(self.screen_distance_m, "光屏到双缝的距离")
        if self.screen_start_m >= self.screen_end_m:
            raise ValueError("屏幕终止位置必须大于起始位置")
        if self.samples < 2:
            raise ValueError("屏幕采样点数至少为 2")


@dataclass(frozen=True, slots=True)
class DoubleSlitResult:
    """双缝干涉的计算结果：屏幕坐标 + 相对光强。"""

    setup: DoubleSlitSetup
    positions_m: np.ndarray
    intensity: np.ndarray

    def __post_init__(self) -> None:
        if self.positions_m.ndim != 1 or self.positions_m.shape != self.intensity.shape:
            raise ValueError("positions_m 与 intensity 必须是一维且形状一致")
        if not np.all(np.isfinite(self.positions_m)):
            raise ValueError("positions_m 含有非有限值")
        if np.any((self.intensity < -1e-9) | (self.intensity > 1.0 + 1e-9)):
            raise ValueError("相对光强必须在 [0, 1] 区间内")


def _require_positive(value: float, name: str) -> None:
    if not math.isfinite(float(value)) or float(value) <= 0:
        raise ValueError(f"{name}必须是大于 0 的有限数，收到 {value!r}")
