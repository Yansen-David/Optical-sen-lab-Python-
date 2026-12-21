"""可移动双缝几何：光屏采样、条纹位置与参数校验。"""

from __future__ import annotations

import numpy as np
import pytest

from optical_lab.application.double_slit_engine import (
    compute_double_slit_pattern,
    default_double_slit_geometry,
)
from optical_lab.domain.interference import DoubleSlitGeometry, simulate_pattern

WAVELENGTH_M = 532e-9
SLIT_SPACING_M = 0.5e-3
SCREEN_DISTANCE_M = 1.0


def geometry_with_screen(**overrides: float) -> DoubleSlitGeometry:
    base = {
        "wavelength_m": WAVELENGTH_M,
        "source": (-1e6, 0.0, 0.0),
        "slit_a": (0.0, 0.0, -SLIT_SPACING_M / 2),
        "slit_b": (0.0, 0.0, SLIT_SPACING_M / 2),
        "screen_center": (SCREEN_DISTANCE_M, 0.0, 0.0),
        "screen_u": (0.0, 0.0, 1.0),
        "screen_v": (0.0, 1.0, 0.0),
        "screen_width_m": 0.002,
        "screen_height_m": 0.001,
        "samples_u": 3,
        "samples_v": 3,
    }
    base.update(overrides)
    return DoubleSlitGeometry(**base)  # type: ignore[arg-type]


def test_default_geometry_has_bright_center() -> None:
    geometry = default_double_slit_geometry()
    pattern = compute_double_slit_pattern(geometry)

    assert pattern.intensity.shape == (geometry.samples_v, geometry.samples_u)
    center = pattern.intensity[geometry.samples_v // 2, geometry.samples_u // 2]
    assert center == pytest.approx(1.0)


def test_first_dark_fringe_on_3x3_screen() -> None:
    # 让光屏的三个采样点正好落在 -y_dark, 0, +y_dark
    y_dark = WAVELENGTH_M * SCREEN_DISTANCE_M / (2 * SLIT_SPACING_M)
    pattern = simulate_pattern(
        geometry_with_screen(
            screen_width_m=2 * y_dark,
            samples_u=3,
        )
    )

    assert pattern.u_m[1] == pytest.approx(0.0)
    assert pattern.intensity[1, 1] == pytest.approx(1.0)
    assert pattern.intensity[1, 2] == pytest.approx(0.0, abs=1e-4)
    assert pattern.intensity[1, 0] == pytest.approx(0.0, abs=1e-4)


def test_moving_screen_changes_pattern() -> None:
    near = simulate_pattern(geometry_with_screen(screen_center=(1.0, 0.0, 0.0)))
    far = simulate_pattern(geometry_with_screen(screen_center=(1.5, 0.0, 0.0)))

    assert not np.allclose(near.intensity, far.intensity)


def test_moving_source_off_axis_shifts_pattern() -> None:
    centered = simulate_pattern(geometry_with_screen(source=(-1.0, 0.0, 0.0)))
    shifted = simulate_pattern(geometry_with_screen(source=(-1.0, 0.0, 1e-3)))

    center_index = (1, 1)
    assert centered.intensity[center_index] == pytest.approx(1.0)
    assert shifted.intensity[center_index] < 0.99
    assert not np.allclose(centered.intensity, shifted.intensity)


def test_moving_slit_plate_shifts_pattern() -> None:
    centered = simulate_pattern(
        geometry_with_screen(
            source=(-1e6, 0.0, 0.0),
            slit_a=(0.0, 0.0, -SLIT_SPACING_M / 2),
            slit_b=(0.0, 0.0, SLIT_SPACING_M / 2),
        )
    )
    shifted = simulate_pattern(
        geometry_with_screen(
            source=(-1e6, 0.0, 0.0),
            slit_a=(0.0, 0.0, 1e-3 - SLIT_SPACING_M / 2),
            slit_b=(0.0, 0.0, 1e-3 + SLIT_SPACING_M / 2),
        )
    )

    assert centered.intensity[1, 1] == pytest.approx(1.0)
    assert shifted.intensity[1, 1] < 0.99
    assert not np.allclose(centered.intensity, shifted.intensity)


def test_screen_basis_is_normalized_and_orthogonalized() -> None:
    geometry = geometry_with_screen(screen_u=(0.0, 0.0, 2.0), screen_v=(0.0, 2.0, 2.0))
    u = np.array(geometry.screen_u)
    v = np.array(geometry.screen_v)

    assert np.linalg.norm(u) == pytest.approx(1.0)
    assert np.linalg.norm(v) == pytest.approx(1.0)
    assert np.dot(u, v) == pytest.approx(0.0, abs=1e-12)


def test_pattern_is_normalized() -> None:
    pattern = simulate_pattern(default_double_slit_geometry(samples_u=101, samples_v=21))
    assert np.all(pattern.intensity >= 0.0)
    assert np.all(pattern.intensity <= 1.0)


@pytest.mark.parametrize(
    "overrides",
    [
        {"slit_b": (0.0, 0.0, -SLIT_SPACING_M / 2)},  # 两缝重合
        {"screen_u": (0.0, 0.0, 0.0)},
        {"screen_v": (0.0, 0.0, 3.0)},  # 与 u 平行
        {"samples_u": 1},
        {"samples_v": 1},
        {"screen_width_m": 0.0},
    ],
)
def test_rejects_invalid_geometry(overrides: dict[str, object]) -> None:
    with pytest.raises(ValueError):
        geometry_with_screen(**overrides)  # type: ignore[arg-type]
