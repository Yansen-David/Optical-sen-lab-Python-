"""角度/弧度转换。"""

from __future__ import annotations

import math

import pytest

from optical_lab.domain.angles import deg_to_rad, rad_to_deg


def test_right_angle() -> None:
    assert deg_to_rad(90) == pytest.approx(math.pi / 2)


def test_round_trip() -> None:
    for angle in (0.0, 30.0, 45.0, 89.0):
        assert rad_to_deg(deg_to_rad(angle)) == pytest.approx(angle)


@pytest.mark.parametrize("bad", ["45", None, True, [45]])
def test_rejects_non_numeric(bad: object) -> None:
    with pytest.raises(TypeError):
        deg_to_rad(bad)  # type: ignore[arg-type]
