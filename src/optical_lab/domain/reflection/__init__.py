"""反射领域包：物理规则 + 数据模型。

其他层（application / presentation / tests）只从本包导入，不直接
``import optical_lab.domain.reflection.physics``。这样以后在包内拆文件、
换实现，都不会波及调用方。
"""

from optical_lab.domain.reflection.models import (
    Point,
    Point3D,
    ReflectionResult,
    ReflectionResult3D,
    ReflectionScene,
    ReflectionScene3D,
    ReflectionSetup,
    Segment,
    Segment3D,
)
from optical_lab.domain.reflection.physics import (
    incident_direction,
    incident_direction_3d,
    reflect_angle,
    reflected_direction,
    reflected_direction_3d,
    simulate_reflection,
    simulate_reflection_3d,
)

__all__ = [
    "Point",
    "Point3D",
    "ReflectionResult",
    "ReflectionResult3D",
    "ReflectionScene",
    "ReflectionScene3D",
    "ReflectionSetup",
    "Segment",
    "Segment3D",
    "incident_direction",
    "incident_direction_3d",
    "reflect_angle",
    "reflected_direction",
    "reflected_direction_3d",
    "simulate_reflection",
    "simulate_reflection_3d",
]
