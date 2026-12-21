"""第 6 步：把训练好的 CNN 接到单条剖面 / 图片上的推理入口。

GUI 只调用这里的公开函数；本模块不碰 matplotlib / tkinter / PIL，
图片先由调用方读成 numpy 灰度数组再传进来。没装 PyTorch 或找不到
模型文件时自动退回自相关基线；没有周期性条纹（单缝、圆孔等）直接
判为不可测；CNN 与峰位/自相关差太多时退回传统结果，原因都写进
``ProfileAnalysis.note``。
"""

from __future__ import annotations

import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from optical_lab.analysis.dataset import SyntheticDataset
from optical_lab.analysis.signal import (
    estimate_spacing_autocorrelation,
    find_peaks,
    median_spacing,
    normalize,
    prepare_signal,
)

MIN_PROFILE_LENGTH = 16
MIN_PEAK_DISTANCE = 5
PEAK_PROMINENCE = 0.08
BAND_RATIO_DEFAULT = 0.35
DISAGREEMENT_RATIO = 0.5


@dataclass(frozen=True, slots=True)
class ProfileAnalysis:
    """一次条纹间距推理的结果。

    ``spacing_px`` 永远是采样点/像素单位；只有调用方给出 ``dx_m``
    （每像素多少米）时 ``spacing_m`` 才有值——真实照片大多没有标定，
    此时只报像素并提示需要标定。
    """

    spacing_px: float
    spacing_m: float | None
    method: str
    n_peaks: int
    peak_positions: tuple[int, ...]
    confidence: float
    note: str = ""

    @property
    def valid(self) -> bool:
        return math.isfinite(self.spacing_px) and self.spacing_px > 0.0


def _sanitize_profile(profile: np.ndarray) -> np.ndarray:
    values = np.asarray(profile, dtype=float).ravel()
    if values.size < MIN_PROFILE_LENGTH:
        raise ValueError(f"剖面太短：{values.size} 点，至少需要 {MIN_PROFILE_LENGTH} 点")
    if not np.all(np.isfinite(values)):
        finite = values[np.isfinite(values)]
        if finite.size == 0:
            raise ValueError("剖面没有有限值")
        values = np.where(np.isfinite(values), values, float(np.median(finite)))
    return values


def prepare_image_profile(
    image: np.ndarray, *, band_ratio: float = BAND_RATIO_DEFAULT
) -> np.ndarray:
    """把 2D/3D 灰度图变成 1D 剖面：取中央横带逐列求平均。

    条纹通常在图像中部，取中央 35% 高的横带平均能压掉单行噪声，
    同时避开上下边缘的黑边和文字。
    """
    array = np.asarray(image)
    if array.ndim == 3:
        array = array[..., :3].mean(axis=2) if array.shape[-1] >= 3 else array[..., 0]
    elif array.ndim != 2:
        raise ValueError("image 必须是 (H, W) 或 (H, W, C) 数组")
    array = array.astype(np.float64)
    height, _width = array.shape
    band = max(1, int(round(height * band_ratio)))
    top = (height - band) // 2
    return array[top : top + band, :].mean(axis=0)


def _predict_cnn(
    profile: np.ndarray,
    model_path: Path | str | None,
    model: object | None,
) -> tuple[float | None, str]:
    """用 CNN 预测像素间距；失败返回 (None, 原因)。"""
    if model is None and model_path is None:
        return None, "未提供 CNN 模型，退回自相关基线"
    try:
        from optical_lab.analysis.cnn import load_checkpoint, predict
    except ImportError:
        return None, "未安装 PyTorch，退回自相关基线"

    if model is None:
        try:
            model, _config, _history, _meta = load_checkpoint(model_path)
        except FileNotFoundError:
            return None, f"找不到模型文件 {model_path}，退回自相关基线"
        except Exception as exc:  # pragma: no cover - 防御性兜底
            return None, f"模型加载失败（{exc!r}），退回自相关基线"

    profile = np.asarray(profile, dtype=float).ravel()
    length = profile.size
    dataset = SyntheticDataset(
        profiles=profile[None, :].astype(np.float32),
        labels=np.ones((1, 4), dtype=np.float64),
        dx_m=np.asarray([1.0]),
        group_ids=np.asarray([0], dtype=np.int64),
        split=np.asarray(["test"]),
    )
    try:
        spacing_px = float(predict(model, dataset, device="cpu")[0])
    except Exception as exc:  # pragma: no cover - 防御性兜底
        return None, f"CNN 推理失败（{exc!r}），退回自相关基线"
    if not math.isfinite(spacing_px) or spacing_px <= 0.0 or spacing_px >= length:
        return None, f"CNN 输出不合理（{spacing_px:.3g} px），退回自相关基线"
    return spacing_px, ""


def analyze_profile(
    profile: np.ndarray,
    *,
    dx_m: float | None = None,
    use_cnn: bool = True,
    model_path: Path | str | None = None,
    model: object | None = None,
) -> ProfileAnalysis:
    """推理单条剖面，返回条纹间距与峰位置。

    - ``dx_m``：每像素多少米；不给就只报像素间距并在 note 里说明。
    - ``use_cnn``：默认用 CNN，失败自动退回自相关；也可传 ``model``
      复用已经加载好的模型，避免每次推理都读盘。
    """
    values = _sanitize_profile(profile)
    signal = normalize(prepare_signal(values))
    peaks = find_peaks(
        signal,
        min_distance=max(3, int(MIN_PEAK_DISTANCE)),
        prominence=PEAK_PROMINENCE,
    )
    notes: list[str] = []
    ac_estimate = estimate_spacing_autocorrelation(values, dx=1.0)
    ac_px, ac_confidence = ac_estimate.spacing_px, ac_estimate.confidence
    median_gap = math.nan
    if peaks.size >= 2:
        gap, _std, _count = median_spacing(peaks)
        if math.isfinite(gap) and gap > 0:
            median_gap = gap

    # 周期性判定：单缝、圆孔这类没有周期性条纹的图，CNN 会硬造一个
    # 数字，必须在推理前挡掉——自相关和峰位都说"没有周期"才算不可测。
    periodic = (math.isfinite(median_gap)) or (math.isfinite(ac_px) and ac_px > 0.0)
    if not periodic:
        return ProfileAnalysis(
            spacing_px=math.nan,
            spacing_m=None,
            method="none",
            n_peaks=int(peaks.size),
            peak_positions=tuple(int(p) for p in peaks),
            confidence=0.0,
            note="没有周期性条纹，无法测量条纹间距（单缝、圆孔等图案不适用）",
        )

    method = "autocorrelation"
    if math.isfinite(ac_px) and ac_px > 0.0:
        spacing_px = float(ac_px)
        confidence = float(ac_confidence)
    else:
        # 自相关没量出来、但峰位有周期：用峰位中位间距兜底。
        method = "peaks"
        spacing_px = float(median_gap)
        confidence = 0.5

    if use_cnn:
        cnn_px, reason = _predict_cnn(values, model_path, model)
        if cnn_px is not None:
            # CNN 与"峰位/自相关"互相印证；差得太离谱说明输入超出了
            # 训练分布（比如低频方波光栅），采用传统结果并注明原因。
            reference = median_gap if math.isfinite(median_gap) else ac_px
            if (
                math.isfinite(reference)
                and reference > 0.0
                and abs(cnn_px - reference) / reference > DISAGREEMENT_RATIO
            ):
                notes.append(
                    f"CNN 结果 {cnn_px:.2f} px 与参考值 {reference:.2f} px 相差过大，已采用传统方法"
                )
                if math.isfinite(median_gap):
                    method, spacing_px, confidence = "peaks", float(median_gap), 0.5
                else:
                    method, spacing_px, confidence = (
                        "autocorrelation",
                        float(ac_px),
                        float(ac_confidence),
                    )
            else:
                method, spacing_px, confidence = "cnn", float(cnn_px), 1.0
        else:
            notes.append(reason)

    if dx_m is not None:
        if not math.isfinite(float(dx_m)) or float(dx_m) <= 0:
            raise ValueError(f"dx_m 必须是大于 0 的有限数，收到 {dx_m!r}")
        spacing_m = spacing_px * float(dx_m)
    else:
        spacing_m = None
        notes.append("没有 mm/px 标定，只能给出像素间距")

    return ProfileAnalysis(
        spacing_px=float(spacing_px),
        spacing_m=float(spacing_m) if spacing_m is not None else None,
        method=method,
        n_peaks=int(peaks.size),
        peak_positions=tuple(int(p) for p in peaks),
        confidence=float(confidence),
        note="；".join(notes),
    )


def analyze_image(
    image: np.ndarray,
    *,
    dx_m: float | None = None,
    band_ratio: float = BAND_RATIO_DEFAULT,
    use_cnn: bool = True,
    model_path: Path | str | None = None,
    model: object | None = None,
) -> tuple[np.ndarray, ProfileAnalysis]:
    """图片 → (1D 剖面, 分析结果)，供 GUI 一次拿到两样东西。"""
    profile = prepare_image_profile(image, band_ratio=band_ratio)
    result = analyze_profile(
        profile,
        dx_m=dx_m,
        use_cnn=use_cnn,
        model_path=model_path,
        model=model,
    )
    return profile, result


def _default_data_root() -> Path:
    """数据目录：优先环境变量 OPTILAB_DATA，否则用桌面的 OptiLab_Data。"""
    import os

    env = os.environ.get("OPTILAB_DATA", "").strip()
    if env:
        return Path(env)
    return Path.home() / "Desktop" / "OptiLab_Data"


def find_checkpoint(data_root: Path | str | None = None) -> Path | None:
    """在数据目录里找训练好的模型；找不到返回 None。

    没传 ``data_root`` 时：先看环境变量 ``OPTILAB_DATA``，没设置就
    自动去桌面的 ``OptiLab_Data`` 找，这样 GUI 开箱就能用上 CNN。
    """
    if data_root is None:
        data_root = _default_data_root()
    if not data_root:
        return None
    candidate = Path(data_root) / "audit" / "cnn" / "cnn_model.pt"
    return candidate if candidate.exists() else None


__all__ = [
    "ProfileAnalysis",
    "analyze_image",
    "analyze_profile",
    "find_checkpoint",
    "prepare_image_profile",
]
