"""Pose / MoveDevice / DoubleSlitRig 的契约测试。"""

from __future__ import annotations

import pytest

from optical_lab.application.double_slit_rig import default_double_slit_rig
from optical_lab.application.move_device import MoveDevice, move_device
from optical_lab.presentation.plotting.double_slit_view import build_double_slit_scene
from optical_lab.rendering import Marker
from optical_lab.scene import DEFAULT_WORLD, Device, DeviceKind, DeviceSpec, Pose


def test_default_rig_has_one_meter_screen_distance() -> None:
    rig = default_double_slit_rig(DEFAULT_WORLD)
    geometry = rig.geometry(DEFAULT_WORLD)

    assert geometry.screen_center[0] - geometry.slit_a[0] == pytest.approx(1.0)
    assert geometry.slit_spacing_m == pytest.approx(0.5e-3)
    assert rig.pattern(DEFAULT_WORLD).intensity.shape == (101, 401)


def test_move_screen_changes_geometry_and_pattern() -> None:
    rig = default_double_slit_rig(DEFAULT_WORLD)
    before = rig.pattern(DEFAULT_WORLD)

    devices = move_device(
        rig.devices,
        MoveDevice(device_id="screen", x=5.0, z=0.0),
        DEFAULT_WORLD,
    )
    moved = rig.with_devices(devices)
    after = moved.pattern(DEFAULT_WORLD)

    assert moved.screen.pose.position[0] == pytest.approx(5.0)
    assert after.geometry.screen_center[0] > before.geometry.screen_center[0]
    assert not (after.intensity == before.intensity).all()


def test_move_source_changes_view_marker_position() -> None:
    rig = default_double_slit_rig(DEFAULT_WORLD)
    pattern = rig.pattern(DEFAULT_WORLD)
    devices = move_device(
        rig.devices,
        MoveDevice(device_id="source", x=-4.5, z=0.5),
        DEFAULT_WORLD,
    )
    moved = rig.with_devices(devices)
    scene = build_double_slit_scene(moved.pattern(DEFAULT_WORLD), DEFAULT_WORLD, moved)

    source = next(
        primitive
        for primitive in scene.primitives
        if isinstance(primitive, Marker) and primitive.size == 42
    )
    assert source.position == pytest.approx((-4.5, DEFAULT_WORLD.table.beam_height, 0.5))
    assert pattern is not None


def test_move_outside_table_is_rejected() -> None:
    rig = default_double_slit_rig(DEFAULT_WORLD)
    with pytest.raises(ValueError):
        move_device(
            rig.devices,
            MoveDevice(device_id="screen", x=100.0, z=0.0),
            DEFAULT_WORLD,
        )


def test_unknown_device_is_rejected() -> None:
    rig = default_double_slit_rig(DEFAULT_WORLD)
    with pytest.raises(KeyError):
        move_device(
            rig.devices,
            MoveDevice(device_id="nope", x=0.0, z=0.0),
            DEFAULT_WORLD,
        )


def test_pose_normalizes_yaw_and_rejects_bad_position() -> None:
    pose = Pose((1.0, 2.0, 3.0), 370.0)
    assert pose.yaw_deg == pytest.approx(10.0)
    assert pose.axis() == pytest.approx((0.1736481777, 0.0, 0.9848077530), abs=1e-9)

    with pytest.raises(ValueError):
        Pose((1.0, float("nan"), 3.0))


def test_spec_kind_must_match_device_kind() -> None:
    with pytest.raises(ValueError):
        Device(
            "bad",
            DeviceKind.LASER,
            Pose((0.0, 0.0, 0.0)),
            DeviceSpec(DeviceKind.SCREEN),
        )
