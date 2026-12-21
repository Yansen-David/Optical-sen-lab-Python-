"""双缝视图：物理纹理 → 通用图元。"""

from __future__ import annotations

from pathlib import Path

from matplotlib.figure import Figure

from optical_lab.application.double_slit_engine import (
    compute_double_slit_pattern,
    default_double_slit_geometry,
)
from optical_lab.presentation.plotting.double_slit_view import build_double_slit_scene
from optical_lab.rendering import RenderOptions, ScreenTexture, draw_scene
from optical_lab.scene import DEFAULT_WORLD


def make_pattern():
    geometry = default_double_slit_geometry(samples_u=101, samples_v=31)
    return compute_double_slit_pattern(geometry)


def test_view_contains_screen_texture_and_table() -> None:
    scene = build_double_slit_scene(make_pattern(), DEFAULT_WORLD)

    assert scene.table is DEFAULT_WORLD.table
    assert any(isinstance(primitive, ScreenTexture) for primitive in scene.primitives)
    assert "双缝干涉" in scene.title
    assert "532" in scene.title
    assert "0.50" in scene.title


def test_view_texture_extent_is_mm() -> None:
    pattern = make_pattern()
    scene = build_double_slit_scene(pattern, DEFAULT_WORLD)
    texture = next(p for p in scene.primitives if isinstance(p, ScreenTexture))

    assert texture.unit == "mm"
    assert texture.extent[0] == -10.0
    assert texture.extent[1] == 10.0
    assert texture.intensity.shape == pattern.intensity.shape


def test_draw_double_slit_2d() -> None:
    figure = Figure(figsize=(6, 5))
    ax = figure.add_subplot(111)
    draw_scene(ax, build_double_slit_scene(make_pattern(), DEFAULT_WORLD), RenderOptions(mode="2d"))

    assert len(figure.axes) == 3  # 主图 + 光屏 inset + colorbar
    assert "双缝干涉" in ax.get_title()


def test_draw_double_slit_3d() -> None:
    figure = Figure(figsize=(6, 5))
    ax = figure.add_subplot(111, projection="3d")
    draw_scene(ax, build_double_slit_scene(make_pattern(), DEFAULT_WORLD), RenderOptions(mode="3d"))

    assert len(ax.collections) >= 3  # 桌面 + 双缝板 + 光屏纹理


def test_save_double_slit_view() -> None:
    from optical_lab.presentation.plotting.fringe import save_double_slit

    target = Path(__file__).with_name("_double_slit_view.png")
    try:
        out = save_double_slit(make_pattern(), target)
        assert out.exists()
        assert out.stat().st_size > 1000
    finally:
        target.unlink(missing_ok=True)


def test_save_double_slit_3d_view() -> None:
    from optical_lab.presentation.plotting.fringe import save_double_slit_3d

    target = Path(__file__).with_name("_double_slit_view_3d.png")
    try:
        out = save_double_slit_3d(make_pattern(), target)
        assert out.exists()
        assert out.stat().st_size > 1000
    finally:
        target.unlink(missing_ok=True)
