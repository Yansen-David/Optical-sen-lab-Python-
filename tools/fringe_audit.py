"""真实条纹数据审计：提取 1D 剖面、找峰、估计条纹间距。

这不是正式的分析模块，只是数据接入前的“体检工具”：

- 对图片：取中间一条水平带，做列平均，得到 1D 强度剖面；
- 对 CSV：读取微米位移台位置和光强，得到 1D 扫描；
- 去基线、平滑、找峰，输出峰值位置/间距和诊断图。

用法（在项目根目录）：

    python tools/fringe_audit.py image "C:/.../double slit.tif" --out out/
    python tools/fringe_audit.py scan "C:/.../14slit.csv" --out out/

输出：

- ``<name>_profile.csv``：x/intensity
- ``<name>_audit.png``：原图/信号 + 峰值
- ``<name>_audit.json``：峰值、间距、采样信息
"""

from __future__ import annotations

import argparse
import csv
import json
import math
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from matplotlib.patches import Rectangle
from PIL import Image


def load_grayscale(path: Path) -> np.ndarray:
    with Image.open(path) as image:
        return np.asarray(image.convert("L"), dtype=float)


def moving_average(values: np.ndarray, window: int) -> np.ndarray:
    window = max(1, min(int(window), len(values)))
    if window == 1:
        return values.astype(float, copy=True)
    kernel = np.ones(window, dtype=float) / window
    padded = np.pad(values, (window // 2, window - 1 - window // 2), mode="edge")
    return np.convolve(padded, kernel, mode="valid")


def detrend(values: np.ndarray, window: int) -> np.ndarray:
    baseline = moving_average(values, window)
    return values.astype(float) - baseline


def normalize(values: np.ndarray) -> np.ndarray:
    low = float(np.percentile(values, 5))
    high = float(np.percentile(values, 95))
    if high - low < 1e-12:
        return np.zeros_like(values, dtype=float)
    return (values - low) / (high - low)


def find_peaks(
    values: np.ndarray,
    *,
    min_distance: int = 5,
    threshold: float = 0.25,
) -> np.ndarray:
    """简单的局部极大值 + 最小间距过滤。"""
    if len(values) < 3:
        return np.array([], dtype=int)

    candidates = np.where((values[1:-1] > values[:-2]) & (values[1:-1] >= values[2:]))[0] + 1
    if candidates.size == 0:
        return candidates

    cutoff = float(np.median(values) + threshold * (np.percentile(values, 95) - np.median(values)))
    candidates = np.array([index for index in candidates if values[index] >= cutoff], dtype=int)
    if candidates.size == 0:
        return candidates

    chosen: list[int] = []
    for index in sorted(candidates, key=lambda item: values[item], reverse=True):
        if all(abs(index - other) >= min_distance for other in chosen):
            chosen.append(int(index))
    return np.array(sorted(chosen), dtype=int)


def spacing_stats(positions: np.ndarray) -> dict[str, float]:
    if positions.size < 2:
        return {
            "count": float(positions.size),
            "spacing": float("nan"),
            "spacing_std": float("nan"),
        }
    gaps = np.diff(positions.astype(float))
    return {
        "count": float(positions.size),
        "spacing": float(np.median(gaps)),
        "spacing_std": float(np.std(gaps)),
    }


def extract_image_profile(image: np.ndarray, band_fraction: float) -> tuple[np.ndarray, int, int]:
    height, width = image.shape
    band_fraction = float(np.clip(band_fraction, 0.05, 1.0))
    band_height = max(1, int(round(height * band_fraction)))
    top = (height - band_height) // 2
    bottom = top + band_height
    profile = image[top:bottom, :].mean(axis=0)
    return profile, top, bottom


def audit_image(
    path: Path, out_dir: Path, band_fraction: float, mm_per_pixel: float | None
) -> dict:
    image = load_grayscale(path)
    profile, top, bottom = extract_image_profile(image, band_fraction)
    smooth = moving_average(profile, max(3, len(profile) // 80))
    signal = normalize(detrend(smooth, max(11, len(profile) // 12)))
    peaks = find_peaks(signal, min_distance=max(4, len(profile) // 60))
    stats = spacing_stats(peaks)

    x = np.arange(len(profile), dtype=float)
    out_dir.mkdir(parents=True, exist_ok=True)
    stem = path.stem.replace(" ", "_")

    with (out_dir / f"{stem}_profile.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["x_px", "intensity", "normalized"])
        for x_value, raw, norm in zip(x, profile, signal, strict=True):
            writer.writerow([f"{x_value:.3f}", f"{raw:.6f}", f"{norm:.6f}"])

    figure, (ax_image, ax_profile) = plt.subplots(
        2,
        1,
        figsize=(12, 6),
        gridspec_kw={"height_ratios": [1, 2]},
        constrained_layout=True,
    )
    ax_image.imshow(image, cmap="gray", aspect="auto")
    ax_image.add_patch(
        Rectangle(
            (0, top),
            image.shape[1],
            bottom - top,
            fill=False,
            edgecolor="#d9480f",
            linewidth=1.5,
        )
    )
    ax_image.set_title(f"{path.name}  (band rows {top}:{bottom})")
    ax_image.set_axis_off()

    ax_profile.plot(x, signal, color="#1c7ed6", linewidth=1.0, label="normalized profile")
    if peaks.size:
        ax_profile.scatter(peaks, signal[peaks], color="#d9480f", s=28, zorder=3, label="peaks")
        for index in peaks[:12]:
            ax_profile.axvline(index, color="#d9480f", alpha=0.15, linewidth=0.8)
    ax_profile.set_xlabel("x / pixel")
    ax_profile.set_ylabel("normalized intensity")
    ax_profile.set_title(
        f"peaks={stats['count']:.0f}, median spacing={stats['spacing']:.1f} px"
        + (
            f" = {stats['spacing'] * mm_per_pixel:.3f} mm"
            if mm_per_pixel is not None and math.isfinite(stats["spacing"])
            else ""
        )
    )
    ax_profile.grid(alpha=0.2)
    ax_profile.legend(loc="upper right")
    figure.savefig(out_dir / f"{stem}_audit.png", dpi=160)
    plt.close(figure)

    result = {
        "source": str(path),
        "kind": "image",
        "width": int(image.shape[1]),
        "height": int(image.shape[0]),
        "band_rows": [int(top), int(bottom)],
        "band_fraction": band_fraction,
        "peaks_px": peaks.tolist(),
        "n_peaks": int(peaks.size),
        "spacing_px": stats["spacing"],
        "spacing_std_px": stats["spacing_std"],
        "mm_per_pixel": mm_per_pixel,
        "spacing_mm": stats["spacing"] * mm_per_pixel if mm_per_pixel is not None else None,
    }
    (out_dir / f"{stem}_audit.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


def read_scan_csv(path: Path) -> tuple[np.ndarray, np.ndarray]:
    with path.open("r", encoding="utf-8-sig", newline="") as handle:
        reader = csv.DictReader(handle)
        if reader.fieldnames is None:
            raise ValueError(f"{path} 没有表头")
        x_key = next((key for key in reader.fieldnames if "Micrometer" in key), None)
        y_key = next((key for key in reader.fieldnames if "Average Voltage (mV)" in key), None)
        if y_key is None:
            y_key = next((key for key in reader.fieldnames if "Voltage" in key), None)
        if x_key is None or y_key is None:
            raise ValueError(f"{path} 找不到位置/光强列：{reader.fieldnames}")
        xs: list[float] = []
        ys: list[float] = []
        for row in reader:
            try:
                xs.append(float(row[x_key]))
                ys.append(float(row[y_key]))
            except (TypeError, ValueError):
                continue
    return np.asarray(xs, dtype=float), np.asarray(ys, dtype=float)


def audit_scan(path: Path, out_dir: Path) -> dict:
    x, raw = read_scan_csv(path)
    if len(x) < 3:
        raise ValueError(f"{path} 有效数据点太少：{len(x)}")
    order = np.argsort(x)
    x = x[order]
    raw = raw[order]

    step = float(np.median(np.diff(x))) if len(x) > 1 else float("nan")
    smooth = moving_average(raw, max(3, len(raw) // 20))
    signal = normalize(detrend(smooth, max(5, len(raw) // 4)))
    peaks = find_peaks(signal, min_distance=max(2, len(raw) // 40))
    stats = spacing_stats(x[peaks])

    out_dir.mkdir(parents=True, exist_ok=True)
    stem = path.stem.replace(" ", "_")

    with (out_dir / f"{stem}_profile.csv").open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(["x_mm", "voltage_mv", "normalized"])
        for x_value, raw_value, norm in zip(x, raw, signal, strict=True):
            writer.writerow([f"{x_value:.6f}", f"{raw_value:.6f}", f"{norm:.6f}"])

    figure, (ax_raw, ax_signal) = plt.subplots(
        2,
        1,
        figsize=(11, 6),
        gridspec_kw={"height_ratios": [1, 2]},
        constrained_layout=True,
    )
    ax_raw.plot(x, raw, color="#495057", linewidth=1.0)
    ax_raw.set_ylabel("voltage / mV")
    ax_raw.set_title(f"{path.name}  raw scan (step={step:.4f} mm)")
    ax_raw.grid(alpha=0.2)

    ax_signal.plot(x, signal, color="#1c7ed6", linewidth=1.0, label="normalized / detrended")
    if peaks.size:
        ax_signal.scatter(x[peaks], signal[peaks], color="#d9480f", s=32, zorder=3, label="peaks")
        for value in x[peaks]:
            ax_signal.axvline(value, color="#d9480f", alpha=0.12, linewidth=0.8)
    ax_signal.set_xlabel("micrometer position / mm")
    ax_signal.set_ylabel("normalized intensity")
    ax_signal.set_title(
        f"peaks={stats['count']:.0f}, median spacing={stats['spacing']:.4f} mm"
        f" (std={stats['spacing_std']:.4f})"
    )
    ax_signal.grid(alpha=0.2)
    ax_signal.legend(loc="upper right")
    figure.savefig(out_dir / f"{stem}_audit.png", dpi=160)
    plt.close(figure)

    result = {
        "source": str(path),
        "kind": "scan",
        "n_samples": int(len(x)),
        "step_mm": step,
        "x_range_mm": [float(x.min()), float(x.max())],
        "peaks_mm": x[peaks].tolist(),
        "n_peaks": int(peaks.size),
        "spacing_mm": stats["spacing"],
        "spacing_std_mm": stats["spacing_std"],
    }
    (out_dir / f"{stem}_audit.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    return result


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="真实条纹数据审计")
    parser.add_argument("kind", choices=["image", "scan"])
    parser.add_argument("path", type=Path)
    parser.add_argument("--out", type=Path, default=Path("audit_out"))
    parser.add_argument("--band", type=float, default=0.35, help="图片中间取带比例，默认 0.35")
    parser.add_argument("--mm-per-pixel", type=float, default=None)
    args = parser.parse_args(argv)

    if args.kind == "image":
        result = audit_image(args.path, args.out, args.band, args.mm_per_pixel)
    else:
        result = audit_scan(args.path, args.out)

    print(json.dumps(result, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
