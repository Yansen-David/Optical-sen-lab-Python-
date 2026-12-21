"""第 5 步：训练 1D CNN 并和传统基线对比。

用法（项目根目录、项目 venv）：

    python tools/run_cnn.py [--epochs 60] [--device cpu]

只在 ``double_slit.npz`` 的 train/val/test 上工作；**不碰封存测试集**
``sealed_test.npz``（那份只在最终冻结评估时由专门脚本打开）。
"""

from __future__ import annotations

import argparse
import json
from datetime import datetime, timezone
from pathlib import Path

import matplotlib

matplotlib.use("Agg")

import matplotlib.pyplot as plt
import numpy as np

from optical_lab.analysis.baseline import evaluate_dataset
from optical_lab.analysis.cnn import (
    CnnConfig,
    predict,
    report,
    save_checkpoint,
    train_cnn,
)
from optical_lab.analysis.dataset import load_dataset
from optical_lab.analysis.io import default_data_root

DEFAULT_DATA_ROOT = default_data_root()

plt.rcParams["font.sans-serif"] = ["Microsoft YaHei", "SimHei", "DejaVu Sans"]
plt.rcParams["axes.unicode_minus"] = False


def _plot_history(path: Path, history: dict[str, list[float]]) -> None:
    epochs = range(1, len(history["train_loss"]) + 1)
    plt.figure(figsize=(7.2, 4.0))
    plt.plot(epochs, history["train_loss"], label="train loss")
    plt.plot(epochs, history["val_loss"], label="val loss")
    plt.xlabel("epoch")
    plt.ylabel("MSE(heatmap)")
    plt.title("CNN 训练曲线")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


def _plot_scatter(
    path: Path,
    truth_m: np.ndarray,
    pred_m: np.ndarray,
    report_dict: dict,
) -> None:
    truth_mm = truth_m * 1e3
    pred_mm = pred_m * 1e3
    plt.figure(figsize=(7.2, 5.6))
    plt.scatter(truth_mm, pred_mm, s=14, alpha=0.5)
    limits = [min(truth_mm.min(), pred_mm.min()), max(truth_mm.max(), pred_mm.max())]
    plt.plot(limits, limits, "r--", lw=1.2, label="y = x")
    plt.xlabel("真值 Δy (mm)")
    plt.ylabel("CNN 预测 Δy (mm)")
    plt.title(f"CNN 预测 vs 真值（{report_dict['split']}，MAPE {report_dict['mape_pct']:.2f}%）")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(path, dpi=150)
    plt.close()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="训练条纹间距 CNN 并与基线对比")
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument("--out", type=Path, default=None)
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--device", type=str, default="cpu")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args(argv)

    data_root: Path = args.data_root
    out_dir = args.out or (data_root / "audit" / "cnn")
    out_dir.mkdir(parents=True, exist_ok=True)

    dataset = load_dataset(data_root / "synthetic" / "double_slit.npz")
    train = dataset.subset("train")
    val = dataset.subset("val")
    test = dataset.subset("test")

    default_config = CnnConfig()
    config = CnnConfig(
        epochs=args.epochs if args.epochs else default_config.epochs,
        seed=args.seed,
    )
    model, history, best_val = train_cnn(train, val, config, device=args.device)

    cnn_val = report(model, dataset, split="val", device=args.device)
    cnn_test = report(model, dataset, split="test", device=args.device)
    baselines_test = evaluate_dataset(dataset, split="test")

    checkpoint = save_checkpoint(
        out_dir / "cnn_model.pt",
        model,
        config,
        history,
        meta={
            "created_at": datetime.now(timezone.utc).isoformat(),
            "train_samples": len(train.profiles),
            "val_samples": len(val.profiles),
            "test_samples": len(test.profiles),
            "sealed_test": "untouched",
            "best_val_loss": best_val,
        },
    )

    test_pred = predict(model, test, device=args.device)
    metrics = {
        "config": config.to_dict(),
        "best_val_loss": best_val,
        "epochs_run": len(history["train_loss"]),
        "cnn": {
            "val": cnn_val.to_dict(),
            "test": cnn_test.to_dict(),
        },
        "baselines_test": [item.to_dict() for item in baselines_test],
        "model_file": str(checkpoint),
        "sealed_test": "untouched",
    }
    (out_dir / "cnn_metrics.json").write_text(
        json.dumps(metrics, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    _plot_history(out_dir / "cnn_history.png", history)
    _plot_scatter(out_dir / "cnn_scatter.png", test.fringe_spacing_m, test_pred, cnn_test.to_dict())

    print("=== CNN vs 基线（开发 test，900 条） ===")
    rows = [("cnn", cnn_test)]
    rows += [(item.method, item) for item in baselines_test]
    for method, item in rows:
        print(
            f"{method:<14} MAE {item.mae * 1e3:.4f} mm  "
            f"MAPE {item.mape_pct:6.2f}%  "
            f"within5 {item.within_5pct * 100:5.2f}%  n={item.n}"
        )
    print(f"val: MAE {cnn_val.mae * 1e3:.4f} mm  MAPE {cnn_val.mape_pct:.2f}%")
    print(f"checkpoint: {checkpoint}")
    print("sealed_test.npz 未打开。")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
