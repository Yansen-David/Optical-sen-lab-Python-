"""计算引擎接口契约：GUI 只依赖 ``compute_reflection`` 和 ``ReflectionScene``。

世界坐标：桌面 y=0，光轴高度 7，镜面竖直。
"""

from __future__ import annotations

import dataclasses
import math

import pytest

from optical_lab.application.reflection_engine import ReflectionScene, compute_reflection
from optical_lab.config import DEFAULT_CONFIG
from optical_lab.scene import DEFAULT_WORLD, OpticalTable, World

CONFIG = dataclasses.replace(DEFAULT_CONFIG, ray_length=5.0, mirror_half_width=6.0)
BEAM = DEFAULT_WORLD.table.beam_height
ROOT_HALF = math.sqrt(2) / 2


def test_returns_immutable_scene() -> None:
    scene = compute_reflection(45.0, CONFIG)
    assert isinstance(scene, ReflectionScene)
    assert scene.result.reflected_deg == pytest.approx(45.0)
    assert scene.result.incident_rad == pytest.approx(math.radians(45.0))


def test_scene_uses_plain_float_coordinates() -> None:
    scene = compute_reflection(30.0, CONFIG)
    segments = (scene.mirror, scene.normal, scene.incident_ray, scene.reflected_ray)
    for segment in segments:
        for point in (segment.start, segment.end):
            assert len(point) == 2
            assert all(isinstance(value, float) for value in point)


def test_scene_places_all_four_segments_on_table() -> None:
    scene = compute_reflection(45.0, CONFIG)

    assert scene.incident_ray.start == pytest.approx((-5 * ROOT_HALF, BEAM - 5 * ROOT_HALF))
    assert scene.incident_ray.end == pytest.approx((0.0, BEAM))
    assert scene.reflected_ray.start == pytest.approx((0.0, BEAM))
    assert scene.reflected_ray.end == pytest.approx((-5 * ROOT_HALF, BEAM + 5 * ROOT_HALF))

    assert scene.mirror.start == pytest.approx((0.0, BEAM - 6.0))
    assert scene.mirror.end == pytest.approx((0.0, BEAM + 6.0))
    assert scene.normal.start == pytest.approx((0.0, BEAM))
    assert scene.normal.end == pytest.approx((-5.0, BEAM))


def test_normal_incidence_rays_meet_on_axis() -> None:
    scene = compute_reflection(0.0, CONFIG)
    assert scene.incident_ray.start == pytest.approx((-5.0, BEAM))
    assert scene.incident_ray.end == pytest.approx((0.0, BEAM))
    assert scene.reflected_ray.end == pytest.approx((-5.0, BEAM))


def test_sweep_moves_reflected_ray_outward() -> None:
    x_ends = [
        compute_reflection(float(angle), CONFIG).reflected_ray.end[0] for angle in range(0, 90, 10)
    ]
    assert x_ends == sorted(x_ends)
    assert x_ends[0] == pytest.approx(-5.0)
    assert x_ends[-1] > -0.9


def test_rejects_out_of_range_angles() -> None:
    for angle in (-1.0, 90.0, 120.0):
        with pytest.raises(ValueError):
            compute_reflection(angle, CONFIG)


def test_rejects_non_numeric_angle() -> None:
    with pytest.raises(TypeError):
        compute_reflection("45", CONFIG)  # type: ignore[arg-type]


@pytest.mark.parametrize("bad", [0.0, -1.0, float("nan")])
def test_rejects_bad_layout_lengths(bad: float) -> None:
    with pytest.raises(ValueError):
        compute_reflection(30.0, dataclasses.replace(CONFIG, ray_length=bad))
    with pytest.raises(ValueError):
        compute_reflection(30.0, dataclasses.replace(CONFIG, mirror_half_width=bad))


def test_engine_respects_config_lengths() -> None:
    long_ray = dataclasses.replace(CONFIG, ray_length=10.0, mirror_half_width=12.0)
    scene = compute_reflection(30.0, long_ray)
    origin = (0.0, BEAM)
    assert math.dist(scene.reflected_ray.end, origin) == pytest.approx(10.0)
    assert math.dist(scene.mirror.start, scene.mirror.end) == pytest.approx(24.0)


def test_custom_world_moves_optical_axis() -> None:
    world = World(OpticalTable(beam_height=10.0))
    scene = compute_reflection(0.0, CONFIG, world)

    assert scene.normal.start == pytest.approx((0.0, 10.0))
    assert scene.mirror.start == pytest.approx((0.0, 4.0))
    assert scene.mirror.end == pytest.approx((0.0, 16.0))
