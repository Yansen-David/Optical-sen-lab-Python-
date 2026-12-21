"""条纹智能分析：一维信号处理、合成数据、传统基线与后续 CNN。

这个包是独立的分析边界：

- 只依赖标准库、numpy 和 ``optical_lab.domain``（合成数据复用物理公式）；
- 不 import matplotlib、tkinter、rendering、application、presentation；
- 不负责画图，也不负责 GUI；画图和交互留给 ``presentation`` / ``tools``。

第 2～4 步（任务契约、合成数据、传统基线）已经完成；第 5 步的 CNN 在
``optical_lab.analysis.cnn`` 里，按需 import（不放进本文件的导出），这样
GUI / 基线 / 检查脚本在没有 PyTorch 时仍然可以正常运行。
"""

from optical_lab.analysis.baseline import (
    METHOD_NAMES,
    MethodReport,
    estimate_spacing,
    evaluate_dataset,
)
from optical_lab.analysis.dataset import (
    LABEL_NAMES,
    SyntheticDataset,
    load_dataset,
    save_dataset,
    split_groups,
)
from optical_lab.analysis.inference import (
    ProfileAnalysis,
    analyze_image,
    analyze_profile,
    find_checkpoint,
    prepare_image_profile,
)
from optical_lab.analysis.signal import SpacingEstimate, find_peaks, median_spacing

__all__ = [
    "LABEL_NAMES",
    "METHOD_NAMES",
    "MethodReport",
    "ProfileAnalysis",
    "SpacingEstimate",
    "SyntheticDataset",
    "analyze_image",
    "analyze_profile",
    "estimate_spacing",
    "evaluate_dataset",
    "find_checkpoint",
    "find_peaks",
    "load_dataset",
    "median_spacing",
    "prepare_image_profile",
    "save_dataset",
    "split_groups",
]
