"""长度单位与 SI 换算。

单位换算只有一个事实来源（本模块），交互层不再硬编码 1e-3 / 1e-6 / 1e-9 / 1e-12。
"""

from __future__ import annotations

from enum import Enum


class LengthUnit(Enum):
    """长度单位；每个成员的值是 ``(显示符号, 对米的换算因子)``。"""

    METER = ("m", 1.0)
    MILLIMETER = ("mm", 1e-3)
    MICROMETER = ("μm", 1e-6)
    NANOMETER = ("nm", 1e-9)
    PICOMETER = ("pm", 1e-12)

    def __init__(self, label: str, factor: float) -> None:
        self.label = label
        self.factor = factor

    def to_meters(self, value: float) -> float:
        """把以本单位表示的数值换算成米。"""
        return float(value) * self.factor

    @classmethod
    def from_label(cls, label: str) -> LengthUnit:
        """按显示符号查单位（大小写敏感）；找不到时抛 KeyError。"""
        for unit in cls:
            if unit.label == label:
                return unit
        raise KeyError(f"未知长度单位：{label!r}")


# 终端菜单允许选择的单位顺序，以及回车默认值。
# 顺序与原程序一致：mm / μm / nm / pm，默认 nm。
SELECTABLE_UNITS: tuple[LengthUnit, ...] = (
    LengthUnit.MILLIMETER,
    LengthUnit.MICROMETER,
    LengthUnit.NANOMETER,
    LengthUnit.PICOMETER,
)
DEFAULT_UNIT = LengthUnit.NANOMETER
