"""ScreenTexture 图元与 2D/3D backend。"""

from __future__ import annotations

from pathlib import Path

import numpy as np
from matplotlib.figure import Figure

from optical_lab.rendering import (
    RenderOptions,
    RenderScene,
    ScreenTexture,
    draw_scene,
    save_scene,
)
from optical_lab.scene import DEFAULT_WORLD


def make_texture() -> ScreenTexture:
    rows, cols = 24, 36
    intensity = np.tile(np.linspace(0.0, 1.0, cols), (rows, 1))
    h = DEFAULT_WORLD.table.beam_height
    return ScreenTexture(
        corners=(
            (4.0, h - 1.0, -1.5),
            (4.0, h - 1.0, 1.5),
            (4.0, h + 1.0, 1.5),
            (4.0, h + 1.0, -1.5),
        ),
        intensity=intensity,
        extent=(-10.0, 10.0, -5.0, 5.0),
        unit="mm",
        label="光屏",
    )


def make_scene() -> RenderScene:
    return RenderScene(primitives=(make_texture(),), title="纹理测试", table=DEFAULT_WORLD.table)


def test_draw_texture_2d_adds_inset_and_colorbar() -> None:
    figure = Figure()
    ax = figure.add_subplot(111)
    draw_scene(ax, make_scene(), RenderOptions(mode="2d"))

    assert len(figure.axes) == 3  # 主图 + 光屏 inset + colorbar
    assert len(figure.axes[1].images) == 1
    assert ax.get_title() == "纹理测试"


def test_draw_texture_2d_redraw_replaces_inset() -> None:
    figure = Figure()
    ax = figure.add_subplot(111)
    draw_scene(ax, make_scene(), RenderOptions(mode="2d"))
    draw_scene(ax, make_scene(), RenderOptions(mode="2d"))

    assert len(figure.axes) == 3


def test_draw_texture_3d() -> None:
    figure = Figure()
    ax = figure.add_subplot(111, projection="3d")
    draw_scene(ax, make_scene(), RenderOptions(mode="3d"))

    assert len(ax.collections) >= 2  # 桌面 + 屏幕纹理
    assert ax.get_title() == "纹理测试"


def test_save_texture_scene() -> None:
    target = Path(__file__).with_name("_texture_test.png")
    try:
        out = save_scene(
            make_scene(),
            target,
            RenderOptions(mode="2d", show=False, figure_size=(5.0, 4.0)),
        )
        assert out.exists()
        assert out.stat().st_size > 1000
    finally:
        target.unlink(missing_ok=True)
