"""数据模型：构造即校验，非法参数在进入物理计算前就被拦住。"""

from __future__ import annotations

import pytest

from optical_lab.domain.models import DoubleSlitSetup, Length
from optical_lab.domain.reflection import ReflectionSetup
from optical_lab.domain.units import LengthUnit


def make_setup(**overrides: object) -> DoubleSlitSetup:
    params: dict[str, object] = {
        "wavelength": Length(532, LengthUnit.NANOMETER),
        "slit_spacing": Length(0.5, LengthUnit.MILLIMETER),
        "screen_distance_m": 1.0,
    }
    params.update(overrides)
    return DoubleSlitSetup(**params)  # type: ignore[arg-type]


def test_length_converts_to_meters() -> None:
    assert Length(532, LengthUnit.NANOMETER).meters == pytest.approx(5.32e-7)
    assert Length(0.5, LengthUnit.MILLIMETER).meters == pytest.approx(5e-4)


def test_length_display() -> None:
    assert str(Length(532, LengthUnit.NANOMETER)) == "532 nm"


@pytest.mark.parametrize("value", [0, -1, float("nan"), float("inf")])
def test_length_must_be_positive_finite(value: float) -> None:
    with pytest.raises(ValueError):
        Length(value, LengthUnit.NANOMETER)


def test_default_setup_is_valid() -> None:
    setup = make_setup()
    assert setup.samples == 2000
    assert setup.screen_end_m > setup.screen_start_m


def test_rejects_zero_screen_distance() -> None:
    with pytest.raises(ValueError, match="距离"):
        make_setup(screen_distance_m=0.0)


def test_rejects_reversed_screen_range() -> None:
    with pytest.raises(ValueError, match="终止位置"):
        make_setup(screen_start_m=0.01, screen_end_m=-0.01)


def test_rejects_too_few_samples() -> None:
    with pytest.raises(ValueError, match="采样"):
        make_setup(samples=1)


@pytest.mark.parametrize("angle", [0, 45, 89.9])
def test_reflection_setup_accepts_physical_angles(angle: float) -> None:
    assert ReflectionSetup(angle).incident_deg == angle


@pytest.mark.parametrize("angle", [-1, 90, 180, float("nan")])
def test_reflection_setup_rejects_bad_angles(angle: float) -> None:
    with pytest.raises(ValueError):
        ReflectionSetup(angle)
