"""图形界面子包：统一实验台 / 反射 / 双缝。"""

from optical_lab.presentation.gui.double_slit_app import (
    DoubleSlitApp,
    run_double_slit_app,
)
from optical_lab.presentation.gui.lab_app import LabApp, run_lab_app
from optical_lab.presentation.gui.reflection_app import (
    ReflectionApp,
    run_reflection_app,
)

__all__ = [
    "DoubleSlitApp",
    "LabApp",
    "ReflectionApp",
    "run_double_slit_app",
    "run_lab_app",
    "run_reflection_app",
]
