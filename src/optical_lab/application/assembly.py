"""器材组合的增删操作（自由组装的业务原语）。

GUI 暂时只用到双缝预设，但“添加/移除器材”属于模型层，先独立出来，
以后组装面板可以直接调用。
"""

from __future__ import annotations

import math
from collections.abc import Mapping

from optical_lab.scene import Device, World


def add_device(
    devices: Mapping[str, Device],
    device: Device,
    world: World,
) -> dict[str, Device]:
    if device.id in devices:
        raise ValueError(f"器材 id 已存在：{device.id}")
    _require_inside(device, world)
    updated = dict(devices)
    updated[device.id] = device
    return updated


def remove_device(
    devices: Mapping[str, Device],
    device_id: str,
) -> dict[str, Device]:
    if device_id not in devices:
        raise KeyError(f"未知器材：{device_id}")
    updated = dict(devices)
    del updated[device_id]
    return updated


def _require_inside(device: Device, world: World) -> None:
    x, _, z = device.pose.position
    if not math.isfinite(x) or not math.isfinite(z):
        raise ValueError("器材位置必须是有限实数")
    max_x = world.table.half_width - 0.5
    max_z = world.table.half_depth - 0.5
    if not -max_x <= x <= max_x or not -max_z <= z <= max_z:
        raise ValueError("器材超出桌面范围")


__all__ = ["add_device", "remove_device"]
