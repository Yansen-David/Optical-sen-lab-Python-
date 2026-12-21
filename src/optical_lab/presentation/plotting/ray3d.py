"""反射实验的 3D 渲染适配器。

通用渲染层负责画；这里只负责选 3D backend 和相机参数。
"""

from __future__ import annotations

from pathlib import Path

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.domain.reflection import ReflectionScene3D
from optical_lab.presentation.plotting.reflection_view import build_reflection_scene_3d
from optical_lab.presentation.plotting.style import apply_style
from optical_lab.rendering import RenderOptions, draw_scene, plot_scene, save_scene
from optical_lab.scene import DEFAULT_WORLD, World


def draw_reflection_3d(
    ax: Axes,
    scene: ReflectionScene3D,
    config: AppConfig = DEFAULT_CONFIG,
    *,
    world: World = DEFAULT_WORLD,
    reset_view: bool = False,
) -> None:
    if not hasattr(ax, "get_zlim"):
        raise TypeError("draw_reflection_3d() 需要 projection='3d' 的 Axes")
    apply_style(config)
    draw_scene(
        ax,
        build_reflection_scene_3d(scene, world),
        RenderOptions(
            mode="3d",
            camera_elev=config.camera_elev,
            camera_azim=config.camera_azim,
            title_size=12.5,
        ),
        reset_view=reset_view,
    )


def plot_reflection_3d(
    scene: ReflectionScene3D,
    config: AppConfig = DEFAULT_CONFIG,
    world: World = DEFAULT_WORLD,
) -> Figure:
    apply_style(config)
    return plot_scene(
        build_reflection_scene_3d(scene, world),
        RenderOptions(
            mode="3d",
            figure_size=config.reflection_figure_size,
            dpi=config.dpi,
            show=config.show_figure,
            camera_elev=config.camera_elev,
            camera_azim=config.camera_azim,
            title_size=12.5,
        ),
    )


def save_reflection_3d(
    scene: ReflectionScene3D,
    path: str | Path,
    config: AppConfig = DEFAULT_CONFIG,
    *,
    world: World = DEFAULT_WORLD,
    dpi: int = 200,
) -> Path:
    apply_style(config)
    return save_scene(
        build_reflection_scene_3d(scene, world),
        path,
        RenderOptions(
            mode="3d",
            figure_size=config.reflection_figure_size,
            dpi=config.dpi,
            show=False,
            camera_elev=config.camera_elev,
            camera_azim=config.camera_azim,
            title_size=12.5,
        ),
        dpi=dpi,
    )


__all__ = ["draw_reflection_3d", "plot_reflection_3d", "save_reflection_3d"]
