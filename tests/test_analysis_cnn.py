"""analysis.cnn 的单元测试。

只在装了 PyTorch 时运行；没装 torch 时整组跳过，不影响其它测试。
"""

from __future__ import annotations

import numpy as np
import pytest

torch = pytest.importorskip("torch")

from optical_lab.analysis.baseline import MethodReport  # noqa: E402
from optical_lab.analysis.cnn import (  # noqa: E402
    CnnConfig,
    FringeCnn,
    autocorrelation,
    load_checkpoint,
    make_features,
    normalize_profile,
    predict,
    report,
    save_checkpoint,
    train_cnn,
)
from optical_lab.analysis.synthetic import generate_dataset  # noqa: E402


def _tiny_dataset():
    return generate_dataset(groups=8, per_group=6, samples=128, seed=7)


def _tiny_model():
    train = _tiny_dataset().subset("train")
    val = _tiny_dataset().subset("val")
    config = CnnConfig(batch_size=16, epochs=6, lr=1e-3, seed=3, patience=6)
    model, history, best_val = train_cnn(train, val, config)
    return model, history, best_val


def test_forward_shape():
    model = FringeCnn(CnnConfig())
    out = model(torch.randn(2, 2, 512))
    assert out.shape == (2, 1, 512)


def test_forward_shape_single_channel():
    model = FringeCnn(CnnConfig(input_channels=1))
    out = model(torch.randn(2, 1, 512))
    assert out.shape == (2, 1, 512)


def test_autocorrelation_peak_at_zero():
    rng = np.random.default_rng(0)
    x = rng.normal(size=(3, 512))
    r = autocorrelation(x)
    assert r.shape == (3, 512)
    assert np.allclose(r[:, 0], 1.0)
    assert np.all(np.abs(r[:, 1:]) <= 1.0 + 1e-5)


def test_make_features_channels():
    dataset = _tiny_dataset()
    single = make_features(dataset, 1)
    double = make_features(dataset, 2)
    assert single.shape == (len(dataset.profiles), 1, 128)
    assert double.shape == (len(dataset.profiles), 2, 128)
    assert np.allclose(np.asarray(double[:, 0, :]), np.asarray(single[:, 0, :]))


def test_normalize_profile():
    x = torch.randn(4, 512) * 2.0 + 5.0
    z = normalize_profile(x)
    assert torch.allclose(z.mean(dim=1), torch.zeros(4), atol=1e-5)
    assert torch.allclose(z.std(dim=1), torch.ones(4), atol=1e-4)


def test_train_reduces_loss():
    model, history, best_val = _tiny_model()
    assert np.isfinite(best_val)
    assert len(history["train_loss"]) >= 1
    assert history["train_loss"][-1] <= history["train_loss"][0]


def test_predict_positive_and_shaped():
    dataset = _tiny_dataset()
    model, _, _ = _tiny_model()
    predictions = predict(model, dataset.subset("train"))
    assert predictions.shape == (len(dataset.subset("train").profiles),)
    assert np.all(predictions > 0)
    assert np.all(np.isfinite(predictions))


def test_report_structure():
    dataset = _tiny_dataset()
    model, _, _ = _tiny_model()
    result = report(model, dataset, split="val")
    assert isinstance(result, MethodReport)
    assert result.method == "cnn"
    assert result.split == "val"
    assert result.n > 0
    assert np.isfinite(result.mae)


def test_checkpoint_roundtrip(tmp_path):
    model, history, best_val = _tiny_model()
    config = CnnConfig(batch_size=16, epochs=6, lr=1e-3, seed=3, patience=6)
    path = save_checkpoint(tmp_path / "cnn_model.pt", model, config, history)
    loaded, loaded_config, loaded_history, _meta = load_checkpoint(path)
    assert loaded_config == config
    assert loaded_history == history
    for key in model.state_dict():
        assert torch.equal(model.state_dict()[key], loaded.state_dict()[key])
