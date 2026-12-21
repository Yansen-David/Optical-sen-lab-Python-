"""反射实验计算引擎：GUI / CLI / Web 共用的唯一入口。

分层要点：

- ``domain.reflection`` 只算物理（局部坐标里的角度、方向向量）；
- 本模块负责用例编排，并把局部坐标映射到实验桌所在的世界坐标；
- 不 import matplotlib、不 ``input()``/``print()``，所以 GUI 可以直接调用。

世界坐标约定（见 ``optical_lab.scene``）：

- 桌面是 ``y = 0``，光轴高度是 ``table.beam_height``；
- 镜面竖直放置，法线指向 -x；
- 光线在桌面上方、镜面左侧传播。
"""

from __future__ import annotations

import math

from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.domain.reflection import (
    ReflectionResult,
    ReflectionResult3D,
    ReflectionScene,
    ReflectionScene3D,
    ReflectionSetup,
    Segment,
    Segment3D,
    simulate_reflection,
    simulate_reflection_3d,
)
from optical_lab.scene import DEFAULT_WORLD, World

__all__ = [
    "ReflectionScene",
    "ReflectionScene3D",
    "compute_reflection",
    "compute_reflection_3d",
]


def compute_reflection(
    incident_deg: float,
    config: AppConfig = DEFAULT_CONFIG,
    world: World = DEFAULT_WORLD,
) -> ReflectionScene:
    """计算一次反射实验，返回世界坐标下的 2D 场景。

    Args:
        incident_deg: 入射角（度），要求 ``0 ≤ θ < 90``。
        config: 提供 ``ray_length`` 和 ``mirror_half_width``。
        world: 提供桌面与光轴高度。

    Returns:
        ``ReflectionScene``：竖直镜面 + 法线 + 入射/反射光线。
    """
    setup = ReflectionSetup(incident_deg)
    result = simulate_reflection(setup)
    return _build_scene(
        result,
        ray_length=config.ray_length,
        mirror_half_width=config.mirror_half_width,
        beam_height=world.table.beam_height,
    )


def _build_scene(
    result: ReflectionResult,
    *,
    ray_length: float,
    mirror_half_width: float,
    beam_height: float,
) -> ReflectionScene:
    """局部坐标 -> 世界坐标：镜面立起来，原点抬到光轴高度。"""
    length = _positive(ray_length, "光线长度")
    width = _positive(mirror_half_width, "镜面半高")
    beam = _positive(beam_height, "光轴高度")

    dx_in, dy_in = result.incident_direction
    dx_out, dy_out = result.reflected_direction
    origin = (0.0, 0.0)

    return ReflectionScene(
        result=result,
        mirror=_segment(
            (-width, 0.0),
            (width, 0.0),
            beam,
        ),
        normal=_segment(origin, (0.0, length), beam),
        incident_ray=_segment(
            (-dx_in * length, -dy_in * length),
            origin,
            beam,
        ),
        reflected_ray=_segment(
            origin,
            (dx_out * length, dy_out * length),
            beam,
        ),
    )


def compute_reflection_3d(
    incident_deg: float,
    azimuth_deg: float = 0.0,
    config: AppConfig = DEFAULT_CONFIG,
    world: World = DEFAULT_WORLD,
) -> ReflectionScene3D:
    """计算一次 3D 反射实验，返回世界坐标下的场景。"""
    setup = ReflectionSetup(incident_deg, azimuth_deg)
    result = simulate_reflection_3d(setup)
    return _build_scene_3d(
        result,
        ray_length=config.ray_length,
        mirror_half_width=config.mirror_half_width,
        beam_height=world.table.beam_height,
    )


def _build_scene_3d(
    result: ReflectionResult3D,
    *,
    ray_length: float,
    mirror_half_width: float,
    beam_height: float,
) -> ReflectionScene3D:
    """局部坐标 -> 世界坐标（旋转 90° + 抬高到桌面之上）。"""
    length = _positive(ray_length, "光线长度")
    width = _positive(mirror_half_width, "镜面半高")
    beam = _positive(beam_height, "光轴高度")

    dx_in, dy_in, dz_in = result.incident_direction
    dx_out, dy_out, dz_out = result.reflected_direction
    origin = (0.0, 0.0, 0.0)

    return ReflectionScene3D(
        result=result,
        mirror_corners=(
            _to_world_3d((-width, 0.0, -width), beam),
            _to_world_3d((width, 0.0, -width), beam),
            _to_world_3d((width, 0.0, width), beam),
            _to_world_3d((-width, 0.0, width), beam),
        ),
        normal=Segment3D(
            start=_to_world_3d(origin, beam),
            end=_to_world_3d((0.0, length, 0.0), beam),
        ),
        incident_ray=Segment3D(
            start=_to_world_3d(
                (-dx_in * length, -dy_in * length, -dz_in * length),
                beam,
            ),
            end=_to_world_3d(origin, beam),
        ),
        reflected_ray=Segment3D(
            start=_to_world_3d(origin, beam),
            end=_to_world_3d(
                (dx_out * length, dy_out * length, dz_out * length),
                beam,
            ),
        ),
    )


def _to_world_2d(point: tuple[float, float], beam_height: float) -> tuple[float, float]:
    """局部 (x, y) -> 世界 (x, y)：镜面从 x 轴立到 y 轴。"""
    x, y = point
    return (-y, beam_height + x)


def _to_world_3d(
    point: tuple[float, float, float],
    beam_height: float,
) -> tuple[float, float, float]:
    """局部 (x, y, z) -> 世界 (x, y, z)。"""
    x, y, z = point
    return (-y, beam_height + x, z)


def _segment(
    start: tuple[float, float],
    end: tuple[float, float],
    beam_height: float,
) -> Segment:
    return Segment(
        start=_to_world_2d(start, beam_height),
        end=_to_world_2d(end, beam_height),
    )


def _positive(value: float, name: str) -> float:
    numeric = float(value)
    if not math.isfinite(numeric) or numeric <= 0:
        raise ValueError(f"{name}必须是大于 0 的有限数，收到 {value!r}")
    return numeric
