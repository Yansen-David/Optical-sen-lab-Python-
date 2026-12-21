"""反射实验的数据模型：参数、结果与光路场景。

这里只放"数据长什么样"，不放公式（公式在 ``physics.py``），
也不放画布尺寸/绘制代码（布局在 ``application.reflection_engine``）。
"""

from __future__ import annotations

import math
from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class ReflectionSetup:
    """反射定律实验参数（角度制）。

    ``azimuth_deg`` 是入射面绕法线（+y）的方位角：0° 时入射光在 x-y 平面内，
    90° 时转到 z-y 平面；它只影响 3D 视图。
    """

    incident_deg: float
    azimuth_deg: float = 0.0

    def __post_init__(self) -> None:
        if not math.isfinite(float(self.incident_deg)):
            raise ValueError("入射角必须是有限实数")
        if not 0.0 <= self.incident_deg < 90.0:
            raise ValueError("入射角必须在 [0, 90) 度之间（90° 时法线方向退化）")

        azimuth = float(self.azimuth_deg)
        if not math.isfinite(azimuth):
            raise ValueError("方位角必须是有限实数")
        object.__setattr__(self, "azimuth_deg", azimuth % 360.0)


@dataclass(frozen=True, slots=True)
class ReflectionResult:
    """反射实验记录：角度 + 两条光线的单位方向向量。

    方向约定：原点在镜面入射点，+x 向右、+y 向上；
    入射光从左上方射向原点，反射光从原点射向右上方。
    """

    setup: ReflectionSetup
    incident_rad: float
    reflected_deg: float
    incident_direction: tuple[float, float]
    reflected_direction: tuple[float, float]


Point = tuple[float, float]


@dataclass(frozen=True, slots=True)
class Segment:
    """平面线段（屏幕坐标），供 matplotlib / Qt / Web 等任意渲染端直接使用。"""

    start: Point
    end: Point


@dataclass(frozen=True, slots=True)
class ReflectionScene:
    """反射光路图的几何场景：界面只负责把四条线段画出来。

    场景只保存坐标，不保存画布尺寸；光线长度、镜面半宽由
    ``application.reflection_engine`` 在构建场景时决定。
    """

    result: ReflectionResult
    mirror: Segment
    normal: Segment
    incident_ray: Segment
    reflected_ray: Segment


Point3D = tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class ReflectionResult3D:
    """3D 反射记录：角度 + 两条光线的三维单位方向向量。

    坐标约定：镜面为 y=0 平面，法线为 +y；入射光从上方射向原点。
    """

    setup: ReflectionSetup
    incident_rad: float
    reflected_deg: float
    incident_direction: Point3D
    reflected_direction: Point3D


@dataclass(frozen=True, slots=True)
class Segment3D:
    """三维线段，供 matplotlib 3D / WebGL 等渲染端使用。"""

    start: Point3D
    end: Point3D


@dataclass(frozen=True, slots=True)
class ReflectionScene3D:
    """3D 光路场景：镜面四角 + 法线 + 两条光线。"""

    result: ReflectionResult3D
    mirror_corners: tuple[Point3D, Point3D, Point3D, Point3D]
    normal: Segment3D
    incident_ray: Segment3D
    reflected_ray: Segment3D


__all__ = [
    "Point",
    "Point3D",
    "ReflectionResult",
    "ReflectionResult3D",
    "ReflectionScene",
    "ReflectionScene3D",
    "ReflectionSetup",
    "Segment",
    "Segment3D",
]
