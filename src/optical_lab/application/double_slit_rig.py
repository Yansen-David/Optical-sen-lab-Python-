"""双缝装置：三个器材位姿 → 物理几何 → 光屏纹理。

这是“装置层”和“物理层”之间的适配器，不 import matplotlib。
"""

from __future__ import annotations

import math
from dataclasses import dataclass, replace

from optical_lab.domain.interference import (
    DoubleSlitGeometry,
    DoubleSlitPattern,
    simulate_pattern,
)
from optical_lab.scene import Device, DeviceKind, DeviceSpec, Pose, World

DEFAULT_WAVELENGTH_NM = 532.0
DEFAULT_SLIT_SPACING_MM = 0.5


@dataclass(frozen=True, slots=True)
class DoubleSlitRig:
    source: Device
    slit_plate: Device
    screen: Device
    wavelength_m: float = DEFAULT_WAVELENGTH_NM * 1e-9
    samples_u: int = 401
    samples_v: int = 101

    def __post_init__(self) -> None:
        if self.source.kind is not DeviceKind.LASER:
            raise ValueError("双缝光源必须是 LASER")
        if self.slit_plate.kind is not DeviceKind.DOUBLE_SLIT:
            raise ValueError("双缝板必须是 DOUBLE_SLIT")
        if self.screen.kind is not DeviceKind.SCREEN:
            raise ValueError("接收器必须是 SCREEN")
        if not math.isfinite(self.wavelength_m) or self.wavelength_m <= 0:
            raise ValueError("波长必须是大于 0 的有限数")
        if self.samples_u < 2 or self.samples_v < 2:
            raise ValueError("光屏采样点数至少为 2")

    @property
    def devices(self) -> dict[str, Device]:
        return {
            self.source.id: self.source,
            self.slit_plate.id: self.slit_plate,
            self.screen.id: self.screen,
        }

    def geometry(self, world: World) -> DoubleSlitGeometry:
        scale = world.meters_per_unit
        source = _scaled(self.source.pose.position, scale)
        plate = _scaled(self.slit_plate.pose.position, scale)
        screen_center = _scaled(self.screen.pose.position, scale)

        axis = self.slit_plate.pose.axis()
        half = self.slit_plate.spec.slit_spacing_m / 2.0
        slit_a = (
            plate[0] - axis[0] * half,
            plate[1] - axis[1] * half,
            plate[2] - axis[2] * half,
        )
        slit_b = (
            plate[0] + axis[0] * half,
            plate[1] + axis[1] * half,
            plate[2] + axis[2] * half,
        )

        screen_axis = self.screen.pose.axis()
        return DoubleSlitGeometry(
            wavelength_m=self.wavelength_m,
            source=source,
            slit_a=slit_a,
            slit_b=slit_b,
            screen_center=screen_center,
            screen_u=screen_axis,
            screen_v=(0.0, 1.0, 0.0),
            screen_width_m=self.screen.spec.screen_width_m,
            screen_height_m=self.screen.spec.screen_height_m,
            samples_u=self.samples_u,
            samples_v=self.samples_v,
        )

    def pattern(self, world: World) -> DoubleSlitPattern:
        return simulate_pattern(self.geometry(world))

    def with_wavelength(self, wavelength_nm: float) -> DoubleSlitRig:
        return replace(self, wavelength_m=float(wavelength_nm) * 1e-9)

    def with_slit_spacing(self, slit_spacing_mm: float) -> DoubleSlitRig:
        spec = replace(self.slit_plate.spec, slit_spacing_m=float(slit_spacing_mm) * 1e-3)
        return replace(self, slit_plate=replace(self.slit_plate, spec=spec))

    def with_devices(self, devices: dict[str, Device]) -> DoubleSlitRig:
        return replace(
            self,
            source=devices[self.source.id],
            slit_plate=devices[self.slit_plate.id],
            screen=devices[self.screen.id],
        )


def default_double_slit_rig(
    world: World,
    *,
    wavelength_nm: float = DEFAULT_WAVELENGTH_NM,
    slit_spacing_mm: float = DEFAULT_SLIT_SPACING_MM,
    source_x: float = -4.0,
    screen_x: float = 4.0,
    screen_width_m: float = 0.02,
    screen_height_m: float = 0.01,
) -> DoubleSlitRig:
    height = world.table.beam_height
    return DoubleSlitRig(
        source=Device(
            "source",
            DeviceKind.LASER,
            Pose((source_x, height, 0.0)),
            DeviceSpec(DeviceKind.LASER, width=0.4, height=0.4, label="激光"),
        ),
        slit_plate=Device(
            "slits",
            DeviceKind.DOUBLE_SLIT,
            Pose((0.0, height, 0.0)),
            DeviceSpec(
                DeviceKind.DOUBLE_SLIT,
                width=3.0,
                height=2.8,
                slit_spacing_m=slit_spacing_mm * 1e-3,
                label="双缝板",
            ),
        ),
        screen=Device(
            "screen",
            DeviceKind.SCREEN,
            Pose((screen_x, height, 0.0)),
            DeviceSpec(
                DeviceKind.SCREEN,
                width=3.0,
                height=2.4,
                screen_width_m=screen_width_m,
                screen_height_m=screen_height_m,
                label="光屏",
            ),
        ),
        wavelength_m=wavelength_nm * 1e-9,
    )


def _scaled(point: tuple[float, float, float], scale: float) -> tuple[float, float, float]:
    return (point[0] * scale, point[1] * scale, point[2] * scale)


__all__ = [
    "DEFAULT_SLIT_SPACING_MM",
    "DEFAULT_WAVELENGTH_NM",
    "DoubleSlitRig",
    "default_double_slit_rig",
]
