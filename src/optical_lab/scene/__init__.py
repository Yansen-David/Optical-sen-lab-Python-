"""世界/场景环境：实验桌、光轴基准等。

这一层不依赖 domain / application / presentation，只描述"物理世界长什么样"。
"""

from optical_lab.scene.device import Device, DeviceKind, DeviceSpec
from optical_lab.scene.pose import Pose
from optical_lab.scene.world import DEFAULT_WORLD, OpticalTable, World

__all__ = [
    "DEFAULT_WORLD",
    "Device",
    "DeviceKind",
    "DeviceSpec",
    "OpticalTable",
    "Pose",
    "World",
]
