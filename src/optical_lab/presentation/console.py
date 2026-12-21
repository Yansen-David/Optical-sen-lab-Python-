"""终端交互：提问、容错、单位菜单、结果回显。

所有 ``input()`` / ``print()`` 都集中在这里，业务代码不直接和键盘/终端打交道。
"""

from __future__ import annotations

from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.domain.models import DoubleSlitSetup, Length
from optical_lab.domain.reflection import ReflectionResult
from optical_lab.domain.units import DEFAULT_UNIT, SELECTABLE_UNITS


def ask_float(prompt: str, *, default: float | None = None) -> float:
    """读取一个实数；输入非法时原地重问。

    Args:
        prompt: 提示语（调用方负责说明单位）。
        default: 回车时采用的默认值；为 None 时不允许空输入。
    """
    while True:
        raw = input(prompt).strip()
        if raw == "" and default is not None:
            return float(default)
        try:
            return float(raw)
        except ValueError:
            print("  ❌ 请输入纯数字，例如 1.5 或 532。")


def ask_positive_float(prompt: str, *, default: float | None = None) -> float:
    """读取一个必须大于 0 的实数。"""
    while True:
        value = ask_float(prompt, default=default)
        if value > 0:
            return value
        print("  ❌ 该数值必须大于 0。")


def ask_length(param_name: str, config: AppConfig = DEFAULT_CONFIG) -> Length:
    """先选单位，再输入数值，返回带单位的 ``Length``。

    菜单顺序与原程序一致（mm / μm / nm / pm），回车默认 nm。
    """
    print(f"\n请为【{param_name}】选择单位：")
    default_index = SELECTABLE_UNITS.index(DEFAULT_UNIT) + 1
    for index, unit in enumerate(SELECTABLE_UNITS, start=1):
        suffix = "（默认）" if index == default_index else ""
        print(f"  {index}. {unit.label}{suffix}")

    while True:
        raw = input(
            f"请输入选项编号 (1-{len(SELECTABLE_UNITS)}，回车默认 {DEFAULT_UNIT.label}): "
        ).strip()
        if raw == "":
            unit = DEFAULT_UNIT
            break
        if raw.isdigit() and 1 <= int(raw) <= len(SELECTABLE_UNITS):
            unit = SELECTABLE_UNITS[int(raw) - 1]
            break
        print(f"  ❌ 只能输入 1-{len(SELECTABLE_UNITS)}。")

    value = ask_positive_float(f"请输入【{param_name}】的数值: ")
    return Length(value, unit)


def ask_screen_range(config: AppConfig = DEFAULT_CONFIG) -> tuple[float, float]:
    """读取屏幕起止位置（输入单位 mm），返回米。"""
    print("--- 屏幕范围设置（单位 mm）---")
    start_mm = ask_float(
        f"屏幕起始位置 (mm, 默认 {config.screen_start_mm:g}): ",
        default=config.screen_start_mm,
    )
    while True:
        end_mm = ask_float(
            f"屏幕终止位置 (mm, 默认 {config.screen_end_mm:g}): ",
            default=config.screen_end_mm,
        )
        if end_mm > start_mm:
            return start_mm * 1e-3, end_mm * 1e-3
        print("  ❌ 屏幕终止位置必须大于起始位置。")


def ask_double_slit_setup(config: AppConfig = DEFAULT_CONFIG) -> DoubleSlitSetup:
    """完整的双缝参数采集流程。"""
    print("================ 双缝干涉仿真 ================")
    screen_start_m, screen_end_m = ask_screen_range(config)
    wavelength = ask_length("光波波长", config)
    slit_spacing = ask_length("双缝间距", config)
    screen_distance = ask_positive_float(
        f"\n光屏到双缝的距离 (m, 默认 {config.screen_distance_m:g}): ",
        default=config.screen_distance_m,
    )
    return DoubleSlitSetup(
        wavelength=wavelength,
        slit_spacing=slit_spacing,
        screen_distance_m=screen_distance,
        screen_start_m=screen_start_m,
        screen_end_m=screen_end_m,
        samples=config.samples,
    )


def ask_incident_angle() -> float:
    """读取入射角，并做 0 ≤ θ < 90 的物理防呆。"""
    print("================ 反射定律实验 ================")
    while True:
        value = ask_float("请输入入射角 (0 ≤ θ < 90，例如 45): ")
        if 0 <= value < 90:
            return value
        print("  ❌ 物理约束：入射角必须在 [0, 90) 度之间。")


def show_reflection_record(result: ReflectionResult) -> None:
    """把反射实验的计算结果以文字形式回显（原程序的 record 字典）。"""
    print("\n--- 实验记录 ---")
    print(f"入射角（角度制）: {result.setup.incident_deg:.3f}°")
    print(f"入射角（弧度制）: {result.incident_rad:.6f} rad")
    print(f"反射角（角度制）: {result.reflected_deg:.3f}°")
    print(
        f"入射方向向量   : ({result.incident_direction[0]:.4f}, {result.incident_direction[1]:.4f})"
    )
    print(
        "反射方向向量   : "
        f"({result.reflected_direction[0]:.4f}, {result.reflected_direction[1]:.4f})"
    )
