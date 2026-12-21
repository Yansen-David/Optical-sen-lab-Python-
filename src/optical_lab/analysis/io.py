"""分析层的数据接入：读取真实扫描 CSV。

不依赖 pandas；只接受“一列位置 + 一列强度”的长表。
"""

from __future__ import annotations

import csv
import math
import os
from dataclasses import dataclass
from pathlib import Path

import numpy as np


@dataclass(frozen=True, slots=True)
class ScanData:
    """一条真实一维扫描。"""

    path: Path
    x: np.ndarray
    y: np.ndarray
    x_unit: str
    y_unit: str

    def __post_init__(self) -> None:
        x = np.asarray(self.x, dtype=float).ravel()
        y = np.asarray(self.y, dtype=float).ravel()
        if x.size != y.size or x.size < 3:
            raise ValueError("扫描数据至少需要 3 个点，且 x/y 长度一致")
        if not np.all(np.isfinite(x)) or not np.all(np.isfinite(y)):
            raise ValueError("扫描数据含非有限值")
        order = np.argsort(x)
        x = x[order]
        y = y[order]
        if np.any(np.diff(x) <= 0):
            raise ValueError("位置列必须严格递增")
        object.__setattr__(self, "x", x)
        object.__setattr__(self, "y", y)

    @property
    def step(self) -> float:
        return float(np.median(np.diff(self.x)))


def default_data_root() -> Path:
    """数据根目录：优先环境变量 ``OPTILAB_DATA``，否则当前用户桌面的 ``OptiLab_Data``。"""
    override = os.environ.get("OPTILAB_DATA", "").strip()
    if override:
        return Path(override).expanduser()
    return Path.home() / "Desktop" / "OptiLab_Data"


def read_scan_csv(
    path: Path | str,
    *,
    x_column: str | None = None,
    y_column: str | None = None,
) -> ScanData:
    """读取真实扫描 CSV，自动识别位置列和强度列。"""
    target = Path(path)
    with target.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{target} 没有表头")
        fields = list(reader.fieldnames)
        x_key = x_column or _find_column(fields, ("micrometer", "position", "位移", "x"))
        y_key = y_column or _find_column(
            fields,
            ("average voltage", "voltage", "intensity", "光强", "counts", "y"),
        )
        if x_key is None or y_key is None:
            raise ValueError(f"{target} 找不到位置/强度列：{fields}")

        xs: list[float] = []
        ys: list[float] = []
        for row in reader:
            try:
                x_value = float(row[x_key])
                y_value = float(row[y_key])
            except (KeyError, TypeError, ValueError):
                continue
            if math.isfinite(x_value) and math.isfinite(y_value):
                xs.append(x_value)
                ys.append(y_value)

    if len(xs) < 3:
        raise ValueError(f"{target} 有效数据点太少：{len(xs)}")
    return ScanData(
        path=target,
        x=np.asarray(xs, dtype=float),
        y=np.asarray(ys, dtype=float),
        x_unit=_infer_unit(x_key),
        y_unit=_infer_unit(y_key),
    )


def _find_column(fields: list[str], keywords: tuple[str, ...]) -> str | None:
    lowered = [(field, field.lower()) for field in fields]
    for keyword in keywords:
        for field, low in lowered:
            if keyword in low:
                return field
    return None


def _infer_unit(column: str) -> str:
    lowered = column.lower()
    if "(mm)" in lowered:
        return "mm"
    if "(nm)" in lowered:
        return "nm"
    if "(mv)" in lowered or "(mv)" in lowered.replace(" ", ""):
        return "mV"
    return ""


__all__ = ["ScanData", "default_data_root", "read_scan_csv"]
