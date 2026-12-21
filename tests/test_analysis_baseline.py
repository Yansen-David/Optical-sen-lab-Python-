"""传统基线评估测试。"""

from __future__ import annotations

import numpy as np
import pytest

from optical_lab.analysis.baseline import (
    METHOD_NAMES,
    estimate_spacing,
    evaluate_dataset,
    evaluate_pairs,
)
from optical_lab.analysis.synthetic import generate_dataset


def test_all_baseline_methods_run() -> None:
    dataset = generate_dataset(groups=30, per_group=2, samples=512, seed=21)
    reports = evaluate_dataset(dataset, split="test")
    assert [report.method for report in reports] == list(METHOD_NAMES)
    assert all(report.n > 0 for report in reports)
    assert all(np.isfinite(report.mae) for report in reports)


def test_fft_is_reasonable_on_synthetic_data() -> None:
    dataset = generate_dataset(groups=40, per_group=2, samples=512, seed=22)
    report = evaluate_dataset(dataset, split="test", methods=("fft",))[0]
    median_truth = float(np.median(dataset.subset("test").fringe_spacing_m))
    assert report.mae < 0.1 * median_truth


def test_evaluate_pairs() -> None:
    truth = np.array([0.001, 0.002, 0.01])
    predicted = np.array([0.001, 0.0021, 0.0096])
    report = evaluate_pairs(truth, predicted, method="fft")
    assert report.n == 3
    assert report.mae == pytest.approx(0.0001666667)
    assert report.within_5pct == pytest.approx(1.0)


def test_unknown_method() -> None:
    with pytest.raises(ValueError, match="未知方法"):
        estimate_spacing(np.ones(64), 1.0, "nope")
