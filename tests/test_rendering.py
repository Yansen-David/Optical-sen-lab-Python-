"""通用渲染层测试：不依赖任何具体实验。"""

from __future__ import annotations

from pathlib import Path

from matplotlib.figure import Figure

from optical_lab.rendering import (
    Arrow,
    Label,
    Plane,
    Polyline,
    RenderOptions,
    RenderScene,
    Segment,
    draw_scene,
    save_scene,
)
from optical_lab.scene import DEFAULT_WORLD


def make_scene() -> RenderScene:
    return RenderScene(
        primitives=(
            Plane(
                ((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0), (0.0, 1.0, 0.0)),
                "#e2e8f0",
                alpha=0.5,
                edge_color="#475569",
            ),
            Segment((0.0, 1.0, 0.0), (1.0, 1.0, 0.0), "#475569", width=2.0),
            Arrow((0.0, 0.0, 0.0), (0.0, 2.0, 0.0), "#e11d48"),
            Polyline(((0.0, 0.0, 0.0), (1.0, 0.0, 0.0), (1.0, 1.0, 0.0)), "#2563eb"),
            Label((0.0, 1.0, 0.0), "测试", "#334155", background=True),
        ),
        title="通用场景",
        table=DEFAULT_WORLD.table,
    )


def test_draw_scene_2d() -> None:
    figure = Figure()
    ax = figure.add_subplot(111)
    draw_scene(ax, make_scene(), RenderOptions(mode="2d"))

    assert ax.get_title() == "通用场景"
    assert ax.get_aspect() == 1.0
    assert len(ax.lines) >= 3
    assert len(ax.texts) >= 1
    assert len(ax.patches) >= 1  # 镜面平面


def test_draw_scene_3d() -> None:
    figure = Figure()
    ax = figure.add_subplot(111, projection="3d")
    draw_scene(ax, make_scene(), RenderOptions(mode="3d"))

    assert ax.get_title() == "通用场景"
    assert ax.get_zlim()[1] > 0
    assert len(ax.collections) >= 2  # 镜面 + 箭头


def test_save_scene_writes_png() -> None:
    target = Path(__file__).with_name("_rendering_test.png")
    try:
        out = save_scene(
            make_scene(),
            target,
            RenderOptions(mode="3d", show=False, figure_size=(4.0, 3.0)),
        )
        assert out.exists()
        assert out.stat().st_size > 1000
    finally:
        target.unlink(missing_ok=True)
