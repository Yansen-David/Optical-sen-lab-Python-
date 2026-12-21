"""matplotlib 2D 后端：把通用图元投影到 x-y 平面。"""

from __future__ import annotations

import numpy as np
from matplotlib.axes import Axes
from matplotlib.patches import Polygon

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


def draw(ax: Axes, scene: RenderScene, options: RenderOptions) -> None:
    _remove_old_insets(ax)
    ax.clear()
    ax.set_facecolor("white")
    ax.figure.patch.set_facecolor("white")

    if scene.table is not None:
        _draw_table(ax, scene.table)

    texture_index = 0
    for primitive in scene.primitives:
        if isinstance(primitive, Segment):
            ax.plot(
                [primitive.start[0], primitive.end[0]],
                [primitive.start[1], primitive.end[1]],
                color=primitive.color,
                linewidth=primitive.width,
                linestyle=primitive.linestyle,
                zorder=primitive.zorder,
            )
        elif isinstance(primitive, Arrow):
            ax.annotate(
                "",
                xy=primitive.end[:2],
                xytext=primitive.start[:2],
                arrowprops={
                    "arrowstyle": "-|>",
                    "color": primitive.color,
                    "lw": primitive.width,
                    "mutation_scale": primitive.head,
                    "shrinkA": 0,
                    "shrinkB": 0,
                },
                zorder=primitive.zorder,
            )
        elif isinstance(primitive, Polyline):
            ax.plot(
                [point[0] for point in primitive.points],
                [point[1] for point in primitive.points],
                color=primitive.color,
                linewidth=primitive.width,
                linestyle=primitive.linestyle,
                zorder=primitive.zorder,
            )
        elif isinstance(primitive, Plane):
            _draw_plane(ax, primitive)
        elif isinstance(primitive, Marker):
            ax.scatter(
                [primitive.position[0]],
                [primitive.position[1]],
                s=primitive.size,
                color=primitive.color,
                zorder=primitive.zorder,
            )
        elif isinstance(primitive, ScreenTexture):
            _draw_screen_texture(ax, primitive, texture_index)
            texture_index += 1
        elif isinstance(primitive, Label):
            _draw_label(ax, primitive)

    _set_limits(ax, scene)
    ax.set_aspect("equal", adjustable="box")
    ax.set_xticks([])
    ax.set_yticks([])
    ax.grid(False)
    for spine in ax.spines.values():
        spine.set_color("#e2e8f0")
    if scene.title:
        ax.set_title(scene.title, fontsize=options.title_size, color="#334155", pad=12)


def _remove_old_insets(ax: Axes) -> None:
    for child in list(ax.figure.axes):
        if getattr(child, "_optical_texture_inset", False):
            child.remove()


def _draw_screen_texture(ax: Axes, texture: ScreenTexture, index: int) -> None:
    position = ax.get_position()
    bounds = [
        position.x0 + 0.64 * position.width,
        position.y0 + (0.36 + 0.02 * index) * position.height,
        0.32 * position.width,
        0.30 * position.height,
    ]
    inset = ax.figure.add_axes(bounds)
    inset.set_in_layout(False)
    inset.set_zorder(10)
    inset._optical_texture_inset = True
    inset.set_facecolor("white")

    image = inset.imshow(
        texture.intensity,
        origin="lower",
        extent=texture.extent,
        cmap=texture.cmap,
        alpha=texture.alpha,
        aspect="auto",
        interpolation="nearest",
    )
    inset.set_title(texture.label, fontsize=9, color="#334155", pad=4)
    inset.set_xlabel(f"u ({texture.unit})", fontsize=8, color="#64748b")
    inset.set_ylabel(f"v ({texture.unit})", fontsize=8, color="#64748b")
    inset.tick_params(labelsize=7, colors="#64748b")
    for spine in inset.spines.values():
        spine.set_color("#cbd5e1")
    colorbar = inset.figure.colorbar(image, ax=inset, fraction=0.04, pad=0.02)
    colorbar.ax._optical_texture_inset = True
    colorbar.ax.tick_params(labelsize=6, colors="#64748b")


def _draw_table(ax: Axes, table: OpticalTable) -> None:
    half = table.half_width
    ax.fill_between(
        [-half, half],
        -table.thickness,
        0.0,
        color=TABLE_TOP,
        linewidth=0,
        zorder=0,
    )
    ax.plot([-half, half], [0.0, 0.0], color=TABLE_EDGE, linewidth=2.2, zorder=1)
    ax.plot(
        [-half, half],
        [-table.thickness, -table.thickness],
        color=TABLE_EDGE,
        linewidth=1.0,
        zorder=1,
    )
    for x in np.arange(-half, half + table.grid / 2, table.grid):
        ax.plot(
            [x, x],
            [-table.thickness * 0.55, 0.0],
            color=TABLE_GRID,
            linewidth=0.7,
            zorder=1,
        )
    ax.text(
        half - 0.2,
        0.18,
        "实验桌",
        color=TABLE_LABEL,
        fontsize=9,
        ha="right",
        va="bottom",
        zorder=6,
    )


def _draw_plane(ax: Axes, plane: Plane) -> None:
    points = [(x, y) for x, y, _ in plane.corners]
    xs = [point[0] for point in points]
    ys = [point[1] for point in points]
    color = plane.edge_color or plane.color

    if max(xs) - min(xs) < 1e-6:
        ax.plot(
            [xs[0], xs[0]],
            [min(ys), max(ys)],
            color=color,
            linewidth=max(plane.edge_width, 2.5),
            zorder=plane.zorder,
        )
    elif max(ys) - min(ys) < 1e-6:
        ax.plot(
            [min(xs), max(xs)],
            [ys[0], ys[0]],
            color=color,
            linewidth=max(plane.edge_width, 2.5),
            zorder=plane.zorder,
        )
    else:
        ax.add_patch(
            Polygon(
                points,
                closed=True,
                facecolor=plane.color,
                alpha=plane.alpha,
                edgecolor=plane.edge_color,
                linewidth=plane.edge_width,
                zorder=plane.zorder,
            )
        )


def _draw_label(ax: Axes, label: Label) -> None:
    kwargs = {}
    if label.background:
        kwargs["bbox"] = {
            "boxstyle": "round,pad=0.18",
            "facecolor": "white",
            "edgecolor": "none",
            "alpha": 0.85,
        }
    ax.text(
        label.position[0],
        label.position[1],
        label.text,
        color=label.color,
        fontsize=label.fontsize,
        ha=label.ha,
        va=label.va,
        zorder=label.zorder,
        **kwargs,
    )


def _set_limits(ax: Axes, scene: RenderScene) -> None:
    points = scene.points()
    if scene.table is not None:
        half_w = scene.table.half_width
        x_min, x_max = -half_w, half_w
        y_min = -0.8
    else:
        x_min = min((point[0] for point in points), default=-1.0)
        x_max = max((point[0] for point in points), default=1.0)
        y_min = min((point[1] for point in points), default=0.0) - 0.5

    if points:
        x_min = min(x_min, min(point[0] for point in points))
        x_max = max(x_max, max(point[0] for point in points))
        y_max = max(point[1] for point in points) + 0.9
    else:
        y_max = 1.0

    ax.set_xlim(x_min - 0.4, x_max + 0.4)
    ax.set_ylim(y_min, y_max)


__all__ = ["draw"]
