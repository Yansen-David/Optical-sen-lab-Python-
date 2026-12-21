"""双缝干涉的物理模型。

两部分：

1. ``intensity``：远场、正入射、屏平行的一维公式（兼容旧版）；
2. ``DoubleSlitGeometry`` + ``simulate_pattern``：任意位置/朝向的光源、双缝、光屏，
   对光屏逐点计算两条光路的相位差，输出二维强度纹理。

所有长度单位都是米。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from optical_lab.domain.models import DoubleSlitResult, DoubleSlitSetup

Point3 = tuple[float, float, float]
Vec3 = tuple[float, float, float]


@dataclass(frozen=True, slots=True)
class DoubleSlitGeometry:
    """可移动双缝实验的几何。

    坐标约定：光源、两条缝、光屏中心都是世界坐标（米）。
    光屏用中心 + 两条正交单位向量 ``screen_u`` / ``screen_v`` 描述，
    因此可以任意平移和旋转。
    """

    wavelength_m: float
    source: Point3
    slit_a: Point3
    slit_b: Point3
    screen_center: Point3
    screen_u: Vec3
    screen_v: Vec3
    screen_width_m: float
    screen_height_m: float
    samples_u: int = 401
    samples_v: int = 81

    def __post_init__(self) -> None:
        wavelength = _positive(self.wavelength_m, "波长")
        width = _positive(self.screen_width_m, "光屏宽度")
        height = _positive(self.screen_height_m, "光屏高度")
        if self.samples_u < 2:
            raise ValueError("光屏横向采样点数至少为 2")
        if self.samples_v < 2:
            raise ValueError("光屏纵向采样点数至少为 2")

        source = _point3(self.source, "光源位置")
        slit_a = _point3(self.slit_a, "缝 A 位置")
        slit_b = _point3(self.slit_b, "缝 B 位置")
        screen_center = _point3(self.screen_center, "光屏中心")
        if math.dist(slit_a, slit_b) <= 0:
            raise ValueError("两条缝不能重合")

        u, v = _orthonormal_basis(self.screen_u, self.screen_v)

        object.__setattr__(self, "wavelength_m", wavelength)
        object.__setattr__(self, "source", source)
        object.__setattr__(self, "slit_a", slit_a)
        object.__setattr__(self, "slit_b", slit_b)
        object.__setattr__(self, "screen_center", screen_center)
        object.__setattr__(self, "screen_u", u)
        object.__setattr__(self, "screen_v", v)
        object.__setattr__(self, "screen_width_m", width)
        object.__setattr__(self, "screen_height_m", height)

    @property
    def slit_spacing_m(self) -> float:
        return math.dist(self.slit_a, self.slit_b)


@dataclass(frozen=True, slots=True)
class DoubleSlitPattern:
    """光屏上的二维强度纹理。"""

    geometry: DoubleSlitGeometry
    u_m: np.ndarray
    v_m: np.ndarray
    intensity: np.ndarray
    path_difference_m: np.ndarray

    def __post_init__(self) -> None:
        if self.u_m.ndim != 1 or self.v_m.ndim != 1:
            raise ValueError("u_m / v_m 必须是一维坐标")
        expected = (len(self.v_m), len(self.u_m))
        if self.intensity.shape != expected or self.path_difference_m.shape != expected:
            raise ValueError("强度/光程差数组形状必须与光屏采样网格一致")
        if not np.all(np.isfinite(self.intensity)):
            raise ValueError("强度数组包含非有限值")
        if np.any(self.intensity < -1e-9) or np.any(self.intensity > 1.0 + 1e-9):
            raise ValueError("相对光强必须在 [0, 1] 区间内")


def intensity(
    positions_m: np.ndarray,
    wavelength_m: float,
    slit_spacing_m: float,
    screen_distance_m: float,
) -> np.ndarray:
    """远场、正入射、光屏平行时的相对光强。

    ``I(y) = cos²(π · d · y / (λ · L))``

    这是新几何模型在“光源很远、缝屏平行、屏在正前方”时的特例。
    """
    wavelength = _positive(wavelength_m, "波长")
    spacing = _positive(slit_spacing_m, "双缝间距")
    distance = _positive(screen_distance_m, "缝到屏的距离")
    positions = np.asarray(positions_m, dtype=float)

    phase = np.pi * spacing * positions / (wavelength * distance)
    return np.cos(phase) ** 2


def simulate_pattern(geometry: DoubleSlitGeometry) -> DoubleSlitPattern:
    """对光屏逐点采样，计算二维干涉条纹。

    对每个屏幕点 P：

        d₁ = |L − S₁| + |P − S₁|
        d₂ = |L − S₂| + |P − S₂|
        I(P) = cos²(π (d₁ − d₂) / λ)

    其中 L 是光源，S₁/S₂ 是两条缝。
    """
    u = np.linspace(-geometry.screen_width_m / 2, geometry.screen_width_m / 2, geometry.samples_u)
    v = np.linspace(
        -geometry.screen_height_m / 2,
        geometry.screen_height_m / 2,
        geometry.samples_v,
    )
    uu, vv = np.meshgrid(u, v)

    center = np.array(geometry.screen_center, dtype=float)
    basis_u = np.array(geometry.screen_u, dtype=float)
    basis_v = np.array(geometry.screen_v, dtype=float)
    points = center + uu[..., None] * basis_u + vv[..., None] * basis_v

    slit_a = np.array(geometry.slit_a, dtype=float)
    slit_b = np.array(geometry.slit_b, dtype=float)
    source = np.array(geometry.source, dtype=float)

    path_a = np.linalg.norm(points - slit_a, axis=-1) + np.linalg.norm(source - slit_a)
    path_b = np.linalg.norm(points - slit_b, axis=-1) + np.linalg.norm(source - slit_b)
    delta = path_a - path_b

    phase = np.pi * delta / geometry.wavelength_m
    values = np.cos(phase) ** 2

    return DoubleSlitPattern(
        geometry=geometry,
        u_m=u,
        v_m=v,
        intensity=values,
        path_difference_m=delta,
    )


def simulate(setup: DoubleSlitSetup) -> DoubleSlitResult:
    """旧版一维流程：按实验参数采样屏幕并计算光强。"""
    positions = np.linspace(setup.screen_start_m, setup.screen_end_m, setup.samples)
    values = intensity(
        positions,
        wavelength_m=setup.wavelength.meters,
        slit_spacing_m=setup.slit_spacing.meters,
        screen_distance_m=setup.screen_distance_m,
    )
    return DoubleSlitResult(setup=setup, positions_m=positions, intensity=values)


def _positive(value: float, name: str) -> float:
    numeric = float(value)
    if not math.isfinite(numeric) or numeric <= 0:
        raise ValueError(f"{name}必须是大于 0 的有限数，收到 {value!r}")
    return numeric


def _point3(value: Point3, name: str) -> Point3:
    array = np.asarray(value, dtype=float)
    if array.shape != (3,) or not np.all(np.isfinite(array)):
        raise ValueError(f"{name}必须是三个有限实数")
    return (float(array[0]), float(array[1]), float(array[2]))


def _orthonormal_basis(u: Vec3, v: Vec3) -> tuple[Vec3, Vec3]:
    basis_u = np.asarray(u, dtype=float)
    basis_v = np.asarray(v, dtype=float)
    if basis_u.shape != (3,) or basis_v.shape != (3,):
        raise ValueError("光屏基向量必须是三维向量")
    if not np.all(np.isfinite(basis_u)) or not np.all(np.isfinite(basis_v)):
        raise ValueError("光屏基向量必须是有限实数")

    norm_u = np.linalg.norm(basis_u)
    if norm_u < 1e-12:
        raise ValueError("光屏 u 向量不能为零")
    basis_u /= norm_u

    basis_v = basis_v - np.dot(basis_u, basis_v) * basis_u
    norm_v = np.linalg.norm(basis_v)
    if norm_v < 1e-12:
        raise ValueError("光屏 u/v 向量不能平行")
    basis_v /= norm_v

    return (
        (float(basis_u[0]), float(basis_u[1]), float(basis_u[2])),
        (float(basis_v[0]), float(basis_v[1]), float(basis_v[2])),
    )


__all__ = [
    "DoubleSlitGeometry",
    "DoubleSlitPattern",
    "intensity",
    "simulate",
    "simulate_pattern",
]
