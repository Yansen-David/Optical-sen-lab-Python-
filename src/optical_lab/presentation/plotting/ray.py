"""反射实验的 2D 渲染适配器。

真正画图的是通用 ``optical_lab.rendering``；这里只负责把
``ReflectionScene`` 转成通用图元并套上配置。
"""

from __future__ import annotations

from pathlib import Path

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.domain.reflection import ReflectionScene
from optical_lab.presentation.plotting.reflection_view import build_reflection_scene_2d
from optical_lab.presentation.plotting.style import apply_style
from optical_lab.rendering import RenderOptions, draw_scene, plot_scene, save_scene
from optical_lab.scene import DEFAULT_WORLD, World


def draw_reflection(
    ax: Axes,
    scene: ReflectionScene,
    config: AppConfig = DEFAULT_CONFIG,
    *,
    world: World = DEFAULT_WORLD,
) -> None:
    apply_style(config)
    draw_scene(
        ax,
        build_reflection_scene_2d(scene, world),
        RenderOptions(mode="2d", title_size=12.5),
    )


def plot_reflection(
    scene: ReflectionScene,
    config: AppConfig = DEFAULT_CONFIG,
    world: World = DEFAULT_WORLD,
) -> Figure:
    apply_style(config)
    return plot_scene(
        build_reflection_scene_2d(scene, world),
        RenderOptions(
            mode="2d",
            figure_size=config.reflection_figure_size,
            dpi=config.dpi,
            show=config.show_figure,
            title_size=12.5,
        ),
    )


def save_reflection(
    scene: ReflectionScene,
    path: str | Path,
    config: AppConfig = DEFAULT_CONFIG,
    *,
    world: World = DEFAULT_WORLD,
    dpi: int = 200,
) -> Path:
    apply_style(config)
    return save_scene(
        build_reflection_scene_2d(scene, world),
        path,
        RenderOptions(
            mode="2d",
            figure_size=config.reflection_figure_size,
            dpi=config.dpi,
            show=False,
            title_size=12.5,
        ),
        dpi=dpi,
    )


__all__ = ["draw_reflection", "plot_reflection", "save_reflection"]
