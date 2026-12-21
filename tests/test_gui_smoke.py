"""桌面界面的冒烟测试：没有图形环境时自动跳过。"""

from __future__ import annotations

import numpy as np
import pytest

tk = pytest.importorskip("tkinter")

from optical_lab.presentation.gui.double_slit_app import DoubleSlitApp  # noqa: E402
from optical_lab.presentation.gui.fringe_analysis_app import FringeAnalysisApp  # noqa: E402
from optical_lab.presentation.gui.lab_app import LabApp  # noqa: E402
from optical_lab.presentation.gui.reflection_app import ReflectionApp  # noqa: E402


@pytest.fixture(scope="module")
def root():
    try:
        window = tk.Tk()
    except tk.TclError:
        pytest.skip("当前环境没有图形显示")
    window.withdraw()
    try:
        yield window
    finally:
        window.destroy()


def test_app_renders_initial_3d_scene(root) -> None:
    app = ReflectionApp(root)
    root.update_idletasks()

    assert app.is_3d.get()
    assert app.current_scene is not None
    assert app.current_scene.result.reflected_deg == pytest.approx(45.0)
    assert len(app.current_scene.incident_ray.start) == 3
    assert app.meas_reflected.get() == "45.0°"


def test_set_angle_updates_scene(root) -> None:
    app = ReflectionApp(root)
    app.set_angle(60.0)

    assert app.current_scene.result.reflected_deg == pytest.approx(60.0)
    assert app.angle_text.get() == "60.0°"


def test_set_angle_is_clamped(root) -> None:
    app = ReflectionApp(root)
    app.set_angle(120.0)

    assert app.current_scene.result.reflected_deg == pytest.approx(89.0)


def test_azimuth_rotates_light_out_of_plane(root) -> None:
    app = ReflectionApp(root)
    app.set_azimuth(90.0)

    assert app.current_scene.result.setup.azimuth_deg == pytest.approx(90.0)
    assert abs(app.current_scene.result.incident_direction[2]) > 0.5


def test_switch_between_3d_and_2d(root) -> None:
    app = ReflectionApp(root)

    app.set_mode(False)
    assert len(app.current_scene.incident_ray.start) == 2

    app.set_mode(True)
    assert len(app.current_scene.incident_ray.start) == 3


def test_double_slit_gui_renders_and_moves_device(root) -> None:
    app = DoubleSlitApp(root)
    root.update_idletasks()

    assert app.pattern.intensity.shape == (101, 401)
    assert app.rig.source.pose.position[0] == pytest.approx(-4.0)

    assert app._apply_move("source", -4.5, 0.0)
    assert app.rig.source.pose.position[0] == pytest.approx(-4.5)
    assert app.pattern.intensity.shape == (101, 401)

    app.mode.set(1)
    app._on_mode_change()
    root.update_idletasks()
    assert app.ax.name == "3d"


def test_double_slit_gui_numeric_and_preset(root) -> None:
    app = DoubleSlitApp(root)
    x_var, _z_var = app.pos_vars["source"]
    x_var.set("-4.5")
    app._commit_position("source")
    assert app.rig.source.pose.position[0] == pytest.approx(-4.5)

    app.preset_title.set("近距双缝")
    app._load_preset()
    assert app.rig.screen.pose.position[0] == pytest.approx(3.0)
    assert app.measure_l.get() == "0.75 m"


def test_double_slit_gui_drag_moves_source(root) -> None:
    from types import SimpleNamespace

    app = DoubleSlitApp(root)
    source = app.rig.source.pose.position
    px, py = app.ax.transData.transform((source[0], source[1]))
    app._on_press(SimpleNamespace(button=1, x=px, y=py))
    assert app._drag_id == "source"

    app._on_motion(SimpleNamespace(xdata=-5.0))
    app._on_release(None)
    assert app.rig.source.pose.position[0] == pytest.approx(-5.0)
    assert app._drag_id is None


def test_lab_app_switches_experiments(root) -> None:
    app = LabApp(root)
    root.update_idletasks()

    assert app.active_key == "reflection"
    app._show("double-slit")
    assert app.active_key == "double-slit"
    assert app.active.pattern.intensity.shape == (101, 401)

    app._show("reflection")
    assert app.active_key == "reflection"

    app._show("fringe-analysis")
    assert app.active_key == "fringe-analysis"
    assert app.active.gray is None


def test_lab_app_menu_drawer_switches_experiment(root) -> None:
    app = LabApp(root)
    root.update_idletasks()

    # 点「菜单」图标 → 菜单抽屉弹出；选「双缝干涉」后抽屉收回。
    app.shell.toggle_menu()
    assert app.shell.menu_drawer.open
    app._select("double-slit")
    assert app.active_key == "double-slit"
    assert not app.shell.menu_drawer.open


def test_lab_app_data_drawer_toggles(root) -> None:
    app = LabApp(root)
    root.update_idletasks()

    app.shell.toggle_data()
    assert app.shell.data_drawer.open
    # 再点同一图标自动收回。
    app.shell.toggle_data()
    assert not app.shell.data_drawer.open
    # 数据抽屉打开时点菜单图标：数据收回、菜单弹出，两个抽屉不并存。
    app.shell.toggle_data()
    app.shell.toggle_menu()
    assert app.shell.menu_drawer.open
    assert not app.shell.data_drawer.open


def test_lab_app_data_drawer_follows_active_experiment(root) -> None:
    app = LabApp(root)
    root.update_idletasks()

    app._show("double-slit")
    # 数据抽屉里只留当前实验的参数面板（抽屉收起在屏外，
    # 用几何管理器状态判断，而不是 winfo_ismapped）。
    for key, experiment in app._apps.items():
        managed = experiment.control_frame.winfo_manager() == "pack"
        assert managed == (key == "double-slit")


def test_fringe_analysis_gui_smoke(root) -> None:
    app = FringeAnalysisApp(root)
    root.update_idletasks()

    assert app.gray is None
    assert app.result_line.get() == "尚未分析"


def test_fringe_analysis_analyzes_synthetic(root, monkeypatch) -> None:
    from optical_lab.presentation.gui import fringe_analysis_app as fa_mod

    monkeypatch.setattr(fa_mod, "find_checkpoint", lambda: None)  # 不依赖本机模型
    app = FringeAnalysisApp(root)
    x = np.arange(512)
    profile = 0.5 + 0.5 * np.cos(2 * np.pi * x / 40.0)
    app.gray = np.repeat(profile[None, :], 60, axis=0)

    app._analyze()

    assert app.result is not None
    assert app.result.valid
    assert app.result.spacing_px == pytest.approx(40.0, rel=0.2)


def test_fringe_analysis_rejects_nonperiodic(root, monkeypatch) -> None:
    from optical_lab.presentation.gui import fringe_analysis_app as fa_mod

    monkeypatch.setattr(fa_mod, "find_checkpoint", lambda: None)
    app = FringeAnalysisApp(root)
    x = np.arange(512)
    bump = np.exp(-((x - 256.0) ** 2) / (2 * 12.0**2))
    app.gray = np.repeat(bump[None, :], 60, axis=0)

    app._analyze()

    assert app.result is not None
    assert not app.result.valid
    assert app.result.method == "none"
    assert "未检出条纹" in app.result_line.get()
