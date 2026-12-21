"""通用渲染层（与具体实验无关）。

只认识 ``RenderScene`` / 图元 / 实验桌，不认识反射、双缝或任何物理公式。
"""

from optical_lab.rendering.api import create_axes, draw_scene, plot_scene, save_scene
from optical_lab.rendering.options import RenderOptions
from optical_lab.rendering.primitives import (
    Arrow,
    Label,
    Marker,
    Plane,
    Polyline,
    Primitive,
    ScreenTexture,
    Segment,
)
from optical_lab.rendering.scene import RenderScene

__all__ = [
    "Arrow",
    "Label",
    "Marker",
    "Plane",
    "Polyline",
    "Primitive",
    "RenderOptions",
    "RenderScene",
    "ScreenTexture",
    "Segment",
    "create_axes",
    "draw_scene",
    "plot_scene",
    "save_scene",
]
