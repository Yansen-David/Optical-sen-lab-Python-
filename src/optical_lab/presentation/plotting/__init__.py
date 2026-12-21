"""绘图子包：每个实验一个视图适配器，通用绘制交给 rendering。"""

from optical_lab.presentation.plotting.fringe import (
    draw_double_slit,
    draw_double_slit_3d,
    plot_double_slit,
    plot_double_slit_3d,
    save_double_slit,
    save_double_slit_3d,
)
from optical_lab.presentation.plotting.ray import plot_reflection
from optical_lab.presentation.plotting.ray3d import (
    draw_reflection_3d,
    plot_reflection_3d,
    save_reflection_3d,
)
from optical_lab.presentation.plotting.style import apply_style, resolve_cjk_font

__all__ = [
    "apply_style",
    "draw_double_slit",
    "draw_double_slit_3d",
    "draw_reflection_3d",
    "plot_double_slit",
    "plot_double_slit_3d",
    "plot_reflection",
    "plot_reflection_3d",
    "resolve_cjk_font",
    "save_double_slit",
    "save_double_slit_3d",
    "save_reflection_3d",
]
