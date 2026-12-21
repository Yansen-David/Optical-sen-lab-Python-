"""单位换算是纯函数，最适合作为"第一个可跑通的测试"。"""

from __future__ import annotations

import pytest

from optical_lab.domain.units import DEFAULT_UNIT, SELECTABLE_UNITS, LengthUnit


@pytest.mark.parametrize(
    ("unit", "factor"),
    [
        (LengthUnit.METER, 1.0),
        (LengthUnit.MILLIMETER, 1e-3),
        (LengthUnit.MICROMETER, 1e-6),
        (LengthUnit.NANOMETER, 1e-9),
        (LengthUnit.PICOMETER, 1e-12),
    ],
)
def test_to_meters(unit: LengthUnit, factor: float) -> None:
    assert unit.to_meters(500.0) == pytest.approx(500.0 * factor)


def test_nanometer_example() -> None:
    # 532 nm 绿光 = 5.32e-7 m
    assert LengthUnit.NANOMETER.to_meters(532.0) == pytest.approx(5.32e-7)


def test_labels_are_unique() -> None:
    labels = [unit.label for unit in LengthUnit]
    assert len(labels) == len(set(labels))


def test_from_label_round_trip() -> None:
    for unit in LengthUnit:
        assert LengthUnit.from_label(unit.label) is unit


def test_from_label_unknown_raises() -> None:
    with pytest.raises(KeyError):
        LengthUnit.from_label("cm")


def test_menu_defaults() -> None:
    assert len(SELECTABLE_UNITS) == 4
    assert DEFAULT_UNIT is LengthUnit.NANOMETER
    assert DEFAULT_UNIT in SELECTABLE_UNITS
