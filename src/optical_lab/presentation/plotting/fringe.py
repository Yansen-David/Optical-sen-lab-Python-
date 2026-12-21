"""双缝实验的 2D/3D 渲染适配器。

物理纹理由 ``DoubleSlitPattern`` 提供；这里只负责转成通用图元并调渲染层。
"""

from __future__ import annotations

from pathlib import Path

from matplotlib.axes import Axes
from matplotlib.figure import Figure

from optical_lab.application.double_slit_rig import DoubleSlitRig
from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.domain.interference import DoubleSlitPattern
from optical_lab.presentation.plotting.double_slit_view import build_double_slit_scene
from optical_lab.presentation.plotting.style import apply_style
from optical_lab.rendering import RenderOptions, draw_scene, plot_scene, save_scene
from optical_lab.scene import DEFAULT_WORLD, World

_CAMERA_3D = {
    "camera_elev": 28.0,
    "camera_azim": -65.0,
    "camera_zoom": 1.45,
}


def _options(config: AppConfig, mode: str, *, show: bool | None = None) -> RenderOptions:
    options = {
        "mode": mode,
        "figure_size": config.figure_size,
        "dpi": config.dpi,
        "show": config.show_figure if show is None else show,
        "title_size": 12.5,
    }
    if mode == "3d":
        options.update(_CAMERA_3D)
    return RenderOptions(**options)


def draw_double_slit(
    ax: Axes,
    pattern: DoubleSlitPattern,
    config: AppConfig = DEFAULT_CONFIG,
    *,
    world: World = DEFAULT_WORLD,
    rig: DoubleSlitRig | None = None,
) -> None:
    apply_style(config)
    draw_scene(
        ax,
        build_double_slit_scene(pattern, world, rig),
        _options(config, "2d", show=False),
    )


def plot_double_slit(
    pattern: DoubleSlitPattern,
    config: AppConfig = DEFAULT_CONFIG,
    world: World = DEFAULT_WORLD,
    rig: DoubleSlitRig | None = None,
) -> Figure:
    apply_style(config)
    return plot_scene(build_double_slit_scene(pattern, world, rig), _options(config, "2d"))


def draw_double_slit_3d(
    ax: Axes,
    pattern: DoubleSlitPattern,
    config: AppConfig = DEFAULT_CONFIG,
    *,
    world: World = DEFAULT_WORLD,
    rig: DoubleSlitRig | None = None,
    reset_view: bool = False,
) -> None:
    apply_style(config)
    draw_scene(
        ax,
        build_double_slit_scene(pattern, world, rig),
        _options(config, "3d", show=False),
        reset_view=reset_view,
    )


def plot_double_slit_3d(
    pattern: DoubleSlitPattern,
    config: AppConfig = DEFAULT_CONFIG,
    world: World = DEFAULT_WORLD,
    rig: DoubleSlitRig | None = None,
) -> Figure:
    apply_style(config)
    return plot_scene(build_double_slit_scene(pattern, world, rig), _options(config, "3d"))


def save_double_slit(
    pattern: DoubleSlitPattern,
    path: str | Path,
    config: AppConfig = DEFAULT_CONFIG,
    *,
    world: World = DEFAULT_WORLD,
    rig: DoubleSlitRig | None = None,
    dpi: int = 200,
) -> Path:
    apply_style(config)
    return save_scene(
        build_double_slit_scene(pattern, world, rig),
        path,
        _options(config, "2d", show=False),
        dpi=dpi,
    )


def save_double_slit_3d(
    pattern: DoubleSlitPattern,
    path: str | Path,
    config: AppConfig = DEFAULT_CONFIG,
    *,
    world: World = DEFAULT_WORLD,
    rig: DoubleSlitRig | None = None,
    dpi: int = 200,
) -> Path:
    apply_style(config)
    return save_scene(
        build_double_slit_scene(pattern, world, rig),
        path,
        _options(config, "3d", show=False),
        dpi=dpi,
    )


__all__ = [
    "draw_double_slit",
    "draw_double_slit_3d",
    "plot_double_slit",
    "plot_double_slit_3d",
    "save_double_slit",
    "save_double_slit_3d",
]
