"""第 4 步验收脚本：合成数据 + 真实扫描 + 真实图片的基线报告。

用法（项目根目录，使用项目 venv）：

    python tools/run_baseline.py

``--data``、``--out`` 和 ``--scans`` 默认都取数据根目录；数据根目录优先取
环境变量 ``OPTILAB_DATA``，未设置时为当前用户桌面的 ``OptiLab_Data``。

输出：

- ``baseline_metrics.json``：测试集/外部扫描/图片的指标；
- ``baseline_predictions.csv``：测试集逐样本预测；
- ``baseline_metrics.png``：MAE 与 5% 命中率；
- ``baseline_scatter.png``：预测 vs 真值；
- ``synthetic_examples.png``：合成样本示例。
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

from optical_lab.analysis.baseline import METHOD_NAMES, estimate_spacing, evaluate_dataset
from optical_lab.analysis.dataset import load_dataset
from optical_lab.analysis.io import default_data_root, read_scan_csv


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="传统基线验收报告")
    parser.add_argument("--data", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--scans", type=Path, default=None)
    parser.add_argument("--image", type=Path, default=None)
    args = parser.parse_args(argv)

    data_root = default_data_root()
    data_path = args.data or (data_root / "synthetic" / "double_slit.npz")
    out_dir = args.out or (data_root / "audit")
    scans_dir = args.scans or (data_root / "calibrated_scans")
    out_dir.mkdir(parents=True, exist_ok=True)
    dataset = load_dataset(data_path)
    reports = evaluate_dataset(dataset, split="test")

    test = dataset.subset("test")
    predictions: dict[str, np.ndarray] = {}
    for method in METHOD_NAMES:
        values = []
        for profile, dx in zip(test.profiles, test.dx_m, strict=True):
            result = estimate_spacing(profile, float(dx), method)
            values.append(result.spacing if result.valid else np.nan)
        predictions[method] = np.asarray(values, dtype=float)

    _write_predictions(out_dir / "baseline_predictions.csv", test, predictions)
    _plot_metrics(out_dir / "baseline_metrics.png", reports)
    _plot_scatter(out_dir / "baseline_scatter.png", test.fringe_spacing_m, predictions)
    _plot_examples(out_dir / "synthetic_examples.png", dataset)

    external = _external_scans(scans_dir)
    image_result = _image_audit(args.image) if args.image is not None else None
    summary = {
        "dataset": dataset.summary(),
        "test": [report.to_dict() for report in reports],
        "external_scans": external,
        "image": image_result,
    }
    (out_dir / "baseline_metrics.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


def _external_scans(scan_dir: Path) -> dict[str, object]:
    expected = {"14slit": 0.9, "18slit": 0.7}
    output: dict[str, object] = {}
    for stem, truth_mm in expected.items():
        path = scan_dir / f"{stem}.csv"
        if not path.exists():
            continue
        scan = read_scan_csv(path)
        per_method = {}
        for method in METHOD_NAMES:
            result = estimate_spacing(scan.y, scan.step, method)
            per_method[method] = {
                "spacing_mm": result.spacing,
                "confidence": result.confidence,
                "n_peaks": result.n_peaks,
                "valid": result.valid,
            }
        output[stem] = {
            "path": str(path),
            "expected_spacing_mm": truth_mm,
            "n_samples": int(scan.x.size),
            "step": float(scan.step),
            "methods": per_method,
        }
    return output


def _image_audit(path: Path) -> dict[str, object]:
    with Image.open(path) as image:
        array = np.asarray(image.convert("L"), dtype=float)
    height = array.shape[0]
    band_height = max(1, int(round(height * 0.35)))
    top = (height - band_height) // 2
    bottom = top + band_height
    profile = array[top:bottom].mean(axis=0)
    per_method = {}
    for method in METHOD_NAMES:
        result = estimate_spacing(profile, 1.0, method)
        per_method[method] = {
            "spacing_px": result.spacing_px,
            "confidence": result.confidence,
            "n_peaks": result.n_peaks,
            "valid": result.valid,
        }
    return {
        "path": str(path),
        "band_rows": [top, bottom],
        "width": int(array.shape[1]),
        "methods": per_method,
        "unit": "px",
        "warning": "没有 mm/px，不能换算成毫米，也不能用于定量精度声明",
    }


def _write_predictions(path: Path, test, predictions: dict[str, np.ndarray]) -> None:
    columns = ["index", "group", "truth_fringe_spacing_m", "dx_m"]
    for method in METHOD_NAMES:
        columns.append(f"{method}_pred_m")
        columns.append(f"{method}_error_m")
    with path.open("w", encoding="utf-8", newline="") as handle:
        writer = csv.writer(handle)
        writer.writerow(columns)
        for index in range(len(test.profiles)):
            row = [
                index,
                int(test.group_ids[index]),
                f"{test.fringe_spacing_m[index]:.9f}",
                f"{test.dx_m[index]:.9f}",
            ]
            for method in METHOD_NAMES:
                value = predictions[method][index]
                row.append(f"{value:.9f}" if np.isfinite(value) else "")
                row.append(
                    f"{value - test.fringe_spacing_m[index]:.9f}" if np.isfinite(value) else ""
                )
            writer.writerow(row)


def _plot_metrics(path: Path, reports) -> None:
    labels = [report.method for report in reports]
    mae = [report.mae * 1000.0 for report in reports]
    within = [report.within_5pct * 100.0 for report in reports]
    figure, (ax_mae, ax_within) = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    ax_mae.bar(labels, mae, color="#1c7ed6")
    ax_mae.set_ylabel("MAE / mm")
    ax_mae.set_title("test set MAE")
    ax_mae.grid(axis="y", alpha=0.2)

    ax_within.bar(labels, within, color="#2f9e44")
    ax_within.set_ylabel("% within 5%")
    ax_within.set_ylim(0, 105)
    ax_within.set_title("test set hit rate")
    ax_within.grid(axis="y", alpha=0.2)
    figure.savefig(path, dpi=150)
    plt.close(figure)


def _plot_scatter(path: Path, truth: np.ndarray, predictions: dict[str, np.ndarray]) -> None:
    figure, axes = plt.subplots(1, 3, figsize=(12, 4), constrained_layout=True)
    for ax, method in zip(axes, METHOD_NAMES, strict=True):
        values = predictions[method]
        mask = np.isfinite(values)
        ax.scatter(truth[mask] * 1000.0, values[mask] * 1000.0, s=8, alpha=0.5)
        low = float(np.nanmin(truth)) * 1000.0
        high = float(np.nanmax(truth)) * 1000.0
        ax.plot([low, high], [low, high], color="#d9480f", linewidth=1.0)
        ax.set_xlabel("truth / mm")
        ax.set_ylabel("prediction / mm")
        ax.set_title(method)
        ax.grid(alpha=0.2)
    figure.savefig(path, dpi=150)
    plt.close(figure)


def _plot_examples(path: Path, dataset) -> None:
    test = dataset.subset("test")
    indices = np.linspace(0, len(test.profiles) - 1, 6, dtype=int)
    figure, axes = plt.subplots(2, 3, figsize=(12, 6), constrained_layout=True)
    for ax, index in zip(axes.ravel(), indices, strict=True):
        profile = test.profiles[index]
        ax.plot(np.arange(profile.size), profile, color="#495057", linewidth=0.8)
        ax.set_title(
            f"Δy={test.fringe_spacing_m[index] * 1000:.2f} mm, "
            f"d={test.slit_spacing_m[index] * 1000:.2f} mm",
            fontsize=9,
        )
        ax.grid(alpha=0.2)
    figure.savefig(path, dpi=150)
    plt.close(figure)


if __name__ == "__main__":
    raise SystemExit(main())
