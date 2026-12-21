"""CLI 双缝用例：确认它使用新的几何/pattern 引擎，而不是旧的一维路径。"""

from __future__ import annotations

import pytest

from optical_lab.config import DEFAULT_CONFIG
from optical_lab.domain.models import DoubleSlitSetup, Length, LengthUnit
from optical_lab.presentation import cli_experiments


def test_run_double_slit_uses_pattern_engine(monkeypatch: pytest.MonkeyPatch) -> None:
    setup = DoubleSlitSetup(
        wavelength=Length(532, LengthUnit.NANOMETER),
        slit_spacing=Length(0.5, LengthUnit.MILLIMETER),
        screen_distance_m=1.0,
        screen_start_m=-0.01,
        screen_end_m=0.01,
    )
    captured: dict[str, object] = {}

    monkeypatch.setattr(
        cli_experiments.console,
        "ask_double_slit_setup",
        lambda config: setup,
    )
    monkeypatch.setattr(cli_experiments.plotting, "apply_style", lambda config: None)

    def fake_plot(pattern, config=DEFAULT_CONFIG, world=None, **kwargs) -> None:
        captured["pattern"] = pattern

    monkeypatch.setattr(cli_experiments.plotting, "plot_double_slit", fake_plot)
    cli_experiments.run_double_slit(DEFAULT_CONFIG)

    pattern = captured["pattern"]
    assert pattern.intensity.shape == (101, 401)
    assert pattern.geometry.slit_spacing_m == pytest.approx(0.5e-3)
    assert pattern.u_m[-1] - pattern.u_m[0] == pytest.approx(0.02)
