"""反射领域：角度与方向向量（纯物理）。"""

from __future__ import annotations

import math

import pytest

from optical_lab.domain.reflection import (
    ReflectionSetup,
    incident_direction,
    reflect_angle,
    reflected_direction,
    simulate_reflection,
)

ROOT_HALF = math.sqrt(2) / 2


@pytest.mark.parametrize("angle", [0.0, 15.0, 30.0, 45.0, 89.0])
def test_reflect_angle_equals_incidence(angle: float) -> None:
    assert reflect_angle(angle) == pytest.approx(angle)


@pytest.mark.parametrize("angle", [-1.0, 90.0, 120.0, float("nan")])
def test_reflect_angle_rejects_out_of_range(angle: float) -> None:
    with pytest.raises(ValueError):
        reflect_angle(angle)


def test_incident_direction_points_down_right() -> None:
    dx, dy = incident_direction(45.0)
    assert dx == pytest.approx(ROOT_HALF)
    assert dy == pytest.approx(-ROOT_HALF)


def test_reflected_direction_points_up_right() -> None:
    dx, dy = reflected_direction(45.0)
    assert dx == pytest.approx(ROOT_HALF)
    assert dy == pytest.approx(ROOT_HALF)


@pytest.mark.parametrize("angle", [0.0, 45.0, 60.0, 89.0])
def test_directions_are_unit_vectors(angle: float) -> None:
    for dx, dy in (incident_direction(angle), reflected_direction(angle)):
        assert math.hypot(dx, dy) == pytest.approx(1.0)


def test_simulate_reflection_builds_record() -> None:
    result = simulate_reflection(ReflectionSetup(30.0))
    assert result.incident_rad == pytest.approx(math.radians(30.0))
    assert result.reflected_deg == pytest.approx(30.0)
    assert result.incident_direction[1] < 0 < result.reflected_direction[1]
