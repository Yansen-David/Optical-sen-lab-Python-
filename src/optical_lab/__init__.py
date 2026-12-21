"""Optical Lab —— 光学实验教学工具。

分层结构（依赖只能自上而下）：

    domain        纯物理 / 数学 / 数据模型，不依赖 matplotlib
    application   用例编排（采集 → 计算 → 渲染）与实验注册表
    presentation  终端交互与 matplotlib 绘图

详细说明见 docs/01-业务逻辑划分.md。
"""

from __future__ import annotations

from optical_lab.config import DEFAULT_CONFIG, AppConfig

__version__ = "0.1.0"

__all__ = ["DEFAULT_CONFIG", "AppConfig", "__version__"]
