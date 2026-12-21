"""渲染场景：一组图元 + 实验桌 + 标题。"""

from __future__ import annotations

from dataclasses import dataclass

from optical_lab.rendering.primitives import Primitive
from optical_lab.scene import OpticalTable


@dataclass(frozen=True, slots=True)
class RenderScene:
    """渲染器唯一认识的数据结构，与具体实验无关。"""

    primitives: tuple[Primitive, ...]
    title: str = ""
    table: OpticalTable | None = None

    def points(self) -> tuple[tuple[float, float, float], ...]:
        points: list[tuple[float, float, float]] = []
        for primitive in self.primitives:
            if hasattr(primitive, "start"):
                points.append(primitive.start)
            if hasattr(primitive, "end"):
                points.append(primitive.end)
            if hasattr(primitive, "points"):
                points.extend(primitive.points)
            if hasattr(primitive, "corners"):
                points.extend(primitive.corners)
            if hasattr(primitive, "position"):
                points.append(primitive.position)
            if isinstance(primitive, tuple):  # pragma: no cover - 防御性
                points.extend(primitive)
        return tuple(points)
