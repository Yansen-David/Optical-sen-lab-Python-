"""双缝实验预设：把“标准装置”变成可复用的器材组合。"""

from __future__ import annotations

from dataclasses import dataclass

from optical_lab.application.double_slit_rig import DoubleSlitRig, default_double_slit_rig
from optical_lab.scene import World


@dataclass(frozen=True, slots=True)
class DoubleSlitPreset:
    key: str
    title: str
    description: str
    source_x: float
    screen_x: float
    wavelength_nm: float = 532.0
    slit_spacing_mm: float = 0.5

    def build(self, world: World) -> DoubleSlitRig:
        return default_double_slit_rig(
            world,
            wavelength_nm=self.wavelength_nm,
            slit_spacing_mm=self.slit_spacing_mm,
            source_x=self.source_x,
            screen_x=self.screen_x,
        )


DOUBLE_SLIT_PRESETS = {
    "standard": DoubleSlitPreset(
        "standard",
        "标准双缝",
        "L = 1.00 m，d = 0.50 mm，532 nm",
        source_x=-4.0,
        screen_x=4.0,
    ),
    "close": DoubleSlitPreset(
        "close",
        "近距双缝",
        "L = 0.75 m，条纹变宽",
        source_x=-3.0,
        screen_x=3.0,
    ),
    "red": DoubleSlitPreset(
        "red",
        "红光双缝",
        "650 nm，条纹变宽",
        source_x=-4.0,
        screen_x=4.0,
        wavelength_nm=650.0,
    ),
}


def get_double_slit_preset(key: str) -> DoubleSlitPreset:
    try:
        return DOUBLE_SLIT_PRESETS[key]
    except KeyError as exc:
        raise KeyError(f"未知双缝预设：{key}") from exc


def preset_by_title(title: str) -> DoubleSlitPreset:
    for preset in DOUBLE_SLIT_PRESETS.values():
        if preset.title == title:
            return preset
    raise KeyError(f"未知双缝预设：{title}")


__all__ = [
    "DOUBLE_SLIT_PRESETS",
    "DoubleSlitPreset",
    "get_double_slit_preset",
    "preset_by_title",
]
