"""双缝光强的远场公式测试（旧版一维公式）。"""

from __future__ import annotations

import numpy as np
import pytest

from optical_lab.domain.interference import intensity

WAVELENGTH_M = 532e-9
SLIT_SPACING_M = 0.5e-3
SCREEN_DISTANCE_M = 1.0


def _intensity_at(y: float) -> float:
    values = intensity(
        np.array([y]),
        wavelength_m=WAVELENGTH_M,
        slit_spacing_m=SLIT_SPACING_M,
        screen_distance_m=SCREEN_DISTANCE_M,
    )
    return float(values[0])


def test_central_fringe_is_bright() -> None:
    assert _intensity_at(0.0) == pytest.approx(1.0)


def test_first_dark_fringe() -> None:
    # I=0 当 π d y /(λ L) = π/2，即 y = λL / (2d)
    y_dark = WAVELENGTH_M * SCREEN_DISTANCE_M / (2 * SLIT_SPACING_M)
    assert _intensity_at(y_dark) == pytest.approx(0.0, abs=1e-9)


def test_first_bright_fringe() -> None:
    # 一级亮纹：y = λL / d
    y_bright = WAVELENGTH_M * SCREEN_DISTANCE_M / SLIT_SPACING_M
    assert _intensity_at(y_bright) == pytest.approx(1.0, abs=1e-9)


def test_intensity_is_normalized() -> None:
    positions = np.linspace(-0.01, 0.01, 2000)
    values = intensity(
        positions,
        wavelength_m=WAVELENGTH_M,
        slit_spacing_m=SLIT_SPACING_M,
        screen_distance_m=SCREEN_DISTANCE_M,
    )
    assert values.shape == positions.shape
    assert np.all(values >= -1e-12)
    assert np.all(values <= 1 + 1e-12)


@pytest.mark.parametrize(
    "kwargs",
    [
        {"wavelength_m": 0.0, "slit_spacing_m": 0.001, "screen_distance_m": 1.0},
        {"wavelength_m": 532e-9, "slit_spacing_m": 0.0, "screen_distance_m": 1.0},
        {"wavelength_m": 532e-9, "slit_spacing_m": 0.001, "screen_distance_m": 0.0},
    ],
)
def test_rejects_bad_parameters(kwargs: dict[str, float]) -> None:
    with pytest.raises(ValueError):
        intensity(np.array([0.0]), **kwargs)
