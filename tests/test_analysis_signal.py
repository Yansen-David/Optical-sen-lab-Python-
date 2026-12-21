"""一维条纹信号处理测试。"""

from __future__ import annotations

import numpy as np
import pytest

from optical_lab.analysis.baseline import estimate_spacing
from optical_lab.analysis.signal import (
    estimate_spacing_autocorrelation,
    estimate_spacing_fft,
    estimate_spacing_peaks,
    find_peaks,
    median_spacing,
)
from optical_lab.analysis.synthetic import SyntheticParams, make_profile


def _sine(period_px: float, count: int = 512, noise: float = 0.01) -> np.ndarray:
    x = np.arange(count, dtype=float)
    rng = np.random.default_rng(7)
    return 1.0 + 0.8 * np.cos(2.0 * np.pi * x / period_px) + rng.normal(0, noise, count)


def test_fft_recovers_sine_period() -> None:
    result = estimate_spacing_fft(_sine(40.0), dx=0.1)
    assert result.valid
    assert result.spacing_px == pytest.approx(40.0, rel=0.02)
    assert result.spacing == pytest.approx(4.0, rel=0.02)
    assert result.method == "fft"


def test_fft_keeps_wide_fringes_with_slow_baseline() -> None:
    """宽条纹不能被短窗口去基线当作“背景”减掉。"""
    count = 512
    x = np.arange(count, dtype=float)
    rng = np.random.default_rng(11)
    profile = (
        1.0
        + 0.8 * np.cos(2.0 * np.pi * x / 150.0)
        + 0.35 * (x / count)
        + 0.15 * np.cos(2.0 * np.pi * x / count)
        + rng.normal(0, 0.005, count)
    )
    result = estimate_spacing_fft(profile, dx=0.05)
    assert result.valid
    assert result.spacing_px == pytest.approx(150.0, rel=0.06)


def test_fft_ignores_narrow_sinc_envelope() -> None:
    """窄缝包络很宽时，FFT 不能把包络当成条纹周期。"""
    params = SyntheticParams(
        wavelength_m=532e-9,
        slit_spacing_m=0.25e-3,
        screen_distance_m=0.30,
        screen_width_m=0.020,
        slit_width_m=0.10e-3,
    )
    profile = make_profile(params, np.random.default_rng(7))
    result = estimate_spacing_fft(profile, params.dx_m)
    assert result.valid
    assert result.spacing_px == pytest.approx(params.fringe_spacing_px, rel=0.05)


def test_autocorrelation_recovers_sine_period() -> None:
    result = estimate_spacing_autocorrelation(_sine(40.0), dx=0.1)
    assert result.valid
    assert result.spacing_px == pytest.approx(40.0, rel=0.03)


def test_peak_method_recovers_sine_period() -> None:
    result = estimate_spacing_peaks(_sine(40.0), dx=0.1)
    assert result.valid
    assert result.spacing_px == pytest.approx(40.0, rel=0.03)
    assert result.n_peaks >= 5


def test_find_peaks_respects_min_distance() -> None:
    values = np.array([0, 1, 0, 2, 0, 3, 0, 2, 0], dtype=float)
    peaks = find_peaks(values, min_distance=2, prominence=0.1)
    assert peaks.tolist() == [1, 3, 5, 7]


def test_median_spacing() -> None:
    spacing, std, count = median_spacing(np.array([0.0, 2.0, 4.0, 6.0]))
    assert spacing == 2.0
    assert std == 0.0
    assert count == 4


def test_flat_signal_is_invalid() -> None:
    assert not estimate_spacing_fft(np.zeros(128), dx=1.0).valid
    assert not estimate_spacing_autocorrelation(np.zeros(128), dx=1.0).valid


def test_method_alias_and_rejection() -> None:
    assert estimate_spacing(_sine(32.0), 0.1, "ac").valid
    with pytest.raises(ValueError, match="未知方法"):
        estimate_spacing(_sine(32.0), 0.1, "magic")


def test_invalid_dx() -> None:
    with pytest.raises(ValueError, match="dx"):
        estimate_spacing_fft(_sine(32.0), 0.0)
