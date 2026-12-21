"""器材模型：类型、规格与位姿。

器材是“世界里的东西”，不放物理公式。双缝/反射等实验通过 rig 读取器材，
再把它们翻译成各自需要的几何。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from enum import Enum

from optical_lab.scene.pose import Pose


class DeviceKind(str, Enum):
    LASER = "laser"
    DOUBLE_SLIT = "double_slit"
    SINGLE_SLIT = "single_slit"
    SCREEN = "screen"
    MIRROR = "mirror"


@dataclass(frozen=True, slots=True)
class DeviceSpec:
    """器材规格。

    ``width`` / ``height`` 是显示尺寸（场景单位），
    ``slit_spacing_m`` / ``screen_*_m`` 是真实物理尺寸（米）。
    """

    kind: DeviceKind
    width: float = 1.0
    height: float = 1.0
    slit_spacing_m: float = 0.5e-3
    screen_width_m: float = 0.02
    screen_height_m: float = 0.01
    label: str = ""

    def __post_init__(self) -> None:
        for name, value in (
            ("显示宽度", self.width),
            ("显示高度", self.height),
            ("缝间距", self.slit_spacing_m),
            ("光屏宽度", self.screen_width_m),
            ("光屏高度", self.screen_height_m),
        ):
            if not math.isfinite(float(value)) or float(value) <= 0:
                raise ValueError(f"{name}必须是大于 0 的有限数")
        if not self.label:
            object.__setattr__(self, "label", self.kind.value)


@dataclass(frozen=True, slots=True)
class Device:
    id: str
    kind: DeviceKind
    pose: Pose
    spec: DeviceSpec

    def __post_init__(self) -> None:
        if not self.id.strip():
            raise ValueError("器材 id 不能为空")
        if self.spec.kind is not self.kind:
            raise ValueError(f"器材 {self.id} 的 kind 与 spec.kind 不一致")

    def with_pose(self, pose: Pose) -> Device:
        return Device(self.id, self.kind, pose, self.spec)


__all__ = ["Device", "DeviceKind", "DeviceSpec"]
