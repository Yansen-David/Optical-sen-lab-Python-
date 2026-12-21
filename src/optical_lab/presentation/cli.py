"""命令行入口：菜单 / ``--list`` / ``--gui`` / 直接指定实验。

命令行适配器属于表现层；application 只保留引擎和注册表。
"""

from __future__ import annotations

import argparse
import sys
from collections.abc import Sequence
from dataclasses import replace
from pathlib import Path

# 导入实验模块 = 把实验注册进 registry（副作用导入，不能删）。
from optical_lab.application.registry import all_experiments, get
from optical_lab.config import DEFAULT_CONFIG, AppConfig
from optical_lab.presentation import cli_experiments as _experiments  # noqa: F401

_EXIT_OK = 0
_EXIT_ERROR = 1


def build_parser() -> argparse.ArgumentParser:
    """构造命令行参数解析器。"""
    parser = argparse.ArgumentParser(
        prog="optical-lab",
        description="光学实验教学工具（双缝干涉 / 反射定律）",
    )
    parser.add_argument(
        "experiment",
        nargs="?",
        choices=[experiment.key for experiment in all_experiments()],
        help="直接运行指定实验；省略则进入交互菜单",
    )
    view_group = parser.add_mutually_exclusive_group()
    view_group.add_argument("--list", action="store_true", help="列出全部实验后退出")
    view_group.add_argument(
        "--gui",
        action="store_true",
        help="启动图形界面（默认反射；可加 double-slit / fringe-analysis）",
    )
    parser.add_argument(
        "--save-dir",
        type=Path,
        default=None,
        metavar="DIR",
        help="图片输出目录（默认 output/）",
    )
    parser.add_argument(
        "--traceback",
        action="store_true",
        help="出错时打印完整堆栈（调试用）",
    )
    return parser


def main(argv: Sequence[str] | None = None) -> int:
    """程序主入口；返回进程退出码。"""
    args = build_parser().parse_args(argv)
    config = (
        DEFAULT_CONFIG
        if args.save_dir is None
        else replace(DEFAULT_CONFIG, output_dir=args.save_dir)
    )

    try:
        if args.gui:
            return _run_gui(config, args.experiment)
        if args.list:
            _print_experiments()
            return _EXIT_OK
        if args.experiment is not None:
            return _run(args.experiment, config, show_traceback=args.traceback)
        return _interactive(config, show_traceback=args.traceback)
    except (KeyboardInterrupt, EOFError):
        print("\n已退出。")
        return _EXIT_ERROR


def _print_experiments() -> None:
    print("可用实验：")
    for experiment in all_experiments():
        print(f"  {experiment.key:<12} {experiment.title} —— {experiment.summary}")


def _run_gui(config: AppConfig, experiment_key: str | None) -> int:
    """启动统一实验台；没装 tkinter 或没有显示环境时正常报错。"""
    try:
        from optical_lab.presentation.gui import run_lab_app
    except Exception as exc:  # noqa: BLE001 - 导入失败的原因可能很多
        print(f"❌ 图形界面不可用：{exc}")
        return _EXIT_ERROR

    try:
        run_lab_app(config, initial_key=experiment_key or "reflection")
    except Exception as exc:  # noqa: BLE001 - 没有显示环境等
        print(f"❌ 无法启动图形界面：{exc}")
        return _EXIT_ERROR
    return _EXIT_OK


def _interactive(config: AppConfig, *, show_traceback: bool) -> int:
    experiments = all_experiments()
    print("================ 光学实验室 ================")
    while True:
        print("\n请选择实验：")
        for index, experiment in enumerate(experiments, start=1):
            print(f"  {index}. {experiment.title} —— {experiment.summary}")
        print("  0. 退出")
        raw = input("编号: ").strip()

        if raw in {"0", "q", "Q"}:
            print("再见。")
            return _EXIT_OK
        if raw.isdigit() and 1 <= int(raw) <= len(experiments):
            _run(experiments[int(raw) - 1].key, config, show_traceback=show_traceback)
        else:
            print("无效编号，请重新输入。")


def _run(key: str, config: AppConfig, *, show_traceback: bool) -> int:
    """运行一个实验，并把不同异常翻译成不同的用户提示。"""
    try:
        experiment = get(key)
        experiment.run(config)
        return _EXIT_OK
    except NotImplementedError as exc:
        if show_traceback:
            raise
        print(f"\n🚧 该功能尚未实现：{exc}")
        print("   请按 docs/01-业务逻辑划分.md 第 6 节的“待实现清单”补全对应模块。")
        return _EXIT_ERROR
    except (ValueError, TypeError) as exc:
        if show_traceback:
            raise
        print(f"\n❌ 参数错误：{exc}")
        return _EXIT_ERROR
    except Exception as exc:  # noqa: BLE001 - 最外层兜底，避免程序闪退
        if show_traceback:
            raise
        print(f"\n❌ 未预期的错误：{type(exc).__name__}: {exc}")
        print("   调试建议：加 --traceback 重新运行，或在 VS Code 中按 F5 断点调试。")
        return _EXIT_ERROR


if __name__ == "__main__":  # pragma: no cover - 便于直接 python cli.py
    sys.exit(main())
