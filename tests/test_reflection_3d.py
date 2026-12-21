"""3D 反射：方向向量、反射定律与场景几何。"""

from __future__ import annotations

import math

import numpy as np
import pytest

from optical_lab.application.reflection_engine import compute_reflection, compute_reflection_3d
from optical_lab.config import DEFAULT_CONFIG
from optical_lab.domain.reflection import (
    ReflectionSetup,
    incident_direction_3d,
    reflected_direction_3d,
)
from optical_lab.scene import DEFAULT_WORLD

ROOT_HALF = math.sqrt(2) / 2
BEAM = DEFAULT_WORLD.table.beam_height


def test_azimuth_zero_matches_2d() -> None:
    scene_3d = compute_reflection_3d(45.0, 0.0)
    scene_2d = compute_reflection(45.0)

    assert scene_3d.result.incident_direction[2] == pytest.approx(0.0, abs=1e-12)
    assert scene_3d.result.incident_direction[:2] == pytest.approx(
        scene_2d.result.incident_direction
    )
    assert scene_3d.result.reflected_direction[:2] == pytest.approx(
        scene_2d.result.reflected_direction
    )


def test_azimuth_90_rotates_into_z_axis() -> None:
    dx, dy, dz = incident_direction_3d(45.0, 90.0)
    assert dx == pytest.approx(0.0, abs=1e-12)
    assert dy == pytest.approx(-ROOT_HALF)
    assert dz == pytest.approx(ROOT_HALF)


@pytest.mark.parametrize(("angle", "azimuth"), [(30.0, 0.0), (45.0, 35.0), (70.0, 210.0)])
def test_vector_reflection_law(angle: float, azimuth: float) -> None:
    incident = np.array(incident_direction_3d(angle, azimuth))
    reflected = np.array(reflected_direction_3d(angle, azimuth))
    normal = np.array([0.0, 1.0, 0.0])

    expected = incident - 2 * np.dot(incident, normal) * normal
    assert np.allclose(reflected, expected)
    assert np.linalg.norm(incident) == pytest.approx(1.0)
    assert np.linalg.norm(reflected) == pytest.approx(1.0)


def test_scene_geometry() -> None:
    scene = compute_reflection_3d(45.0, 30.0)
    origin = (0.0, BEAM, 0.0)

    assert len(scene.mirror_corners) == 4
    assert all(corner[0] == pytest.approx(0.0) for corner in scene.mirror_corners)
    assert all(
        abs(corner[1] - BEAM) == pytest.approx(DEFAULT_CONFIG.mirror_half_width)
        for corner in scene.mirror_corners
    )
    assert all(
        abs(corner[2]) == pytest.approx(DEFAULT_CONFIG.mirror_half_width)
        for corner in scene.mirror_corners
    )

    assert scene.normal.end == pytest.approx((-DEFAULT_CONFIG.ray_length, BEAM, 0.0))
    assert scene.incident_ray.end == pytest.approx(origin)
    assert math.dist(scene.incident_ray.start, origin) == pytest.approx(DEFAULT_CONFIG.ray_length)
    assert math.dist(scene.reflected_ray.end, origin) == pytest.approx(DEFAULT_CONFIG.ray_length)


def test_azimuth_is_normalized() -> None:
    setup = ReflectionSetup(30.0, 360.0)
    assert setup.azimuth_deg == pytest.approx(0.0)

    scene = compute_reflection_3d(30.0, 720.0)
    assert scene.result.setup.azimuth_deg == pytest.approx(0.0)


@pytest.mark.parametrize("azimuth", [float("nan"), float("inf")])
def test_rejects_bad_azimuth(azimuth: float) -> None:
    with pytest.raises(ValueError):
        compute_reflection_3d(30.0, azimuth)
