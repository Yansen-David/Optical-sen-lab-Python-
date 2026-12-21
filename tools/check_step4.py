"""第 4 步验收检查：不看“写死的报告”，而是重新算一遍。

用法（项目根目录，使用项目 venv）：

    python tools/check_step4.py --open

输出：

- 控制台：逐项 PASS / WARN / FAIL；
- ``<data-root>/audit/step4_verification.html``：可读报告；
- ``<data-root>/audit/step4_verification.json``：机器可读结果；
- ``<data-root>/audit/step4_verification.png``：本次检查的曲线图。

这个脚本故意不复用 ``baseline_metrics.json``：
它从 npz / CSV / TIF 重新计算，避免“报告文件过期”造成假通过。
"""

from __future__ import annotations

import argparse
import html
import importlib.util
import json
import os
import sys
from dataclasses import asdict, dataclass
from datetime import datetime
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
from PIL import Image

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from optical_lab.analysis.baseline import (  # noqa: E402
    METHOD_NAMES,
    MethodReport,
    estimate_spacing,
    evaluate_dataset,
)
from optical_lab.analysis.dataset import load_dataset  # noqa: E402
from optical_lab.analysis.io import read_scan_csv  # noqa: E402

DATA_ROOT = Path(os.environ.get("OPTILAB_DATA", r"<DATA_ROOT>"))
DATASET_PATH = DATA_ROOT / "synthetic" / "double_slit.npz"
SCANS = DATA_ROOT / "calibrated_scans"
IMAGE_PATH = DATA_ROOT / "real_images" / "kmphysics" / "double slit.tif"
OUT_DIR = DATA_ROOT / "audit"

BAND_FRACTION = 0.35


@dataclass(frozen=True, slots=True)
class Check:
    """一项检查结果。"""

    name: str
    status: str  # PASS / WARN / FAIL / INFO
    detail: str


def _status(ok: bool, *, warn: bool = False) -> str:
    if ok:
        return "PASS"
    return "WARN" if warn else "FAIL"


def _add(checks: list[Check], name: str, status: str, detail: str) -> None:
    checks.append(Check(name=name, status=status, detail=detail))


def check_dataset(path: Path) -> tuple[list[Check], object | None]:
    """检查 npz 的结构、切分和标签。"""
    checks: list[Check] = []
    if not path.exists():
        _add(checks, "合成数据文件", "FAIL", f"找不到 {path}")
        return checks, None

    dataset = load_dataset(path)
    summary = dataset.summary()
    counts = summary["samples_per_split"]

    _add(
        checks,
        "合成数据文件",
        "PASS",
        f"{path.name}，{summary['samples']} 条，{summary['samples_per_profile']} 点/条",
    )
    expected_counts = {"train": 4200, "val": 900, "test": 900}
    _add(
        checks,
        "切分数量",
        _status(counts == expected_counts),
        f"train/val/test = {counts['train']}/{counts['val']}/{counts['test']}（期望 4200/900/900）",
    )

    groups = np.unique(dataset.group_ids)
    _add(
        checks,
        "参数组总数",
        _status(groups.size == 600),
        f"{groups.size} 组（期望 600）",
    )

    # 同一个参数组只能出现在一个 split 里。
    split_by_group: dict[int, set[str]] = {}
    for group, split in zip(dataset.group_ids, dataset.split, strict=True):
        split_by_group.setdefault(int(group), set()).add(str(split))
    leaked = {group: sorted(splits) for group, splits in split_by_group.items() if len(splits) > 1}
    _add(
        checks,
        "切分无泄漏",
        _status(not leaked),
        "没有参数组跨 split" if not leaked else f"{len(leaked)} 个参数组跨 split",
    )

    profiles = np.asarray(dataset.profiles)
    _add(
        checks,
        "波形形状",
        _status(profiles.shape == (6000, 512)),
        f"{profiles.shape[0]} 条 × {profiles.shape[1]} 点（期望 6000 × 512）",
    )

    finite_profile = bool(np.all(np.isfinite(profiles)))
    finite_labels = bool(np.all(np.isfinite(dataset.labels)))
    _add(
        checks,
        "数值有限",
        _status(finite_profile and finite_labels),
        "波形和标签都是有限值" if finite_profile and finite_labels else "存在 NaN/Inf",
    )

    fringe = dataset.fringe_spacing_m
    _add(
        checks,
        "条纹间距标签",
        _status(float(fringe.min()) > 0 and float(fringe.max()) < 0.02),
        f"{fringe.min() * 1e3:.3f}–{fringe.max() * 1e3:.3f} mm（期望 0.1–20 mm）",
    )

    # 标签必须满足 Δy = λL/d，而不只是“落在合理范围”。
    expected_fringe = dataset.wavelength_m * dataset.screen_distance_m / dataset.slit_spacing_m
    relation_error = float(np.max(np.abs(expected_fringe - fringe) / np.maximum(fringe, 1e-15)))
    _add(
        checks,
        "条纹间距物理一致",
        _status(relation_error < 1e-9),
        f"Δy=λL/d 最大相对误差 {relation_error:.2e}",
    )

    ok = (
        counts == expected_counts
        and groups.size == 600
        and not leaked
        and profiles.shape == (6000, 512)
        and finite_profile
        and finite_labels
        and relation_error < 1e-9
    )
    _add(
        checks,
        "数据集总判定",
        _status(ok),
        "结构、切分、标签都符合第 4 步约定" if ok else "至少有一项不符合",
    )
    return checks, dataset


def check_baseline(dataset: object) -> tuple[list[Check], dict[str, MethodReport]]:
    """重新跑三个基线，不读取旧 JSON。"""
    checks: list[Check] = []
    reports = evaluate_dataset(dataset, split="test")
    by_method = {report.method: report for report in reports}

    for report in reports:
        _add(
            checks,
            f"测试集 {report.method}",
            "PASS" if report.failed == 0 else "FAIL",
            f"n={report.n}，失败 {report.failed}",
        )

    gates = {
        "autocorrelation": (0.0001, 2.0, 0.95),
        "fft": (0.0001, 3.0, 0.95),
    }
    for method, (max_mae, max_mape, min_within5) in gates.items():
        report = by_method.get(method)
        if report is None:
            _add(checks, f"门槛 {method}", "FAIL", "没有生成报告")
            continue
        ok = (
            report.mae <= max_mae
            and report.mape_pct <= max_mape
            and report.within_5pct >= min_within5
        )
        _add(
            checks,
            f"门槛 {method}",
            _status(ok),
            (
                f"MAE={report.mae * 1e3:.3f} mm，MAPE={report.mape_pct:.2f}%，"
                f"5%内={report.within_5pct:.1%}（要求 MAE≤{max_mae * 1e3:.2f} mm，"
                f"MAPE≤{max_mape:.1f}%，5%内≥{min_within5:.0%}）"
            ),
        )

    peaks = by_method.get("peaks")
    if peaks is not None:
        _add(
            checks,
            "参考 peaks",
            "INFO",
            (
                f"MAE={peaks.mae * 1e3:.3f} mm，MAPE={peaks.mape_pct:.2f}%，"
                f"5%内={peaks.within_5pct:.1%}；只做对照，不作为门槛"
            ),
        )
    _add(
        checks,
        "FFT 方法学",
        "INFO",
        "div=16 参考 test 选择，1.76% 只能算开发测试；主基线看 autocorrelation 的 1.23%",
    )
    return checks, by_method


def check_external_scans() -> tuple[list[Check], dict[str, object]]:
    """检查真实扫描，只做一致性验证，不参与训练。"""
    checks: list[Check] = []
    output: dict[str, object] = {}
    expected = {"14slit": 0.900, "18slit": 0.700}

    for stem, truth_mm in expected.items():
        path = SCANS / f"{stem}.csv"
        if not path.exists():
            _add(checks, f"真实扫描 {stem}", "WARN", f"找不到 {path}")
            continue
        scan = read_scan_csv(path)
        methods: dict[str, object] = {}
        errors: list[float] = []
        for method in METHOD_NAMES:
            result = estimate_spacing(scan.y, scan.step, method)
            error = abs(result.spacing - truth_mm) / truth_mm
            errors.append(error)
            methods[method] = {
                "spacing_mm": float(result.spacing),
                "relative_error": float(error),
                "valid": bool(result.valid),
            }
        best = min(errors)
        status = _status(best <= 0.03, warn=best <= 0.06)
        _add(
            checks,
            f"真实扫描 {stem}",
            status,
            (
                f"期望（推断）{truth_mm:.3f} mm；"
                + "，".join(f"{name}={methods[name]['spacing_mm']:.4f} mm" for name in METHOD_NAMES)
                + f"；最佳相对误差 {best:.2%}"
            ),
        )
        output[stem] = {
            "path": str(path),
            "expected_mm": truth_mm,
            "n_samples": int(scan.x.size),
            "step_mm": float(scan.step),
            "methods": methods,
        }
    return checks, output


def check_real_image() -> tuple[list[Check], dict[str, object] | None]:
    """检查真实图片；没有 mm/px 时只报告像素。"""
    checks: list[Check] = []
    if not IMAGE_PATH.exists():
        _add(checks, "真实图片", "WARN", f"找不到 {IMAGE_PATH}")
        return checks, None

    image = np.asarray(Image.open(IMAGE_PATH).convert("L"), dtype=float)
    height, width = image.shape
    band_height = max(1, int(round(height * BAND_FRACTION)))
    top = (height - band_height) // 2
    profile = image[top : top + band_height, :].mean(axis=0)

    methods: dict[str, object] = {}
    spacings: list[float] = []
    for method in METHOD_NAMES:
        result = estimate_spacing(profile, 1.0, method)
        methods[method] = {
            "spacing_px": float(result.spacing_px),
            "valid": bool(result.valid),
        }
        if result.valid:
            spacings.append(float(result.spacing_px))

    if not spacings:
        _add(checks, "真实图片", "FAIL", "三个方法都没有给出有效间距")
        return checks, None

    spread = max(spacings) - min(spacings)
    ok = min(spacings) > 40 and max(spacings) < 60 and spread <= 4.0
    _add(
        checks,
        "真实图片",
        _status(ok, warn=not ok),
        (
            f"{width}×{height}；取中间 {BAND_FRACTION:.0%} 带；"
            + "，".join(f"{name}={methods[name]['spacing_px']:.2f} px" for name in METHOD_NAMES)
            + f"；极差 {spread:.2f} px；没有 mm/px，不能换算毫米"
        ),
    )
    _add(
        checks,
        "图片标定边界",
        "INFO",
        "这张图只能证明检测鲁棒性，不能用于毫米级精度声明",
    )
    return checks, {
        "path": str(IMAGE_PATH),
        "width": width,
        "height": height,
        "band_rows": [top, top + band_height],
        "methods": methods,
        "unit": "px",
        "calibrated": False,
    }


def check_environment() -> list[Check]:
    checks: list[Check] = []
    torch_spec = importlib.util.find_spec("torch")
    _add(
        checks,
        "第 5 步边界",
        "PASS" if torch_spec is None else "WARN",
        "未安装 PyTorch，CNN 未开始" if torch_spec is None else "检测到 PyTorch，可能已进入第 5 步",
    )

    required_docs = [
        ROOT / "docs" / "04-条纹分析任务定义.md",
        ROOT / "README.md",
    ]
    missing = [path for path in required_docs if not path.exists()]
    _add(
        checks,
        "文档",
        "PASS" if not missing else "WARN",
        "任务定义和 README 都在" if not missing else f"缺少 {len(missing)} 个文档",
    )
    return checks


def make_chart(reports: list[MethodReport], path: Path) -> None:
    names = [report.method for report in reports]
    mae_mm = [report.mae * 1e3 for report in reports]
    within5 = [report.within_5pct * 100 for report in reports]

    figure, axes = plt.subplots(1, 2, figsize=(10, 4), constrained_layout=True)
    axes[0].bar(names, mae_mm, color="#2f6fdb")
    axes[0].set_title("test MAE (mm)")
    axes[0].set_ylabel("mm")
    axes[0].grid(axis="y", alpha=0.25)

    axes[1].bar(names, within5, color="#2f9e63")
    axes[1].set_title("test within 5% (%)")
    axes[1].set_ylim(0, 100)
    axes[1].grid(axis="y", alpha=0.25)

    figure.savefig(path, dpi=160)
    plt.close(figure)


def build_html(
    checks: list[Check],
    reports: list[MethodReport],
    external: dict[str, object],
    image: dict[str, object] | None,
    chart_name: str,
    generated_at: str,
) -> str:
    order = {"FAIL": 0, "WARN": 1, "PASS": 2, "INFO": 3}
    sorted_checks = sorted(checks, key=lambda item: order.get(item.status, 9))
    fail = sum(item.status == "FAIL" for item in checks)
    warn = sum(item.status == "WARN" for item in checks)
    overall = "FAIL" if fail else ("WARN" if warn else "PASS")
    overall_text = {
        "PASS": "通过：核心指标全部达标",
        "WARN": "基本通过，但有警告项需要看",
        "FAIL": "未通过：有硬性检查失败",
    }[overall]

    def badge(status: str) -> str:
        return f'<span class="badge {status.lower()}">{status}</span>'

    rows = "\n".join(
        f"<tr><td>{html.escape(item.name)}</td><td>{badge(item.status)}</td>"
        f"<td>{html.escape(item.detail)}</td></tr>"
        for item in sorted_checks
    )

    metric_rows = "\n".join(
        f"<tr><td>{html.escape(report.method)}</td>"
        f"<td>{report.mae * 1e3:.4f}</td>"
        f"<td>{report.mape_pct:.3f}%</td>"
        f"<td>{report.within_1pct:.1%}</td>"
        f"<td>{report.within_5pct:.1%}</td></tr>"
        for report in reports
    )

    external_rows = ""
    for stem, item in external.items():
        methods = item["methods"]
        external_rows += (
            f"<tr><td>{html.escape(stem)}</td>"
            f"<td>{item['expected_mm']:.3f}</td>"
            f"<td>{methods['peaks']['spacing_mm']:.4f}</td>"
            f"<td>{methods['autocorrelation']['spacing_mm']:.4f}</td>"
            f"<td>{methods['fft']['spacing_mm']:.4f}</td></tr>"
        )

    image_html = ""
    if image:
        image_html = (
            "<p><strong>真实图片：</strong>"
            f"{image['width']}×{image['height']}，band rows {image['band_rows'][0]}:"
            f"{image['band_rows'][1]}。"
            "没有 mm/px，下面只报像素：</p><ul>"
            + "".join(
                f"<li>{html.escape(name)}：{data['spacing_px']:.2f} px</li>"
                for name, data in image["methods"].items()
            )
            + "</ul>"
        )

    return f"""<!doctype html>
<html lang="zh-CN">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1">
<title>OptiLab 第 4 步验收报告</title>
<style>
  body {{ font-family: "Microsoft YaHei", "Segoe UI", sans-serif; margin: 0; background: #f4f6fb; color: #1c2533; }}
  main {{ max-width: 1080px; margin: 0 auto; padding: 28px 22px 60px; }}
  h1 {{ font-size: 28px; margin: 0 0 6px; }}
  h2 {{ font-size: 20px; margin-top: 30px; border-left: 4px solid #2f6fdb; padding-left: 10px; }}
  .sub {{ color: #5b6778; margin-bottom: 18px; }}
  .verdict {{ background: white; border-radius: 12px; padding: 18px 22px; box-shadow: 0 6px 24px rgba(20,40,80,.08); }}
  .verdict strong {{ font-size: 22px; }}
  .badge {{ display: inline-block; min-width: 48px; text-align: center; border-radius: 999px; padding: 2px 8px; font-size: 12px; font-weight: 700; }}
  .badge.pass {{ background: #dff6e8; color: #116b3a; }}
  .badge.warn {{ background: #fff3cd; color: #7a5a00; }}
  .badge.fail {{ background: #fde2e2; color: #8d1b1b; }}
  .badge.info {{ background: #e5edf9; color: #2b4f86; }}
  table {{ width: 100%; border-collapse: collapse; background: white; border-radius: 10px; overflow: hidden; box-shadow: 0 4px 16px rgba(20,40,80,.06); }}
  th, td {{ padding: 10px 12px; border-bottom: 1px solid #e8edf5; text-align: left; vertical-align: top; }}
  th {{ background: #eef3fb; font-weight: 600; }}
  tr:last-child td {{ border-bottom: none; }}
  code, pre {{ background: #eef1f7; border-radius: 6px; padding: 2px 5px; }}
  .note {{ background: #fffaf0; border: 1px solid #f1dfb5; border-radius: 10px; padding: 14px 16px; }}
  .chart {{ width: 100%; max-width: 900px; display: block; margin: 12px auto; border-radius: 10px; background: white; }}
  .small {{ color: #5b6778; font-size: 13px; }}
</style>
</head>
<body>
<main>
  <h1>OptiLab · 第 4 步验收报告</h1>
  <p class="sub">生成时间：{html.escape(generated_at)} · 本报告由 <code>tools/check_step4.py</code> 重新计算，不读取旧指标文件</p>

  <div class="verdict">
    <p><strong>{overall_text}</strong> {badge(overall)}</p>
    <p>FAIL {fail} 项 · WARN {warn} 项 · 总检查 {len(checks)} 项</p>
    <p class="small">核心门槛是 autocorrelation 和 fft；peaks 只做参考。真实图片没有标定，只报像素。</p>
  </div>

  <h2>逐项检查</h2>
  <table>
    <thead><tr><th>检查</th><th>结果</th><th>说明</th></tr></thead>
    <tbody>{rows}</tbody>
  </table>

  <h2>合成 test split 指标（900 条）</h2>
  <table>
    <thead><tr><th>方法</th><th>MAE / mm</th><th>MAPE</th><th>1% 内</th><th>5% 内</th></tr></thead>
    <tbody>{metric_rows}</tbody>
  </table>
  <img class="chart" src="{html.escape(chart_name)}" alt="baseline metrics chart">

  <h2>真实扫描（只做一致性检查）</h2>
  <table>
    <thead><tr><th>数据</th><th>期望（推断）/ mm</th><th>peaks</th><th>autocorrelation</th><th>fft</th></tr></thead>
    <tbody>{external_rows}</tbody>
  </table>
  <p class="note">0.9 / 0.7 mm 是从文件名和峰距比例推断的，不是 Zenodo 官方标签；这里只能说明“算法和推断值一致”，不能当成正式 ground truth。</p>

  <h2>真实图片</h2>
  {image_html}

  <h2>这是什么，不是什么</h2>
  <ul>
    <li><strong>是：</strong>从 1D 亮度剖面估计条纹间距的传统基线；合成数据按参数组切分，真实数据不参与训练。</li>
    <li><strong>不是：</strong>不是训练好的 AI；不是“看照片直接给毫米”；不是通用光学设计软件。</li>
    <li>如果这里显示 FAIL，先看“说明”列；如果只是 peaks 或图片标定警告，核心门槛仍可能通过。</li>
  </ul>

  <h2>还有哪些没有验证</h2>
  <ul>
    <li>这个脚本验证数据和基线，不替代完整 pytest；代码测试请在项目根运行 <code>python -m pytest -p no:cacheprovider -q</code>。</li>
    <li>GUI 的反射/双缝界面不在本报告范围内。</li>
    <li>第 5 步 CNN 尚未开始；本报告不会安装 PyTorch，也不会训练模型。</li>
  </ul>
</main>
</body>
</html>
"""


def main(argv: list[str] | None = None) -> int:
    global DATASET_PATH, SCANS, IMAGE_PATH, OUT_DIR, DATA_ROOT
    parser = argparse.ArgumentParser(description="第 4 步验收检查")
    parser.add_argument("--data-root", type=Path, default=DATA_ROOT)
    parser.add_argument("--open", action="store_true", help="生成后用浏览器打开 HTML")
    args = parser.parse_args(argv)

    DATA_ROOT = args.data_root
    DATASET_PATH = DATA_ROOT / "synthetic" / "double_slit.npz"
    SCANS = DATA_ROOT / "calibrated_scans"
    IMAGE_PATH = DATA_ROOT / "real_images" / "kmphysics" / "double slit.tif"
    OUT_DIR = DATA_ROOT / "audit"

    checks: list[Check] = []
    dataset_checks, dataset = check_dataset(DATASET_PATH)
    checks.extend(dataset_checks)

    reports: list[MethodReport] = []
    if dataset is not None:
        baseline_checks, by_method = check_baseline(dataset)
        checks.extend(baseline_checks)
        reports = list(by_method.values())

    scan_checks, external = check_external_scans()
    checks.extend(scan_checks)
    image_checks, image = check_real_image()
    checks.extend(image_checks)
    checks.extend(check_environment())

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    chart_name = "step4_verification.png"
    if reports:
        make_chart(reports, OUT_DIR / chart_name)

    generated_at = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    html_text = build_html(checks, reports, external, image, chart_name, generated_at)
    html_path = OUT_DIR / "step4_verification.html"
    html_path.write_text(html_text, encoding="utf-8")

    payload = {
        "generated_at": generated_at,
        "overall": (
            "FAIL"
            if any(item.status == "FAIL" for item in checks)
            else ("WARN" if any(item.status == "WARN" for item in checks) else "PASS")
        ),
        "checks": [asdict(item) for item in checks],
        "test": [asdict(report) for report in reports],
        "external": external,
        "image": image,
    }
    (OUT_DIR / "step4_verification.json").write_text(
        json.dumps(payload, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )

    print("=" * 64)
    print("OptiLab 第 4 步验收检查")
    print("=" * 64)
    for item in checks:
        print(f"[{item.status:4}] {item.name}: {item.detail}")
    print("-" * 64)
    print(f"报告：{html_path}")
    if args.open:
        import webbrowser

        webbrowser.open(html_path.resolve().as_uri())

    return 1 if payload["overall"] == "FAIL" else 0


if __name__ == "__main__":
    raise SystemExit(main())
