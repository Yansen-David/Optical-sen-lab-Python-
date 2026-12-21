"""渲染选项（2D/3D、画布、相机）。"""

from __future__ import annotations

from dataclasses import dataclass


@dataclass(frozen=True, slots=True)
class RenderOptions:
    mode: str = "3d"
    figure_size: tuple[float, float] = (8.0, 6.0)
    dpi: int = 100
    show: bool = True
    camera_elev: float = 26.0
    camera_azim: float = 115.0
    camera_zoom: float = 1.18
    title_size: float = 12.5

    def __post_init__(self) -> None:
        if self.mode not in {"2d", "3d"}:
            raise ValueError(f"渲染模式只能是 '2d' 或 '3d'，收到 {self.mode!r}")
        if self.dpi <= 0:
            raise ValueError("dpi 必须大于 0")
        if self.figure_size[0] <= 0 or self.figure_size[1] <= 0:
            raise ValueError("画布尺寸必须大于 0")
        if self.camera_zoom <= 0:
            raise ValueError("相机 zoom 必须大于 0")
