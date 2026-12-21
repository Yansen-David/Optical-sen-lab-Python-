"""与具体实验无关的渲染图元。"""

from __future__ import annotations

from dataclasses import dataclass
from typing import TypeAlias

import numpy as np

Point3: TypeAlias = tuple[float, float, float]
LineStyle: TypeAlias = str | tuple


@dataclass(frozen=True, slots=True)
class Segment:
    start: Point3
    end: Point3
    color: str
    width: float = 1.0
    linestyle: LineStyle = "solid"
    zorder: float = 2.0


@dataclass(frozen=True, slots=True)
class Arrow:
    start: Point3
    end: Point3
    color: str
    width: float = 2.2
    head: float = 16.0
    zorder: float = 5.0


@dataclass(frozen=True, slots=True)
class Polyline:
    points: tuple[Point3, ...]
    color: str
    width: float = 1.0
    linestyle: LineStyle = "solid"
    zorder: float = 2.0


@dataclass(frozen=True, slots=True)
class Plane:
    """任意平面多边形（镜面、光屏等）。"""

    corners: tuple[Point3, ...]
    color: str
    alpha: float = 0.5
    edge_color: str | None = None
    edge_width: float = 1.5
    zorder: float = 1.0


@dataclass(frozen=True, slots=True)
class Label:
    position: Point3
    text: str
    color: str
    fontsize: float = 9.0
    ha: str = "center"
    va: str = "center"
    background: bool = False
    zorder: float = 10.0


@dataclass(frozen=True, slots=True)
class Marker:
    position: Point3
    color: str
    size: float = 20.0
    zorder: float = 7.0


@dataclass(frozen=True, slots=True)
class ScreenTexture:
    """光屏上的一张二维强度纹理。

    四角顺序：``p00, p10, p11, p01``，分别对应
    ``(u_min, v_min), (u_max, v_min), (u_max, v_max), (u_min, v_max)``。
    纹理的第 0 行对应 ``v_min``，最后一列对应 ``u_max``。
    """

    corners: tuple[Point3, Point3, Point3, Point3]
    intensity: np.ndarray
    extent: tuple[float, float, float, float]
    unit: str = "mm"
    cmap: str = "gray"
    alpha: float = 1.0
    zorder: float = 3.0
    label: str = "光屏"

    def __post_init__(self) -> None:
        array = np.asarray(self.intensity, dtype=float)
        if array.ndim != 2 or array.size == 0:
            raise ValueError("屏幕纹理必须是二维非空数组")
        if not np.all(np.isfinite(array)):
            raise ValueError("屏幕纹理包含非有限值")
        if len(self.corners) != 4:
            raise ValueError("屏幕纹理必须有四个角点")
        for corner in self.corners:
            if len(corner) != 3 or not all(np.isfinite(corner)):
                raise ValueError("屏幕角点必须是三个有限实数")

        u0, u1, v0, v1 = self.extent
        if not all(np.isfinite((u0, u1, v0, v1))) or u0 >= u1 or v0 >= v1:
            raise ValueError("extent 必须是 (u0, u1, v0, v1) 且 u0<u1、v0<v1")
        if not 0.0 <= self.alpha <= 1.0:
            raise ValueError("alpha 必须在 [0, 1] 区间内")

        object.__setattr__(self, "intensity", array)
        object.__setattr__(self, "extent", (float(u0), float(u1), float(v0), float(v1)))


Primitive: TypeAlias = Segment | Arrow | Polyline | Plane | Label | Marker | ScreenTexture

__all__ = [
    "Arrow",
    "Label",
    "Marker",
    "Plane",
    "Polyline",
    "Primitive",
    "ScreenTexture",
    "Segment",
]
