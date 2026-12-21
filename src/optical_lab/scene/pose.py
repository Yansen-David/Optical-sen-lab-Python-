"""装置在实验桌上的位姿。

``Pose`` 只描述“在哪里、朝哪边”，不描述器材类型，也不包含任何光学公式。
坐标使用场景单位；要换成米时由 rig 统一乘 ``World.meters_per_unit``。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

Point3 = tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class Pose:
    """位置 + 绕竖直轴的偏航角。

    - ``position``：场景单位，``(x, y, z)``，y 是高度；
    - ``yaw_deg``：绕 y 轴旋转，0° 表示器材本地 z 轴指向世界 +z。
    """

    position: Point3
    yaw_deg: float = 0.0

    def __post_init__(self) -> None:
        position = tuple(float(value) for value in self.position)
        if len(position) != 3 or not all(math.isfinite(value) for value in position):
            raise ValueError("Pose.position 必须是三个有限实数")
        yaw = float(self.yaw_deg)
        if not math.isfinite(yaw):
            raise ValueError("Pose.yaw_deg 必须是有限数")
        object.__setattr__(self, "position", position)
        object.__setattr__(self, "yaw_deg", yaw % 360.0)

    def moved(self, x: float, z: float) -> Pose:
        """只改桌面上的 x/z，保留高度和朝向。"""
        return Pose((float(x), self.position[1], float(z)), self.yaw_deg)

    def turned(self, yaw_deg: float) -> Pose:
        return Pose(self.position, yaw_deg)

    def axis(self) -> Point3:
        """本地 z 轴在世界中的方向（水平面内）。"""
        angle = math.radians(self.yaw_deg)
        return (math.sin(angle), 0.0, math.cos(angle))


__all__ = ["Point3", "Pose"]
