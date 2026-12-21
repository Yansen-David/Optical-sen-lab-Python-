"""matplotlib 3D 渲染层测试。"""

from __future__ import annotations

from pathlib import Path

import pytest
from matplotlib.figure import Figure

from optical_lab.application.reflection_engine import compute_reflection_3d
from optical_lab.presentation.plotting.ray3d import (
    draw_reflection_3d,
    save_reflection_3d,
)


@pytest.fixture
def axis():
    figure = Figure(figsize=(4, 4))
    ax = figure.add_subplot(111, projection="3d")
    yield ax
    figure.clear()


def test_draw_3d_creates_scene(axis) -> None:
    scene = compute_reflection_3d(45.0, 30.0)
    draw_reflection_3d(axis, scene)

    assert "3D" in axis.get_title()
    assert axis.get_zlim()[1] > 0
    assert len(axis.collections) >= 3  # 镜面 + 两条光线箭头


def test_draw_3d_can_redraw(axis) -> None:
    draw_reflection_3d(axis, compute_reflection_3d(30.0, 0.0))
    draw_reflection_3d(axis, compute_reflection_3d(60.0, 90.0))

    assert "60.0" in axis.get_title()
    assert len(axis.collections) >= 3


def test_draw_3d_rejects_2d_axes() -> None:
    figure = Figure()
    ax = figure.add_subplot(111)
    with pytest.raises(TypeError):
        draw_reflection_3d(ax, compute_reflection_3d(45.0))


def test_save_3d_writes_png() -> None:
    target = Path(__file__).with_name("_reflection_3d_test.png")
    try:
        path = save_reflection_3d(compute_reflection_3d(45.0, 30.0), target)
        assert path.exists()
        assert path.stat().st_size > 1000
    finally:
        target.unlink(missing_ok=True)
