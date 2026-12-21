"""合成数据生成与数据集切分测试。"""

from __future__ import annotations

import numpy as np
import pytest

from optical_lab.analysis.dataset import decode_dataset, encode_dataset
from optical_lab.analysis.synthetic import (
    SyntheticParams,
    generate_dataset,
    make_profile,
    sample_params,
)


def _params() -> SyntheticParams:
    return SyntheticParams(
        wavelength_m=532e-9,
        slit_spacing_m=0.5e-3,
        screen_distance_m=0.8,
        screen_width_m=0.02,
        slit_width_m=0.05e-3,
        samples=256,
    )


def test_physical_labels_are_consistent() -> None:
    params = _params()
    expected = params.wavelength_m * params.screen_distance_m / params.slit_spacing_m
    assert params.fringe_spacing_m == pytest.approx(expected)
    assert params.n_fringes == pytest.approx(params.screen_width_m / expected)
    assert params.dx_m == pytest.approx(params.screen_width_m / (params.samples - 1))


def test_profile_is_reproducible_and_finite() -> None:
    params = _params()
    first = make_profile(params, np.random.default_rng(11))
    second = make_profile(params, np.random.default_rng(11))
    assert first.shape == (params.samples,)
    assert np.all(np.isfinite(first))
    assert np.array_equal(first, second)


def test_sampled_params_are_resolvable() -> None:
    rng = np.random.default_rng(3)
    for _ in range(20):
        params = sample_params(rng, samples=256)
        assert 3.0 <= params.n_fringes <= 60.0
        assert params.fringe_spacing_px >= 4.0


def test_dataset_splits_by_group() -> None:
    dataset = generate_dataset(groups=12, per_group=2, samples=256, seed=5)
    assert dataset.profiles.shape == (24, 256)
    assert dataset.labels.shape == (24, 4)
    assert dataset.split.tolist().count("train") > 0
    for group in np.unique(dataset.group_ids):
        splits = set(dataset.split[dataset.group_ids == group])
        assert len(splits) == 1, f"参数组 {group} 跨 split: {splits}"


def test_dataset_round_trip() -> None:
    dataset = generate_dataset(groups=6, per_group=1, samples=128, seed=9)
    payload = encode_dataset(dataset)
    loaded = decode_dataset(payload)
    assert np.array_equal(loaded.profiles, dataset.profiles)
    assert np.array_equal(loaded.labels, dataset.labels)
    assert np.array_equal(loaded.group_ids, dataset.group_ids)
    assert np.array_equal(loaded.split, dataset.split)
