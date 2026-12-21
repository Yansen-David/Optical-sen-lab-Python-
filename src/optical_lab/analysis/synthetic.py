"""合成一维双缝条纹：用物理公式生成带标签、带噪声的训练/验证/测试数据。

物理骨架来自 ``optical_lab.domain.interference.intensity``：

    I(y) = cos²(π d y / (λ L))

再叠加单缝包络、可见度、背景、曝光、模糊、饱和、漂移和噪声。
真实图片没有像素/毫米标定时，合成数据负责提供已知真值；
真实 CSV / 图片只做外部验证，不参与训练。
"""

from __future__ import annotations

import argparse
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

from optical_lab.analysis.dataset import (
    LABEL_NAMES,
    SyntheticDataset,
    save_dataset,
    split_groups,
)
from optical_lab.domain.interference import intensity


@dataclass(frozen=True, slots=True)
class SyntheticParams:
    """一组物理参数；同一组参数可以生成多条不同噪声的样本。"""

    wavelength_m: float
    slit_spacing_m: float
    screen_distance_m: float
    screen_width_m: float
    slit_width_m: float
    samples: int = 512

    def __post_init__(self) -> None:
        values = (
            self.wavelength_m,
            self.slit_spacing_m,
            self.screen_distance_m,
            self.screen_width_m,
            self.slit_width_m,
        )
        if not all(math.isfinite(value) and value > 0 for value in values):
            raise ValueError("所有物理参数都必须是大于 0 的有限数")
        if self.slit_width_m >= self.slit_spacing_m / 2:
            raise ValueError("单缝宽度必须小于缝距的一半")
        if self.samples < 64:
            raise ValueError("采样点数至少为 64")

    @property
    def dx_m(self) -> float:
        return self.screen_width_m / (self.samples - 1)

    @property
    def fringe_spacing_m(self) -> float:
        return self.wavelength_m * self.screen_distance_m / self.slit_spacing_m

    @property
    def fringe_spacing_px(self) -> float:
        return self.fringe_spacing_m / self.dx_m

    @property
    def n_fringes(self) -> float:
        return self.screen_width_m / self.fringe_spacing_m


def make_profile(
    params: SyntheticParams,
    rng: np.random.Generator,
    *,
    visibility: float | None = None,
    background: float | None = None,
    noise_sigma: float | None = None,
    blur_sigma_px: float | None = None,
    gain: float | None = None,
    offset: float | None = None,
    saturation: float | None = None,
    drift: float | None = None,
) -> np.ndarray:
    """生成一条带真实感退化的 1D 强度剖面。"""
    n = params.samples
    positions = np.linspace(-params.screen_width_m / 2, params.screen_width_m / 2, n)

    fringe = intensity(
        positions,
        wavelength_m=params.wavelength_m,
        slit_spacing_m=params.slit_spacing_m,
        screen_distance_m=params.screen_distance_m,
    )
    envelope = np.sinc(
        params.slit_width_m * positions / (params.wavelength_m * params.screen_distance_m)
    )
    envelope = envelope**2

    visibility = _pick(rng, visibility, 0.55, 1.0)
    background = _pick(rng, background, 0.0, 0.15)
    noise_sigma = _pick(rng, noise_sigma, 0.005, 0.06)
    blur_sigma_px = _pick(rng, blur_sigma_px, 0.0, 2.0)
    gain = _pick(rng, gain, 0.7, 1.3)
    offset = _pick(rng, offset, -0.05, 0.10)
    saturation = _pick(rng, saturation, 0.9, 1.5)
    drift = _pick(rng, drift, 0.0, 0.12)

    profile = background + visibility * envelope * fringe
    profile = profile * gain + offset
    profile = np.clip(profile, 0.0, saturation)

    if blur_sigma_px > 0.05:
        profile = _gaussian_blur(profile, blur_sigma_px)

    if drift > 0.0:
        normalized = np.linspace(-1.0, 1.0, n)
        profile = profile + drift * (0.6 * normalized + 0.4 * normalized**2)

    profile = profile + rng.normal(0.0, noise_sigma, size=n)
    shot = rng.normal(0.0, 1.0, size=n) * np.sqrt(np.maximum(profile, 0.0)) * noise_sigma * 0.35
    return (profile + shot).astype(np.float32)


def sample_params(rng: np.random.Generator, *, samples: int = 512) -> SyntheticParams:
    """在可见光/教学实验范围内随机抽一组参数，保证条纹可分辨。"""
    for _ in range(200):
        wavelength_m = float(rng.uniform(450e-9, 680e-9))
        slit_spacing_m = float(10 ** rng.uniform(math.log10(0.06e-3), math.log10(1.2e-3)))
        screen_distance_m = float(rng.uniform(0.15, 2.0))
        screen_width_m = float(rng.uniform(0.012, 0.030))
        slit_width_m = float(rng.uniform(0.008e-3, min(0.18e-3, slit_spacing_m * 0.4)))

        params = SyntheticParams(
            wavelength_m=wavelength_m,
            slit_spacing_m=slit_spacing_m,
            screen_distance_m=screen_distance_m,
            screen_width_m=screen_width_m,
            slit_width_m=slit_width_m,
            samples=samples,
        )
        if 3.0 <= params.n_fringes <= 60.0 and params.fringe_spacing_px >= 4.0:
            return params
    raise RuntimeError("无法在限定范围内抽到可分辨的条纹参数")


def generate_dataset(
    *,
    groups: int = 600,
    per_group: int = 10,
    samples: int = 512,
    seed: int = 20261123,
) -> SyntheticDataset:
    """生成按参数组切分的合成数据集。"""
    if groups < 3:
        raise ValueError("groups 至少为 3")
    if per_group < 1:
        raise ValueError("per_group 至少为 1")

    rng = np.random.default_rng(seed)
    profiles: list[np.ndarray] = []
    labels: list[list[float]] = []
    dx_values: list[float] = []
    group_ids: list[int] = []

    for group in range(groups):
        params = sample_params(rng, samples=samples)
        label = [
            params.fringe_spacing_m,
            params.slit_spacing_m,
            params.wavelength_m,
            params.screen_distance_m,
        ]
        for _ in range(per_group):
            profiles.append(make_profile(params, rng))
            labels.append(label.copy())
            dx_values.append(params.dx_m)
            group_ids.append(group)

    group_array = np.asarray(group_ids, dtype=np.int64)
    return SyntheticDataset(
        profiles=np.stack(profiles),
        labels=np.asarray(labels, dtype=np.float64),
        dx_m=np.asarray(dx_values, dtype=np.float64),
        group_ids=group_array,
        split=split_groups(group_array, seed=seed + 1),
    )


def _pick(
    rng: np.random.Generator,
    value: float | None,
    low: float,
    high: float,
) -> float:
    return float(value) if value is not None else float(rng.uniform(low, high))


def _gaussian_blur(values: np.ndarray, sigma: float) -> np.ndarray:
    radius = max(1, int(round(4.0 * sigma)))
    x = np.arange(-radius, radius + 1, dtype=float)
    kernel = np.exp(-0.5 * (x / sigma) ** 2)
    kernel /= kernel.sum()
    padded = np.pad(values, (radius, radius), mode="edge")
    return np.convolve(padded, kernel, mode="valid")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="生成合成双缝条纹数据集")
    parser.add_argument("--out", type=Path, default=Path("data/synthetic/double_slit.npz"))
    parser.add_argument("--groups", type=int, default=600)
    parser.add_argument("--per-group", type=int, default=10)
    parser.add_argument("--samples", type=int, default=512)
    parser.add_argument("--seed", type=int, default=20261123)
    args = parser.parse_args(argv)

    dataset = generate_dataset(
        groups=args.groups,
        per_group=args.per_group,
        samples=args.samples,
        seed=args.seed,
    )
    target = save_dataset(
        args.out,
        dataset,
        meta={
            "kind": "synthetic",
            "seed": args.seed,
            "groups": args.groups,
            "per_group": args.per_group,
            "samples": args.samples,
            "label_names": list(LABEL_NAMES),
        },
    )
    print(json.dumps({"path": str(target), **dataset.summary()}, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
