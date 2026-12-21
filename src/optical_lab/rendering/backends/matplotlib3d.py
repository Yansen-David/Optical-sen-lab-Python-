"""matplotlib 3D 后端：把世界坐标 (x,y,z) 映射到绘图坐标 (x,z,y)。"""

from __future__ import annotations

import math

import numpy as np
from matplotlib import colormaps
from matplotlib.axes import Axes
from mpl_toolkits.mplot3d.art3d import Poly3DCollection

from optical_lab.rendering.options import RenderOptions
from optical_lab.rendering.primitives import (
    Arrow,
    Label,
    Marker,
    Plane,
    Polyline,
    ScreenTexture,
    Segment,
)
from optical_lab.rendering.scene import RenderScene
from optical_lab.scene import OpticalTable

TABLE_EDGE = "#94a3b8"
TABLE_TOP = "#f1f5f9"
TABLE_GRID = "#dbe4ef"
TABLE_LABEL = "#64748b"


def draw(
    ax: Axes,
    scene: RenderScene,
    options: RenderOptions,
    *,
    reset_view: bool = False,
) -> None:
    ax.clear()
    ax.computed_zorder = False
    ax.set_facecolor("white")
    ax.figure.patch.set_facecolor("white")

    if scene.table is not None:
        _draw_table(ax, scene.table)

    for primitive in scene.primitives:
        if isinstance(primitive, Segment):
            points = _to_plot(primitive.start), _to_plot(primitive.end)
            ax.plot(
                [points[0][0], points[1][0]],
                [points[0][1], points[1][1]],
                [points[0][2], points[1][2]],
                color=primitive.color,
                linewidth=primitive.width,
                linestyle=primitive.linestyle,
                zorder=primitive.zorder,
            )
        elif isinstance(primitive, Arrow):
            start = _to_plot(primitive.start)
            vector = _vector_to_plot(
                (
                    primitive.end[0] - primitive.start[0],
                    primitive.end[1] - primitive.start[1],
                    primitive.end[2] - primitive.start[2],
                )
            )
            ax.quiver(
                *start,
                *vector,
                color=primitive.color,
                linewidth=primitive.width,
                arrow_length_ratio=0.12,
                normalize=False,
                zorder=primitive.zorder,
            )
        elif isinstance(primitive, Polyline):
            points = [_to_plot(point) for point in primitive.points]
            ax.plot(
                [point[0] for point in points],
                [point[1] for point in points],
                [point[2] for point in points],
                color=primitive.color,
                linewidth=primitive.width,
                linestyle=primitive.linestyle,
                zorder=primitive.zorder,
            )
        elif isinstance(primitive, Plane):
            points = [_to_plot(point) for point in primitive.corners]
            collection = Poly3DCollection(
                [points],
                facecolors=primitive.color,
                alpha=primitive.alpha,
                edgecolors=primitive.edge_color or primitive.color,
                linewidths=primitive.edge_width,
                zorder=primitive.zorder,
            )
            ax.add_collection3d(collection)
        elif isinstance(primitive, Marker):
            position = _to_plot(primitive.position)
            ax.scatter(
                [position[0]],
                [position[1]],
                [position[2]],
                s=primitive.size,
                color=primitive.color,
                depthshade=False,
                zorder=primitive.zorder,
            )
        elif isinstance(primitive, ScreenTexture):
            _draw_screen_texture(ax, primitive)
        elif isinstance(primitive, Label):
            position = _to_plot(primitive.position)
            kwargs = {}
            if primitive.background:
                kwargs["bbox"] = {
                    "boxstyle": "round,pad=0.18",
                    "facecolor": "white",
                    "edgecolor": "none",
                    "alpha": 0.85,
                }
            ax.text(
                *position,
                primitive.text,
                color=primitive.color,
                fontsize=primitive.fontsize,
                ha=primitive.ha,
                va=primitive.va,
                zorder=primitive.zorder,
                **kwargs,
            )

    _set_limits(ax, scene, options)
    _style_axes(ax)
    if reset_view or not getattr(ax, "_rendering_view_ready", False):
        ax.view_init(elev=options.camera_elev, azim=options.camera_azim)
        ax._rendering_view_ready = True
    if scene.title:
        ax.set_title(scene.title, fontsize=options.title_size, color="#334155", pad=8)


def _draw_table(ax: Axes, table: OpticalTable) -> None:
    half_w = table.half_width
    half_d = table.half_depth
    step = max(table.grid, 2.0)

    x, y = np.meshgrid(
        np.linspace(-half_w, half_w, 2),
        np.linspace(-half_d, half_d, 2),
    )
    z = np.zeros_like(x)
    ax.plot_surface(
        x,
        y,
        z,
        color=TABLE_TOP,
        alpha=0.95,
        linewidth=0,
        shade=False,
        antialiased=True,
        zorder=0,
    )

    for offset in np.arange(-half_w, half_w + step / 2, step):
        ax.plot(
            [offset, offset],
            [-half_d, half_d],
            [0.0, 0.0],
            color=TABLE_GRID,
            linewidth=0.7,
            zorder=0.5,
        )
    for offset in np.arange(-half_d, half_d + step / 2, step):
        ax.plot(
            [-half_w, half_w],
            [offset, offset],
            [0.0, 0.0],
            color=TABLE_GRID,
            linewidth=0.7,
            zorder=0.5,
        )

    ax.plot(
        [-half_w, half_w, half_w, -half_w, -half_w],
        [-half_d, -half_d, half_d, half_d, -half_d],
        [0.0] * 5,
        color=TABLE_EDGE,
        linewidth=1.2,
        zorder=1,
    )
    ax.text(
        half_w - 0.4,
        half_d - 0.4,
        0.05,
        "实验桌",
        color=TABLE_LABEL,
        fontsize=9,
        ha="right",
        va="bottom",
        zorder=10,
    )


def _draw_screen_texture(ax: Axes, texture: ScreenTexture) -> None:
    data = texture.intensity
    stride = max(1, math.ceil(max(data.shape) / 100))
    data = data[::stride, ::stride]
    if data.shape[0] < 2 or data.shape[1] < 2:
        data = np.pad(data, ((0, 1), (0, 1)), mode="edge")

    u = np.linspace(0.0, 1.0, data.shape[1])
    v = np.linspace(0.0, 1.0, data.shape[0])
    uu, vv = np.meshgrid(u, v)

    p00, p10, p11, p01 = (np.array(point, dtype=float) for point in texture.corners)
    points = (
        (1 - uu)[..., None] * (1 - vv)[..., None] * p00
        + uu[..., None] * (1 - vv)[..., None] * p10
        + uu[..., None] * vv[..., None] * p11
        + (1 - uu)[..., None] * vv[..., None] * p01
    )

    rgba = colormaps[texture.cmap](np.clip(data, 0.0, 1.0))
    rgba[..., 3] = texture.alpha
    ax.plot_surface(
        points[..., 0],
        points[..., 2],
        points[..., 1],
        facecolors=rgba,
        rstride=1,
        cstride=1,
        shade=False,
        linewidth=0,
        antialiased=False,
        zorder=texture.zorder,
    )


def _set_limits(ax: Axes, scene: RenderScene, options: RenderOptions) -> None:
    points = scene.points()
    if scene.table is not None:
        half_w = scene.table.half_width
        half_d = scene.table.half_depth
    else:
        half_w = max((abs(point[0]) for point in points), default=1.0)
        half_d = max((abs(point[2]) for point in points), default=1.0)

    x_min = min(-half_w, min((point[0] for point in points), default=-half_w))
    x_max = max(half_w, max((point[0] for point in points), default=half_w))
    y_min = min(-half_d, min((point[2] for point in points), default=-half_d))
    y_max = max(half_d, max((point[2] for point in points), default=half_d))
    z_max = max((point[1] for point in points), default=1.0)

    ax.set_xlim(x_min - 0.4, x_max + 0.4)
    ax.set_ylim(y_min - 0.4, y_max + 0.4)
    ax.set_zlim(0.0, z_max + 0.8)
    aspect = (
        x_max - x_min + 0.8,
        y_max - y_min + 0.8,
        z_max + 0.8,
    )
    try:
        ax.set_box_aspect(aspect, zoom=options.camera_zoom)
    except TypeError:  # matplotlib < 3.10
        ax.set_box_aspect(aspect)


def _style_axes(ax: Axes) -> None:
    for axis in (ax.xaxis, ax.yaxis, ax.zaxis):
        axis.set_pane_color((1.0, 1.0, 1.0, 0.0))
        axis.line.set_color((1.0, 1.0, 1.0, 0.0))
    ax.set_xticks([])
    ax.set_yticks([])
    ax.set_zticks([])
    ax.grid(False)


def _to_plot(point: tuple[float, float, float]) -> np.ndarray:
    x, y, z = point
    return np.array([x, z, y], dtype=float)


def _vector_to_plot(vector: tuple[float, float, float]) -> np.ndarray:
    x, y, z = vector
    return np.array([x, z, y], dtype=float)


__all__ = ["draw"]
