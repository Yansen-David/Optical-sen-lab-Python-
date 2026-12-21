"""反射定律与光线方向（纯物理，不含绘图布局）。

对应原程序 ``Optical_sen_s_lab_reflection.py`` 第 23–50 行。

坐标约定：原点在镜面入射点，+x 向右、+y 向上（镜面为 x 轴）。
角度约定：入射角 θ 是入射光线与法线（+y）的夹角，范围 [0°, 90°)。
"""

from __future__ import annotations

import math

from optical_lab.domain.angles import deg_to_rad
from optical_lab.domain.reflection.models import (
    Point3D,
    ReflectionResult,
    ReflectionResult3D,
    ReflectionSetup,
)


def reflect_angle(incident_deg: float) -> float:
    """反射定律：反射角 = 入射角（角度制）。

    这里刻意保留成一个函数，而不是让调用方直接复用角度值：
    "反射定律"是一条可替换、可测试的领域规则。以后若要做粗糙表面/漫反射，
    只需要换掉这个函数，CLI 和 GUI 都不用改。

    Raises:
        TypeError: 传入的不是实数。
        ValueError: 角度不在 [0, 90) 内。
    """
    return _incidence_deg(incident_deg)


def incident_direction(incident_deg: float) -> tuple[float, float]:
    """入射光的单位方向向量（从左上射向原点）。

    入射光朝右下方前进，所以 ``(dx, dy) = (sinθ, -cosθ)``。
    返回的是"传播方向"，不是位置。
    """
    theta = deg_to_rad(_incidence_deg(incident_deg))
    return math.sin(theta), -math.cos(theta)


def reflected_direction(incident_deg: float) -> tuple[float, float]:
    """反射光的单位方向向量（从原点射向右上）。

    反射光朝右上方前进，所以 ``(dx, dy) = (sinθ, +cosθ)``。
    """
    theta = deg_to_rad(_incidence_deg(incident_deg))
    return math.sin(theta), math.cos(theta)


def simulate_reflection(setup: ReflectionSetup) -> ReflectionResult:
    """把一次反射实验的角度与方向向量组装成结果对象。"""
    incident_rad = deg_to_rad(setup.incident_deg)
    return ReflectionResult(
        setup=setup,
        incident_rad=incident_rad,
        reflected_deg=reflect_angle(setup.incident_deg),
        incident_direction=incident_direction(setup.incident_deg),
        reflected_direction=reflected_direction(setup.incident_deg),
    )


def incident_direction_3d(
    incident_deg: float,
    azimuth_deg: float = 0.0,
) -> Point3D:
    """3D 入射光的单位方向向量（从上方射向原点）。

    镜面为 y=0，法线为 +y；方位角 φ 让入射面绕法线旋转：

        i = (sinθ·cosφ, -cosθ, sinθ·sinφ)
    """
    theta = deg_to_rad(_incidence_deg(incident_deg))
    phi = deg_to_rad(_azimuth_deg(azimuth_deg))
    horizontal = math.sin(theta)
    return (
        horizontal * math.cos(phi),
        -math.cos(theta),
        horizontal * math.sin(phi),
    )


def reflected_direction_3d(
    incident_deg: float,
    azimuth_deg: float = 0.0,
) -> Point3D:
    """3D 反射光的单位方向向量。

        r = (sinθ·cosφ, +cosθ, sinθ·sinφ)

    它满足向量形式的反射定律 ``r = i - 2(i·n)n``，其中 n = (0, 1, 0)。
    """
    theta = deg_to_rad(_incidence_deg(incident_deg))
    phi = deg_to_rad(_azimuth_deg(azimuth_deg))
    horizontal = math.sin(theta)
    return (
        horizontal * math.cos(phi),
        math.cos(theta),
        horizontal * math.sin(phi),
    )


def simulate_reflection_3d(setup: ReflectionSetup) -> ReflectionResult3D:
    """组装 3D 反射结果（角度 + 两个三维方向向量）。"""
    return ReflectionResult3D(
        setup=setup,
        incident_rad=deg_to_rad(setup.incident_deg),
        reflected_deg=reflect_angle(setup.incident_deg),
        incident_direction=incident_direction_3d(setup.incident_deg, setup.azimuth_deg),
        reflected_direction=reflected_direction_3d(setup.incident_deg, setup.azimuth_deg),
    )


def _incidence_deg(incident_deg: float) -> float:
    """统一校验入射角：``deg_to_rad`` 负责类型检查，这里负责物理范围。"""
    deg_to_rad(incident_deg)  # 非实数（含 bool）会抛 TypeError
    numeric = float(incident_deg)
    if not math.isfinite(numeric) or not 0.0 <= numeric < 90.0:
        raise ValueError(f"入射角必须在 [0, 90) 度之间，收到 {incident_deg!r}")
    return numeric


def _azimuth_deg(azimuth_deg: float) -> float:
    """校验方位角并归一化到 [0, 360)。"""
    deg_to_rad(azimuth_deg)
    numeric = float(azimuth_deg)
    if not math.isfinite(numeric):
        raise ValueError(f"方位角必须是有限实数，收到 {azimuth_deg!r}")
    return numeric % 360.0


__all__ = [
    "incident_direction",
    "incident_direction_3d",
    "reflect_angle",
    "reflected_direction",
    "reflected_direction_3d",
    "simulate_reflection",
    "simulate_reflection_3d",
]
