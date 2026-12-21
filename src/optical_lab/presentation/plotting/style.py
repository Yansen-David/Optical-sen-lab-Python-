"""matplotlib 全局样式：中文字体、负号、默认 DPI。

原程序只写了一行 ``plt.rcParams['font.sans-serif'] = ['SimHei']``，
在没装 SimHei 的机器上会静默退化成方块。这里做"按优先级找可用字体"的回退。
"""

from __future__ import annotations

import matplotlib.pyplot as plt
from matplotlib import font_manager

from optical_lab.config import DEFAULT_CONFIG, AppConfig

# 找不到首选字体时，按顺序尝试这些常见中文字体。
_CJK_FALLBACKS: tuple[str, ...] = (
    "Microsoft YaHei",
    "SimHei",
    "SimSun",
    "Noto Sans CJK SC",
    "Source Han Sans SC",
    "DejaVu Sans",
)


def resolve_cjk_font(preferred: str = DEFAULT_CONFIG.font_family) -> str:
    """返回本机真实存在的第一个中文字体名。"""
    available = {font.name for font in font_manager.fontManager.ttflist}
    for candidate in (preferred, *_CJK_FALLBACKS):
        if candidate in available:
            return candidate
    return "DejaVu Sans"


def apply_style(config: AppConfig = DEFAULT_CONFIG) -> None:
    """在每次绘图前调用：中文字体、负号显示、DPI。"""
    plt.rcParams["font.sans-serif"] = [resolve_cjk_font(config.font_family)]
    plt.rcParams["axes.unicode_minus"] = False
    plt.rcParams["figure.dpi"] = config.dpi
    plt.rcParams["savefig.dpi"] = config.dpi
