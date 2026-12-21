"""世界 / 实验桌契约。"""

from __future__ import annotations

import pytest

from optical_lab.scene import DEFAULT_WORLD, OpticalTable, World


def test_default_world_has_table_and_beam_height() -> None:
    table = DEFAULT_WORLD.table
    assert table.width > 0
    assert table.depth > 0
    assert table.beam_height > table.thickness
    assert table.surface_y == 0.0
    assert table.half_width == pytest.approx(table.width / 2)
    assert table.half_depth == pytest.approx(table.depth / 2)


def test_world_is_a_table_container() -> None:
    table = OpticalTable(width=10.0, depth=8.0, beam_height=5.0)
    world = World(table=table)
    assert world.table is table


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("width", 0.0),
        ("depth", -1.0),
        ("beam_height", 0.0),
        ("grid", 0.0),
        ("thickness", -0.1),
    ],
)
def test_table_rejects_non_positive_values(field: str, value: float) -> None:
    with pytest.raises(ValueError):
        OpticalTable(**{field: value})


def test_beam_height_must_clear_table_thickness() -> None:
    with pytest.raises(ValueError):
        OpticalTable(beam_height=0.2, thickness=0.5)
