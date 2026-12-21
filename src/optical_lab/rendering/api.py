"""统一渲染入口：GUI / 独立窗口 / 保存图片都从这里走。"""

from __future__ import annotations

from pathlib import Path

import matplotlib.pyplot as plt
from matplotlib.axes import Axes
from matplotlib.figure import Figure

from optical_lab.rendering.backends import matplotlib2d, matplotlib3d
from optical_lab.rendering.options import RenderOptions
from optical_lab.rendering.scene import RenderScene


def create_axes(figure: Figure, mode: str) -> Axes:
    """按模式创建 2D / 3D 坐标轴。"""
    if mode == "3d":
        return figure.add_subplot(111, projection="3d")
    return figure.add_subplot(111)


def draw_scene(
    ax: Axes,
    scene: RenderScene,
    options: RenderOptions | None = None,
    *,
    reset_view: bool = False,
) -> None:
    """把通用场景画到已有坐标轴上；3D/2D 由坐标轴类型决定。"""
    options = options or RenderOptions()
    if hasattr(ax, "get_zlim"):
        matplotlib3d.draw(ax, scene, options, reset_view=reset_view)
    else:
        matplotlib2d.draw(ax, scene, options)


def plot_scene(scene: RenderScene, options: RenderOptions | None = None) -> Figure:
    """创建独立窗口并绘制。"""
    options = options or RenderOptions()
    fig = plt.figure(
        figsize=options.figure_size,
        dpi=options.dpi,
        layout="constrained",
    )
    ax = create_axes(fig, options.mode)
    draw_scene(ax, scene, options, reset_view=True)
    if options.show:
        plt.show()
    return fig


def save_scene(
    scene: RenderScene,
    path: str | Path,
    options: RenderOptions | None = None,
    *,
    dpi: int = 200,
) -> Path:
    """无界面导出图片。"""
    options = options or RenderOptions(show=False)
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)

    fig = Figure(
        figsize=options.figure_size,
        dpi=dpi,
        layout="constrained",
        facecolor="white",
    )
    ax = create_axes(fig, options.mode)
    draw_scene(ax, scene, options, reset_view=True)
    fig.savefig(target, dpi=dpi, bbox_inches="tight", facecolor="white")
    return target


__all__ = ["create_axes", "draw_scene", "plot_scene", "save_scene"]
