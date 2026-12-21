"""预设与器材增删。"""

from __future__ import annotations

import pytest

from optical_lab.application.assembly import add_device, remove_device
from optical_lab.application.double_slit_rig import default_double_slit_rig
from optical_lab.application.presets import get_double_slit_preset, preset_by_title
from optical_lab.scene import DEFAULT_WORLD, Device, DeviceKind, DeviceSpec, Pose


def test_presets_build_expected_rigs() -> None:
    standard = get_double_slit_preset("standard").build(DEFAULT_WORLD)
    close = get_double_slit_preset("close").build(DEFAULT_WORLD)
    red = get_double_slit_preset("red").build(DEFAULT_WORLD)

    assert standard.screen.pose.position[0] == pytest.approx(4.0)
    assert close.screen.pose.position[0] == pytest.approx(3.0)
    assert red.wavelength_m == pytest.approx(650e-9)
    assert preset_by_title("近距双缝").key == "close"


def test_unknown_preset_is_rejected() -> None:
    with pytest.raises(KeyError):
        get_double_slit_preset("nope")
    with pytest.raises(KeyError):
        preset_by_title("不存在")


def test_add_and_remove_device() -> None:
    rig = default_double_slit_rig(DEFAULT_WORLD)
    extra = Device(
        "extra-screen",
        DeviceKind.SCREEN,
        Pose((2.0, DEFAULT_WORLD.table.beam_height, 2.0)),
        DeviceSpec(DeviceKind.SCREEN, label="备用光屏"),
    )
    devices = add_device(rig.devices, extra, DEFAULT_WORLD)
    assert "extra-screen" in devices

    devices = remove_device(devices, "extra-screen")
    assert "extra-screen" not in devices


def test_duplicate_or_unknown_device_is_rejected() -> None:
    rig = default_double_slit_rig(DEFAULT_WORLD)
    extra = Device(
        "extra",
        DeviceKind.SCREEN,
        Pose((2.0, DEFAULT_WORLD.table.beam_height, 2.0)),
        DeviceSpec(DeviceKind.SCREEN),
    )
    devices = add_device(rig.devices, extra, DEFAULT_WORLD)
    with pytest.raises(ValueError):
        add_device(devices, extra, DEFAULT_WORLD)
    with pytest.raises(KeyError):
        remove_device(devices, "missing")
