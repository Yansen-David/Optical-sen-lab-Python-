"""传统基线：峰间距、FFT、自相关。

基线是第 4 步的“必须打败的对手”：
如果传统方法已经足够准，CNN 必须有明确增益才值得上线。
"""

from __future__ import annotations

from dataclasses import dataclass

import numpy as np

from optical_lab.analysis.dataset import SyntheticDataset
from optical_lab.analysis.signal import (
    SpacingEstimate,
    estimate_spacing_autocorrelation,
    estimate_spacing_fft,
    estimate_spacing_peaks,
)

METHOD_NAMES: tuple[str, ...] = ("peaks", "autocorrelation", "fft")


@dataclass(frozen=True, slots=True)
class MethodReport:
    """一个方法在一个数据集上的误差摘要。"""

    method: str
    split: str
    n: int
    failed: int
    mae: float
    rmse: float
    mape_pct: float
    median_abs_error: float
    within_1pct: float
    within_5pct: float

    def to_dict(self) -> dict[str, object]:
        return {
            "method": self.method,
            "split": self.split,
            "n": self.n,
            "failed": self.failed,
            "mae": self.mae,
            "rmse": self.rmse,
            "mape_pct": self.mape_pct,
            "median_abs_error": self.median_abs_error,
            "within_1pct": self.within_1pct,
            "within_5pct": self.within_5pct,
        }


def estimate_spacing(profile: np.ndarray, dx: float, method: str) -> SpacingEstimate:
    """按方法名分派到具体估计器。"""
    normalized = method.strip().lower()
    if normalized in {"peak", "peaks"}:
        return estimate_spacing_peaks(profile, dx)
    if normalized in {"ac", "autocorr", "autocorrelation"}:
        return estimate_spacing_autocorrelation(profile, dx)
    if normalized in {"fft", "frequency"}:
        return estimate_spacing_fft(profile, dx)
    raise ValueError(f"未知方法 {method!r}，可选 {METHOD_NAMES}")


def evaluate_dataset(
    dataset: SyntheticDataset,
    *,
    split: str = "test",
    methods: tuple[str, ...] = METHOD_NAMES,
) -> list[MethodReport]:
    """在合成数据集的某个 split 上评估所有方法。"""
    subset = dataset.subset(split)
    reports: list[MethodReport] = []
    for method in methods:
        predictions: list[float] = []
        truth: list[float] = []
        failed = 0
        for profile, dx, expected in zip(
            subset.profiles,
            subset.dx_m,
            subset.fringe_spacing_m,
            strict=True,
        ):
            result = estimate_spacing(profile, float(dx), method)
            if not result.valid:
                failed += 1
                continue
            predictions.append(result.spacing)
            truth.append(float(expected))
        reports.append(
            _report(
                method=method,
                split=split,
                truth=np.asarray(truth, dtype=float),
                predictions=np.asarray(predictions, dtype=float),
                failed=failed,
            )
        )
    return reports


def evaluate_pairs(
    truth: np.ndarray,
    predictions: np.ndarray,
    *,
    method: str,
    split: str = "external",
    failed: int = 0,
) -> MethodReport:
    """给外部真实数据用：真值和预测值由调用方提供。"""
    return _report(
        method=method,
        split=split,
        truth=np.asarray(truth, dtype=float),
        predictions=np.asarray(predictions, dtype=float),
        failed=failed,
    )


def _report(
    *,
    method: str,
    split: str,
    truth: np.ndarray,
    predictions: np.ndarray,
    failed: int,
) -> MethodReport:
    if truth.size == 0:
        nan = float("nan")
        return MethodReport(method, split, 0, failed, nan, nan, nan, nan, nan, nan)
    if truth.shape != predictions.shape:
        raise ValueError("truth 与 predictions 形状必须一致")

    errors = predictions - truth
    absolute = np.abs(errors)
    relative = absolute / np.maximum(np.abs(truth), 1e-15)
    return MethodReport(
        method=method,
        split=split,
        n=int(truth.size),
        failed=int(failed),
        mae=float(np.mean(absolute)),
        rmse=float(np.sqrt(np.mean(errors**2))),
        mape_pct=float(np.mean(relative) * 100.0),
        median_abs_error=float(np.median(absolute)),
        within_1pct=float(np.mean(relative <= 0.01)),
        within_5pct=float(np.mean(relative <= 0.05)),
    )


__all__ = [
    "METHOD_NAMES",
    "MethodReport",
    "estimate_spacing",
    "evaluate_dataset",
    "evaluate_pairs",
]
