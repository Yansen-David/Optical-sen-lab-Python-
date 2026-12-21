"""analysis.inference 的测试：剖面/图片推理入口、CNN 回退与保护。"""

import numpy as np
import pytest

from optical_lab.analysis.inference import (
    analyze_image,
    analyze_profile,
    find_checkpoint,
    prepare_image_profile,
)


def _cosine_fringes(
    length: int = 512, spacing_px: float = 40.0, seed: int = 3, noise: float = 0.02
) -> np.ndarray:
    rng = np.random.default_rng(seed)
    x = np.arange(length)
    carrier = 0.5 + 0.5 * np.cos(2 * np.pi * x / spacing_px)
    envelope = 0.6 + 0.4 * np.cos(np.pi * (x - length / 2) / length)
    return carrier * envelope + noise * rng.standard_normal(length)


def test_prepare_image_profile_flat_image() -> None:
    profile = prepare_image_profile(np.ones((80, 200)))
    assert profile.shape == (200,)
    assert np.allclose(profile, 1.0)


def test_prepare_image_profile_band_matches_source() -> None:
    source = _cosine_fringes(512, 40.0, seed=1)
    image = np.zeros((300, 512))
    image[120:180, :] = source
    profile = prepare_image_profile(image, band_ratio=0.2)
    assert profile.shape == (512,)
    assert np.allclose(profile, source)


def test_analyze_profile_autocorrelation() -> None:
    result = analyze_profile(_cosine_fringes(512, 40.0, seed=3), use_cnn=False)
    assert result.valid
    assert result.method == "autocorrelation"
    assert result.spacing_px == pytest.approx(40.0, rel=0.05)


def test_analyze_profile_dx_convert() -> None:
    result = analyze_profile(_cosine_fringes(512, 40.0, seed=3), dx_m=5e-5, use_cnn=False)
    assert result.spacing_m == pytest.approx(40.0 * 5e-5, rel=0.05)


def test_analyze_profile_no_dx_note() -> None:
    result = analyze_profile(_cosine_fringes(512, 40.0, seed=3), use_cnn=False)
    assert result.spacing_m is None
    assert "标定" in result.note


def test_analyze_profile_peaks() -> None:
    result = analyze_profile(_cosine_fringes(512, 40.0, seed=3), use_cnn=False)
    assert result.n_peaks >= 5
    assert all(isinstance(p, int) for p in result.peak_positions)
    gaps = np.diff(result.peak_positions)
    assert float(np.median(gaps)) == pytest.approx(40.0, rel=0.1)


def test_analyze_profile_cnn_path(monkeypatch) -> None:
    pytest.importorskip("torch")
    import optical_lab.analysis.cnn as cnn_mod

    monkeypatch.setattr(cnn_mod, "predict", lambda model, dataset, **kw: np.array([40.0]))
    result = analyze_profile(_cosine_fringes(512, 40.0, seed=3), model=object())
    assert result.valid
    assert result.method == "cnn"
    assert result.spacing_px == pytest.approx(40.0)


def test_analyze_profile_cnn_bad_output_falls_back(monkeypatch) -> None:
    pytest.importorskip("torch")
    import optical_lab.analysis.cnn as cnn_mod

    monkeypatch.setattr(cnn_mod, "predict", lambda model, dataset, **kw: np.array([0.0]))
    result = analyze_profile(_cosine_fringes(512, 40.0, seed=3), model=object())
    assert result.method == "autocorrelation"
    assert "CNN 输出不合理" in result.note
    assert result.valid


def test_analyze_profile_missing_model_falls_back() -> None:
    result = analyze_profile(
        _cosine_fringes(512, 40.0, seed=3),
        model_path="C:/nonexistent/nowhere/cnn_model.pt",
    )
    assert result.method == "autocorrelation"
    assert "找不到模型文件" in result.note
    assert result.valid


def test_analyze_image_rgb_matches_gray() -> None:
    gray = _cosine_fringes(200, 25.0, seed=5).reshape(1, 200)
    gray_image = np.repeat(gray, 60, axis=0)
    rgb_image = np.stack([gray_image] * 3, axis=-1)
    profile_gray, result_gray = analyze_image(gray_image, use_cnn=False)
    profile_rgb, result_rgb = analyze_image(rgb_image, use_cnn=False)
    assert np.allclose(profile_gray, profile_rgb)
    assert result_gray.spacing_px == pytest.approx(result_rgb.spacing_px)


def test_analyze_profile_too_short_raises() -> None:
    with pytest.raises(ValueError, match="剖面太短"):
        analyze_profile(np.ones(8), use_cnn=False)


def test_analyze_profile_flat_is_invalid() -> None:
    result = analyze_profile(np.ones(512), use_cnn=False)
    assert not result.valid
    assert result.n_peaks == 0


def _single_bump(length: int = 512) -> np.ndarray:
    x = np.arange(length)
    return np.exp(-((x - length / 2) ** 2) / (2 * 12.0**2))


def test_analyze_profile_rejects_nonperiodic() -> None:
    """单缝/圆孔剖面：CNN 连机会都不给，直接判不可测。"""
    result = analyze_profile(_single_bump(), model=object())
    assert not result.valid
    assert result.method == "none"
    assert result.spacing_m is None
    assert "没有周期性条纹" in result.note


def test_analyze_profile_cnn_disagreement_falls_back(monkeypatch) -> None:
    """CNN 与峰位差超过 50% 时退回传统方法并注明原因。"""
    pytest.importorskip("torch")
    import optical_lab.analysis.cnn as cnn_mod

    monkeypatch.setattr(cnn_mod, "predict", lambda model, dataset, **kw: np.array([10.0]))
    result = analyze_profile(_cosine_fringes(512, 40.0, seed=3), model=object())
    assert result.valid
    assert result.method == "peaks"
    assert result.spacing_px == pytest.approx(40.0, rel=0.15)
    assert "相差过大" in result.note


def test_find_checkpoint_env_var(monkeypatch, tmp_path) -> None:
    data_root = tmp_path / "data"
    model = data_root / "audit" / "cnn" / "cnn_model.pt"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"x")
    monkeypatch.setenv("OPTILAB_DATA", str(data_root))
    assert find_checkpoint() == model


def test_find_checkpoint_defaults_to_desktop_folder(monkeypatch, tmp_path) -> None:
    """OPTILAB_DATA 没设置时，自动去「家目录/Desktop/OptiLab_Data」找。"""
    model = tmp_path / "Desktop" / "OptiLab_Data" / "audit" / "cnn" / "cnn_model.pt"
    model.parent.mkdir(parents=True)
    model.write_bytes(b"x")
    monkeypatch.delenv("OPTILAB_DATA", raising=False)
    monkeypatch.setattr("pathlib.Path.home", classmethod(lambda cls: tmp_path))
    assert find_checkpoint() == model


def test_find_checkpoint_returns_none_when_missing(monkeypatch, tmp_path) -> None:
    monkeypatch.delenv("OPTILAB_DATA", raising=False)
    monkeypatch.setattr("pathlib.Path.home", classmethod(lambda cls: tmp_path / "empty"))
    assert find_checkpoint() is None
