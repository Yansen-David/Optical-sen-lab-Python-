"""实验桌与光轴：3D 世界的空间锚点。

坐标约定：

- 桌面：``y = 0`` 的水平面（x-z 平面）；
- 光轴高度：``beam_height``，器材的光学中心都放在这个高度；
- 器材立在桌面上，光线在桌面上方传播。

单位暂用"场景单位"；``World.meters_per_unit`` 是唯一换算比例
（默认 ``0.25``，即 1 场景单位 = 25 cm）。实验器材用场景单位摆位，
物理计算前由 rig 统一换算成米。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, field


@dataclass(frozen=True, slots=True)
class OpticalTable:
    """光学实验桌（面包板）。

    Args:
        width: 桌子 x 方向宽度。
        depth: 桌子 z 方向深度。
        beam_height: 光轴离桌面的高度。
        grid: 桌面网格间距。
        thickness: 桌面厚度（只影响绘制）。
    """

    width: float = 16.0
    depth: float = 12.0
    beam_height: float = 7.0
    grid: float = 1.0
    thickness: float = 0.45

    def __post_init__(self) -> None:
        for name, value in (
            ("实验桌宽度", self.width),
            ("实验桌深度", self.depth),
            ("光轴高度", self.beam_height),
            ("桌面网格", self.grid),
            ("桌面厚度", self.thickness),
        ):
            if not math.isfinite(float(value)) or float(value) <= 0:
                raise ValueError(f"{name}必须是大于 0 的有限数，收到 {value!r}")

        if self.beam_height <= self.thickness:
            raise ValueError("光轴高度必须高于桌面厚度")

    @property
    def half_width(self) -> float:
        return self.width / 2.0

    @property
    def half_depth(self) -> float:
        return self.depth / 2.0

    @property
    def surface_y(self) -> float:
        return 0.0


@dataclass(frozen=True, slots=True)
class World:
    """一个实验场景所处的世界。"""

    table: OpticalTable = field(default_factory=OpticalTable)
    meters_per_unit: float = 0.25

    def __post_init__(self) -> None:
        if not math.isfinite(float(self.meters_per_unit)) or self.meters_per_unit <= 0:
            raise ValueError("meters_per_unit 必须是大于 0 的有限数")


DEFAULT_WORLD = World()
