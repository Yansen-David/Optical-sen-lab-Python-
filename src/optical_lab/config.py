"""全局配置：把散落在业务代码里的"魔法数字"集中到一处。

这一层被 domain / application / presentation 共同读取，但它**不反向依赖**任何一层。
需要临时改配置时用 ``dataclasses.replace``，不要修改模块级常量。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path


@dataclass(frozen=True, slots=True)
class AppConfig:
    """应用级默认配置（不可变对象）。"""

    # ---- 双缝：屏幕范围（毫米），对应原程序的 -10 mm ~ 10 mm ----
    screen_start_mm: float = -10.0
    screen_end_mm: float = 10.0
    # ---- 双缝：屏幕取样点数（原程序写死 2000）----
    samples: int = 2000
    # ---- 双缝：光屏到双缝的距离（米，原程序默认 1）----
    screen_distance_m: float = 1.0

    # ---- 绘图 ----
    figure_size: tuple[float, float] = (10.0, 8.0)
    reflection_figure_size: tuple[float, float] = (7.6, 4.9)
    dpi: int = 100
    font_family: str = "SimHei"
    show_figure: bool = True
    output_dir: Path = field(default_factory=lambda: Path("output"))

    # ---- 反射光路图 ----
    ray_length: float = 5.0
    mirror_half_width: float = 6.0
    # ---- 3D 默认相机（仰角 / 方位角）----
    camera_elev: float = 26.0
    camera_azim: float = 115.0


DEFAULT_CONFIG = AppConfig()
