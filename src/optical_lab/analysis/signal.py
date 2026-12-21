"""一维条纹信号的基础处理：去基线、找峰、FFT、自相关。

这里只做数学，不读文件、不画图、不依赖 scipy。
所有“间距”既返回像素/采样点单位，也返回传入的物理单位（dx）。
"""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np


@dataclass(frozen=True, slots=True)
class SpacingEstimate:
    """一次条纹间距估计的结果。"""

    spacing: float
    spacing_px: float
    method: str
    confidence: float
    n_peaks: int = 0
    n_cycles: float = 0.0
    note: str = ""

    @property
    def valid(self) -> bool:
        return math.isfinite(self.spacing) and self.spacing > 0.0


def prepare_signal(
    profile: np.ndarray,
    *,
    smooth: int | None = None,
    baseline: int | None = None,
) -> np.ndarray:
    """清洗、平滑、去基线并归一化，得到零均值、单位尺度的信号。

    去基线窗口必须明显大于最长的条纹周期，否则会把“宽条纹”当成基线减掉，
    在条纹间距接近屏宽三分之一时产生严重偏差。默认窗口取屏宽的一半；
    FFT 会先用短窗口探测，再对宽条纹改用长窗口。
    """
    values = _sanitize(profile)
    count = values.size
    window = smooth if smooth is not None else max(3, count // 120)
    smoothed = moving_average(values, window)
    baseline_window = baseline if baseline is not None else max(31, count // 2)
    signal = smoothed - moving_average(smoothed, baseline_window)
    scale = float(np.percentile(signal, 95) - np.percentile(signal, 5))
    if scale < 1e-12:
        return np.zeros_like(values, dtype=float)
    return signal / scale


def moving_average(values: np.ndarray, window: int) -> np.ndarray:
    """边缘填充的滑动平均，输出长度与输入相同。"""
    array = np.asarray(values, dtype=float).ravel()
    window = max(1, min(int(window), array.size))
    if window == 1:
        return array.copy()
    kernel = np.ones(window, dtype=float) / window
    left = window // 2
    right = window - 1 - left
    padded = np.pad(array, (left, right), mode="edge")
    return np.convolve(padded, kernel, mode="valid")


def detrend(values: np.ndarray, window: int) -> np.ndarray:
    """减去滑动平均基线。"""
    array = np.asarray(values, dtype=float).ravel()
    return array - moving_average(array, window)


def normalize(values: np.ndarray) -> np.ndarray:
    """用 5% / 95% 分位数做稳健归一化。"""
    array = np.asarray(values, dtype=float).ravel()
    low = float(np.percentile(array, 5))
    high = float(np.percentile(array, 95))
    if high - low < 1e-12:
        return np.zeros_like(array, dtype=float)
    return (array - low) / (high - low)


def find_peaks(
    values: np.ndarray,
    *,
    min_distance: int = 5,
    prominence: float = 0.08,
) -> np.ndarray:
    """局部极大值 + 最小间距 + 相对 prominence 过滤。

    不依赖 scipy。prominence 以信号的峰谷差为尺度，0.08 表示
    至少要比两侧谷底高 8% 的全幅。
    """
    array = _sanitize(values)
    if array.size < 3:
        return np.array([], dtype=int)

    candidates = np.where((array[1:-1] > array[:-2]) & (array[1:-1] >= array[2:]))[0] + 1
    if candidates.size == 0:
        return np.array([], dtype=int)

    span = float(np.ptp(array))
    if span < 1e-12:
        return np.array([], dtype=int)

    kept: list[int] = []
    for index in candidates:
        left = index - 1
        while left >= 0 and array[left] <= array[index]:
            left -= 1
        right = index + 1
        while right < array.size and array[right] <= array[index]:
            right += 1

        left_min = float(np.min(array[left + 1 : index + 1]))
        right_min = float(np.min(array[index:right]))
        height = array[index] - max(left_min, right_min)
        if height >= prominence * span:
            kept.append(int(index))

    if not kept:
        return np.array([], dtype=int)

    min_distance = max(1, int(min_distance))
    chosen: list[int] = []
    for index in sorted(kept, key=lambda item: array[item], reverse=True):
        if all(abs(index - other) >= min_distance for other in chosen):
            chosen.append(index)
    return np.array(sorted(chosen), dtype=int)


def median_spacing(positions: np.ndarray) -> tuple[float, float, int]:
    """返回 (中位间距, 间距标准差, 峰数)。"""
    values = np.asarray(positions, dtype=float).ravel()
    if values.size < 2:
        return (float("nan"), float("nan"), int(values.size))
    gaps = np.diff(values)
    return (float(np.median(gaps)), float(np.std(gaps)), int(values.size))


def estimate_spacing_peaks(profile: np.ndarray, dx: float) -> SpacingEstimate:
    """峰间距法：找亮纹峰，取相邻峰间距的中位数。"""
    _check_dx(dx)
    signal = prepare_signal(profile)
    peaks = find_peaks(
        signal,
        min_distance=max(3, signal.size // 80),
        prominence=0.05,
    )
    spacing_px, std, count = median_spacing(peaks)
    if not math.isfinite(spacing_px) or spacing_px <= 0:
        return SpacingEstimate(float("nan"), float("nan"), "peaks", 0.0, count)

    confidence = 1.0 - std / spacing_px if spacing_px > 0 else 0.0
    confidence = float(np.clip(confidence, 0.0, 1.0))
    return SpacingEstimate(
        spacing=spacing_px * dx,
        spacing_px=spacing_px,
        method="peaks",
        confidence=confidence,
        n_peaks=count,
        n_cycles=signal.size / spacing_px,
    )


def estimate_spacing_fft(profile: np.ndarray, dx: float) -> SpacingEstimate:
    """FFT 主频法：对去基线信号做 Hann 窗，取主频并做抛物线插值。

    去基线窗口按条纹宽度自适应：宽条纹（少于 8 个峰）用长窗口，
    避免把条纹本身当作基线减掉；窄条纹用更短的窗口，既抑制缓慢照明漂移，
    也避免把单缝 sinc² 包络当成主频（包络周期通常远大于条纹周期）。
    """
    _check_dx(dx)
    count = int(np.asarray(profile).size)
    baseline = max(31, count // 2) if _looks_wide(profile) else max(31, count // 16)
    signal = prepare_signal(profile, baseline=baseline)
    count = signal.size
    if count < 8 or np.max(np.abs(signal)) < 1e-12:
        return SpacingEstimate(float("nan"), float("nan"), "fft", 0.0)

    window = np.hanning(count)
    spectrum = np.abs(np.fft.rfft(signal * window)) ** 2
    low = 2
    high = max(low + 1, count // 2)
    if high <= low:
        return SpacingEstimate(float("nan"), float("nan"), "fft", 0.0)

    band = spectrum[low:high]
    peak = int(np.argmax(band)) + low
    peak_power = float(spectrum[peak])
    total_power = float(np.sum(spectrum[low:high]))
    if peak_power <= 0.0 or total_power <= 0.0:
        return SpacingEstimate(float("nan"), float("nan"), "fft", 0.0)

    delta = _parabolic_offset(
        float(spectrum[peak - 1]),
        peak_power,
        float(spectrum[peak + 1]) if peak + 1 < spectrum.size else peak_power,
    )
    frequency = (peak + delta) / count
    if not math.isfinite(frequency) or frequency <= 0:
        return SpacingEstimate(float("nan"), float("nan"), "fft", 0.0)

    spacing_px = 1.0 / frequency
    return SpacingEstimate(
        spacing=spacing_px * dx,
        spacing_px=spacing_px,
        method="fft",
        confidence=float(np.clip(peak_power / total_power, 0.0, 1.0)),
        n_cycles=float(count / spacing_px),
    )


def estimate_spacing_autocorrelation(profile: np.ndarray, dx: float) -> SpacingEstimate:
    """自相关法：取第一个显著的非零滞后峰作为周期。"""
    _check_dx(dx)
    signal = prepare_signal(profile)
    count = signal.size
    if count < 16 or np.max(np.abs(signal)) < 1e-12:
        return SpacingEstimate(float("nan"), float("nan"), "autocorrelation", 0.0)

    centered = signal - np.mean(signal)
    size = 1 << (2 * count - 1).bit_length()
    spectrum = np.fft.rfft(centered, size)
    ac = np.fft.irfft(spectrum * np.conjugate(spectrum), size)[:count]
    if ac[0] <= 0:
        return SpacingEstimate(float("nan"), float("nan"), "autocorrelation", 0.0)
    ac = ac / ac[0]

    min_lag = max(2, count // 100)
    max_lag = max(min_lag + 1, count // 2)
    candidates = (
        np.where(
            (ac[min_lag + 1 : max_lag - 1] > ac[min_lag : max_lag - 2])
            & (ac[min_lag + 1 : max_lag - 1] >= ac[min_lag + 2 : max_lag])
            & (ac[min_lag + 1 : max_lag - 1] > 0.15)
        )[0]
        + min_lag
        + 1
    )
    if candidates.size == 0:
        return SpacingEstimate(float("nan"), float("nan"), "autocorrelation", 0.0)

    lag = int(candidates[0])
    delta = _parabolic_offset(float(ac[lag - 1]), float(ac[lag]), float(ac[lag + 1]))
    spacing_px = lag + delta
    if spacing_px <= 0:
        return SpacingEstimate(float("nan"), float("nan"), "autocorrelation", 0.0)

    return SpacingEstimate(
        spacing=spacing_px * dx,
        spacing_px=spacing_px,
        method="autocorrelation",
        confidence=float(np.clip(ac[lag], 0.0, 1.0)),
        n_cycles=float(count / spacing_px),
    )


def _looks_wide(profile: np.ndarray) -> bool:
    """用原始信号（仅去线性趋势）判断是否只有少量宽条纹。"""
    values = _sanitize(profile)
    count = values.size
    if count < 32:
        return False
    smoothed = moving_average(values, max(3, count // 120))
    axis = np.linspace(-1.0, 1.0, count)
    trend = np.polyval(np.polyfit(axis, smoothed, 1), axis)
    signal = normalize(smoothed - trend)
    peaks = find_peaks(
        signal,
        min_distance=max(3, count // 80),
        prominence=0.05,
    )
    if peaks.size < 2 or peaks.size > 8:
        return False
    spacing, _, _ = median_spacing(peaks)
    return bool(math.isfinite(spacing) and spacing > count / 8.0)


def _parabolic_offset(left: float, center: float, right: float) -> float:
    denominator = left - 2.0 * center + right
    if abs(denominator) < 1e-12:
        return 0.0
    offset = 0.5 * (left - right) / denominator
    return float(np.clip(offset, -1.0, 1.0))


def _sanitize(values: np.ndarray) -> np.ndarray:
    array = np.asarray(values, dtype=float).ravel()
    if array.size == 0:
        raise ValueError("输入信号不能为空")
    if not np.all(np.isfinite(array)):
        finite = array[np.isfinite(array)]
        if finite.size == 0:
            raise ValueError("输入信号没有有限值")
        array = np.where(np.isfinite(array), array, float(np.median(finite)))
    return array


def _check_dx(dx: float) -> None:
    if not math.isfinite(float(dx)) or float(dx) <= 0:
        raise ValueError(f"dx 必须是大于 0 的有限数，收到 {dx!r}")


__all__ = [
    "SpacingEstimate",
    "detrend",
    "estimate_spacing_autocorrelation",
    "estimate_spacing_fft",
    "estimate_spacing_peaks",
    "find_peaks",
    "median_spacing",
    "moving_average",
    "normalize",
    "prepare_signal",
]
