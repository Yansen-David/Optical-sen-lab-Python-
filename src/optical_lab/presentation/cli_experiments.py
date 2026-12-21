"""命令行实验适配器：终端问答 + 用例编排。

这些函数属于表现层（CLI adapter），不是 application。
application 只提供无 I/O 的引擎与注册表。
"""

from __future__ import annotations

from optical_lab.application import reflection_engine
from optical_lab.application.double_slit_rig import default_double_slit_rig
from optical_lab.application.registry import Experiment, register
from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.presentation import console, plotting
from optical_lab.scene import DEFAULT_WORLD


def run_reflection(config: AppConfig = DEFAULT_CONFIG) -> None:
    """跑一次反射定律实验（2D 终端路径）。"""
    incident_deg = console.ask_incident_angle()
    scene = reflection_engine.compute_reflection(incident_deg, config)
    console.show_reflection_record(scene.result)
    plotting.apply_style(config)
    plotting.plot_reflection(scene, config)


def run_double_slit(config: AppConfig = DEFAULT_CONFIG) -> None:
    """跑一次双缝干涉实验（终端路径，使用可移动装置）。"""
    setup = console.ask_double_slit_setup(config)
    world = DEFAULT_WORLD
    screen_x = setup.screen_distance_m / world.meters_per_unit
    rig = default_double_slit_rig(
        world,
        wavelength_nm=setup.wavelength.meters * 1e9,
        slit_spacing_mm=setup.slit_spacing.meters * 1e3,
        source_x=-screen_x,
        screen_x=screen_x,
        screen_width_m=setup.screen_end_m - setup.screen_start_m,
        screen_height_m=0.01,
    )
    pattern = rig.pattern(world)
    plotting.apply_style(config)
    plotting.plot_double_slit(pattern, config, rig=rig)


def run_fringe_analysis(config: AppConfig = DEFAULT_CONFIG) -> None:
    """条纹图像分析需要图形界面；终端只给出入口指引。"""
    print("条纹图像分析需要图形界面，请用：")
    print("  python -m optical_lab --gui fringe-analysis")


register(
    Experiment(
        key="fringe-analysis",
        title="条纹分析",
        summary="打开条纹照片，用 CNN / 自相关基线自动测量条纹间距（需图形界面）",
        run=run_fringe_analysis,
    )
)

register(
    Experiment(
        key="double-slit",
        title="双缝干涉",
        summary="输入波长 / 缝距 / 屏距，绘制光路与光屏条纹",
        run=run_double_slit,
    )
)

register(
    Experiment(
        key="reflection",
        title="反射定律",
        summary="输入入射角，绘制法线、入射光线与反射光线",
        run=run_reflection,
    )
)

__all__ = ["run_double_slit", "run_fringe_analysis", "run_reflection"]
