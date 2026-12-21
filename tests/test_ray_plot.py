"""matplotlib 渲染层：独立窗口与 GUI 共用的绘制函数。"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
import pytest
from matplotlib.figure import Figure

from optical_lab.application.reflection_engine import compute_reflection
from optical_lab.presentation.plotting.ray import draw_reflection, save_reflection


@pytest.fixture
def axis():
    figure = Figure(figsize=(4, 3))
    ax = figure.add_subplot(111)
    yield ax
    plt.close(figure)


def test_draw_reflection_adds_expected_artists(axis) -> None:
    scene = compute_reflection(45.0)
    draw_reflection(axis, scene)

    assert "45.0" in axis.get_title()
    assert axis.get_aspect() == 1.0
    assert len(axis.lines) >= 8


def test_draw_reflection_can_redraw(axis) -> None:
    draw_reflection(axis, compute_reflection(30.0))
    draw_reflection(axis, compute_reflection(60.0))

    assert "60.0" in axis.get_title()
    assert len(axis.lines) >= 8


def test_small_angle_has_no_angle_arcs(axis) -> None:
    draw_reflection(axis, compute_reflection(0.0))
    without_arcs = len(axis.lines)

    draw_reflection(axis, compute_reflection(45.0))
    with_arcs = len(axis.lines)

    assert with_arcs >= without_arcs + 2


def test_save_reflection_writes_png() -> None:
    target = Path(__file__).with_name("_reflection_test.png")
    try:
        scene = compute_reflection(30.0)
        out = save_reflection(scene, target)

        assert out.exists()
        assert out.stat().st_size > 1000
    finally:
        target.unlink(missing_ok=True)
