"""双缝实验计算引擎：GUI / CLI / 未来网页共用的入口。

这一层只负责“组装参数 -> 调物理 -> 返回数据”，不 import matplotlib。
"""

from __future__ import annotations

from optical_lab.domain.interference import (
    DoubleSlitGeometry,
    DoubleSlitPattern,
    simulate_pattern,
)

__all__ = [
    "compute_double_slit_pattern",
    "default_double_slit_geometry",
]


def compute_double_slit_pattern(
    geometry: DoubleSlitGeometry,
) -> DoubleSlitPattern:
    """计算一张光屏强度纹理。"""
    return simulate_pattern(geometry)


def default_double_slit_geometry(
    *,
    wavelength_nm: float = 532.0,
    slit_spacing_mm: float = 0.5,
    source_distance_m: float = 1.0,
    screen_distance_m: float = 1.0,
    screen_width_m: float = 0.02,
    screen_height_m: float = 0.01,
    samples_u: int = 401,
    samples_v: int = 101,
) -> DoubleSlitGeometry:
    """一个沿 x 轴摆放的默认双缝装置（长度单位：米）。

    - 光源：``(-source_distance, 0, 0)``
    - 双缝：``(0, 0, ±d/2)``
    - 光屏：``(screen_distance, 0, 0)``，横向为 z，纵向为 y
    """
    spacing = slit_spacing_mm * 1e-3
    return DoubleSlitGeometry(
        wavelength_m=wavelength_nm * 1e-9,
        source=(-source_distance_m, 0.0, 0.0),
        slit_a=(0.0, 0.0, -spacing / 2.0),
        slit_b=(0.0, 0.0, spacing / 2.0),
        screen_center=(screen_distance_m, 0.0, 0.0),
        screen_u=(0.0, 0.0, 1.0),
        screen_v=(0.0, 1.0, 0.0),
        screen_width_m=screen_width_m,
        screen_height_m=screen_height_m,
        samples_u=samples_u,
        samples_v=samples_v,
    )
