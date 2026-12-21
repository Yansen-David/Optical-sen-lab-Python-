"""实验注册表：新增实验只要 ``register``，菜单和命令行会自动出现。"""

from __future__ import annotations

from collections.abc import Callable
from dataclasses import dataclass

from optical_lab.config import AppConfig


@dataclass(frozen=True, slots=True)
class Experiment:
    """一个可被菜单/命令行调用的实验。"""

    key: str
    """命令行的键，例如 ``double-slit``。"""
    title: str
    """菜单里显示的中文标题。"""
    summary: str
    """一句话说明。"""
    run: Callable[[AppConfig], None]
    """用例函数：接收配置，自己负责采集、计算、绘图。"""


_REGISTRY: dict[str, Experiment] = {}


def register(experiment: Experiment) -> Experiment:
    """注册一个实验；``key`` 重复时直接报错，避免菜单出现两个同名项。"""
    if experiment.key in _REGISTRY:
        raise ValueError(f"实验 key 重复：{experiment.key!r}")
    _REGISTRY[experiment.key] = experiment
    return experiment


def get(key: str) -> Experiment:
    """按 key 取实验；找不到时给出可用列表。"""
    try:
        return _REGISTRY[key]
    except KeyError:
        available = "、".join(sorted(_REGISTRY)) or "（空）"
        raise KeyError(f"未知实验 {key!r}；可用：{available}") from None


def all_experiments() -> tuple[Experiment, ...]:
    """按注册顺序返回全部实验。"""
    return tuple(_REGISTRY.values())
