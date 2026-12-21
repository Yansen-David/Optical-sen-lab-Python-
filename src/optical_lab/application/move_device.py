"""移动器材的唯一用例。

UI（拖动/数字输入）只能构造 ``MoveDevice``，不能直接改 Pose。
这样位置校验、边界和状态更新都在一个地方。
"""

from __future__ import annotations

import math
from collections.abc import Mapping
from dataclasses import dataclass

from optical_lab.scene import Device, Pose, World


@dataclass(frozen=True, slots=True)
class MoveDevice:
    device_id: str
    x: float
    z: float
    yaw_deg: float | None = None


def move_device(
    devices: Mapping[str, Device],
    command: MoveDevice,
    world: World,
) -> dict[str, Device]:
    """返回移动后的新器材表；不修改输入。"""
    if command.device_id not in devices:
        raise KeyError(f"未知器材：{command.device_id}")

    x = float(command.x)
    z = float(command.z)
    if not math.isfinite(x) or not math.isfinite(z):
        raise ValueError("器材位置必须是有限实数")

    margin = 0.5
    max_x = world.table.half_width - margin
    max_z = world.table.half_depth - margin
    if not -max_x <= x <= max_x:
        raise ValueError(f"x 超出桌面范围：[-{max_x:g}, {max_x:g}]")
    if not -max_z <= z <= max_z:
        raise ValueError(f"z 超出桌面范围：[-{max_z:g}, {max_z:g}]")

    device = devices[command.device_id]
    pose = Pose((x, device.pose.position[1], z), device.pose.yaw_deg)
    if command.yaw_deg is not None:
        pose = pose.turned(command.yaw_deg)

    updated = dict(devices)
    updated[command.device_id] = device.with_pose(pose)
    return updated


__all__ = ["MoveDevice", "move_device"]
