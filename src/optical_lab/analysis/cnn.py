"""第 5 步：1D CNN 反演条纹间距。

模型输入是归一化剖面 + 归一化自相关（双通道），输出一个热力图：
每个滞后位置是该剖面条纹间距像素数的得分，峰值位置就是间距。
推理时取热力图峰值并做抛物线插值得到亚像素间距，再乘每条剖面的
``dx_m`` 换算成米（dx 在波形里不可见，模型不能推断它）。

这个模块按需 import torch，不放进 ``analysis.__init__``，这样
GUI / 基线 / 检查脚本在没装 PyTorch 时仍然能正常运行。

结构：5 层膨胀 1D 卷积（感受野约 269 点）→ 融合卷积 → 单通道热力图。
GAP 回归头会丢掉"峰在哪"这个位置信息（8% MAPE 封顶），已废弃；
纯剖面版（3 层/5 层）在宽条纹上拟合不上去，自相关通道把周期变成
局部特征后模型才能读到，所以也保留自相关通道。
"""

from __future__ import annotations

import copy
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import torch
import torch.nn as nn
from torch.utils.data import DataLoader, TensorDataset

from optical_lab.analysis.baseline import MethodReport, evaluate_pairs
from optical_lab.analysis.dataset import SyntheticDataset


@dataclass(frozen=True, slots=True)
class CnnConfig:
    """CNN 超参数。

    ``dilations`` 用来放大感受野：5 层、kernel 5、膨胀 (1,3,9,27,27) 的
    感受野是 4*(1+3+9+27+27)+1=269 点，能覆盖最宽条纹（约 220 点），
    而不是只看到局部 13 点。
    """

    channels: tuple[int, ...] = (32, 48, 64, 96, 128)
    kernel: int = 5
    dilations: tuple[int, ...] = (1, 3, 9, 27, 27)
    input_channels: int = 2
    dropout: float = 0.1
    fc_units: int = 64
    batch_size: int = 128
    epochs: int = 80
    lr: float = 1e-3
    weight_decay: float = 1e-5
    patience: int = 12
    seed: int = 0

    def to_dict(self) -> dict:
        return {name: getattr(self, name) for name in self.__slots__}


class FringeCnn(nn.Module):
    """热力图回归：输出每个滞后位置是条纹间距的得分图 (N, 1, L)。

    峰值位置就是间距的像素数，推理时用抛物线插值取亚像素峰值。
    GAP 回归头会丢掉"峰在哪"这个位置信息，8% MAPE 封顶，已废弃。
    """

    def __init__(self, config: CnnConfig) -> None:
        super().__init__()
        self.input_channels = config.input_channels
        layers: list[nn.Module] = []
        in_channels = config.input_channels
        for index, out_channels in enumerate(config.channels):
            dilation = config.dilations[index] if index < len(config.dilations) else 1
            layers.append(
                nn.Conv1d(
                    in_channels,
                    out_channels,
                    config.kernel,
                    padding=(config.kernel // 2) * dilation,
                    dilation=dilation,
                )
            )
            layers.append(nn.ReLU())
            in_channels = out_channels
        self.conv = nn.Sequential(*layers)
        self.fuse = nn.Sequential(
            nn.Dropout(config.dropout),
            nn.Conv1d(config.channels[-1], 32, 3, padding=1),
            nn.ReLU(),
            nn.Conv1d(32, 1, 1),
        )

    def forward(self, x: torch.Tensor) -> torch.Tensor:
        h = self.conv(x)
        return self.fuse(h)


def seed_everything(seed: int) -> None:
    """固定 numpy / torch / torch-cudnn 随机性。"""
    torch.manual_seed(seed)
    np.random.seed(seed)
    if torch.cuda.is_available():
        torch.cuda.manual_seed_all(seed)
    torch.backends.cudnn.deterministic = True
    torch.backends.cudnn.benchmark = False


def normalize_profile(x: torch.Tensor) -> torch.Tensor:
    """逐条把剖面标准化为 0 均值、1 标准差。"""
    mean = x.mean(dim=1, keepdim=True)
    std = x.std(dim=1, keepdim=True).clamp_min(1e-6)
    return (x - mean) / std


def autocorrelation(profiles: np.ndarray) -> np.ndarray:
    """逐条计算归一化自相关 r[k]，r[0]=1，形状 (N, L)。

    条纹间距在自相关里就是第一个正峰的位置，是局部特征，
    卷积网络读起来比原始剖面容易得多。
    """
    centered = profiles - profiles.mean(axis=1, keepdims=True)
    length = profiles.shape[1]
    spectrum = np.fft.rfft(centered, n=2 * length, axis=1)
    power = spectrum * np.conj(spectrum)
    r = np.fft.irfft(power, n=2 * length, axis=1)[:, :length]
    r /= np.maximum(r[:, :1], 1e-12)
    return r.astype(np.float32)


def make_features(dataset: SyntheticDataset, input_channels: int) -> np.ndarray:
    """把数据集变成模型输入。

    通道 0 永远是归一化剖面；``input_channels == 2`` 时通道 1 是归一化
    自相关。返回形状 (N, input_channels, L) 的 float32 数组。
    """
    profiles = dataset.profiles.astype(np.float32)
    channel0 = profiles - profiles.mean(axis=1, keepdims=True)
    channel0 /= np.maximum(profiles.std(axis=1, keepdims=True), 1e-6)
    if input_channels == 1:
        return channel0[:, None, :]
    if input_channels == 2:
        return np.stack([channel0, autocorrelation(profiles)], axis=1)
    raise ValueError("input_channels 只支持 1 或 2")


def _to_tensors(
    dataset: SyntheticDataset, input_channels: int
) -> tuple[torch.Tensor, torch.Tensor]:
    """x 是模型输入；y 是热力图目标 (N, 1, L)。

    在真实滞后位置放一个高斯峰（σ 随间距自适应），模型学"峰在哪"。
    米制间距 = 像素间距 × dx_m，dx_m 在剖面里不可见，所以网络学像素
    间距，调用方再乘 dx 换成米。
    """
    x = torch.from_numpy(make_features(dataset, input_channels))
    spacing_px = (dataset.fringe_spacing_m / np.maximum(dataset.dx_m, 1e-15)).astype(np.float64)
    positions = np.arange(dataset.profiles.shape[1], dtype=np.float64)
    sigma = np.clip(spacing_px / 8.0, 1.5, 24.0)
    diff = positions[None, :] - spacing_px[:, None]
    heat = np.exp(-(diff * diff) / (2.0 * sigma[:, None] ** 2))
    return x, torch.from_numpy(heat[:, None, :].astype(np.float32))


def _dataloader(
    dataset: SyntheticDataset, batch_size: int, shuffle: bool, input_channels: int
) -> DataLoader:
    x, y = _to_tensors(dataset, input_channels)
    return DataLoader(TensorDataset(x, y), batch_size=batch_size, shuffle=shuffle)


def train_cnn(
    train: SyntheticDataset,
    val: SyntheticDataset,
    config: CnnConfig | None = None,
    *,
    device: str = "cpu",
) -> tuple[FringeCnn, dict[str, list[float]], float]:
    """训练并早停，返回 (模型, 历史, 最优验证损失)。"""
    config = config or CnnConfig()
    seed_everything(config.seed)

    model = FringeCnn(config).to(device)
    optimizer = torch.optim.AdamW(
        model.parameters(), lr=config.lr, weight_decay=config.weight_decay
    )
    scheduler = torch.optim.lr_scheduler.ReduceLROnPlateau(
        optimizer, mode="min", factor=0.5, patience=3
    )
    loss_fn = nn.MSELoss()

    train_loader = _dataloader(
        train, config.batch_size, shuffle=True, input_channels=config.input_channels
    )
    val_loader = _dataloader(
        val, config.batch_size, shuffle=False, input_channels=config.input_channels
    )

    history: dict[str, list[float]] = {"train_loss": [], "val_loss": []}
    best_val = float("inf")
    best_state: dict[str, torch.Tensor] | None = None
    patience_left = config.patience

    for _epoch in range(config.epochs):
        model.train()
        epoch_loss = 0.0
        for xb, yb in train_loader:
            xb, yb = xb.to(device), yb.to(device)
            optimizer.zero_grad(set_to_none=True)
            loss = loss_fn(model(xb), yb)
            loss.backward()
            optimizer.step()
            epoch_loss += float(loss.item()) * xb.size(0)
        train_loss = epoch_loss / len(train.profiles)

        model.eval()
        val_loss = 0.0
        with torch.no_grad():
            for xb, yb in val_loader:
                xb, yb = xb.to(device), yb.to(device)
                val_loss += float(loss_fn(model(xb), yb).item()) * xb.size(0)
        val_loss /= len(val.profiles)

        history["train_loss"].append(train_loss)
        history["val_loss"].append(val_loss)
        scheduler.step(val_loss)

        if val_loss < best_val - 1e-7:
            best_val = val_loss
            best_state = copy.deepcopy(model.state_dict())
            patience_left = config.patience
        else:
            patience_left -= 1
            if patience_left <= 0:
                break

    if best_state is not None:
        model.load_state_dict(best_state)
    return model, history, best_val


def predict(
    model: FringeCnn,
    dataset: SyntheticDataset,
    *,
    device: str = "cpu",
    batch_size: int = 256,
) -> np.ndarray:
    """返回条纹间距预测值（米），与 ``dataset.fringe_spacing_m`` 等长。

    模型输出热力图，取峰值位置并做抛物线插值得到亚像素间距，
    再乘上每条的 dx_m 换算成米。
    """
    model.eval()
    x, _ = _to_tensors(dataset, model.input_channels)
    heatmaps: list[np.ndarray] = []
    with torch.no_grad():
        for start in range(0, x.size(0), batch_size):
            chunk = x[start : start + batch_size].to(device)
            heatmaps.append(model(chunk).cpu().numpy()[:, 0, :])
    heat = np.concatenate(heatmaps)
    length = heat.shape[1]
    index = np.argmax(heat, axis=1)
    left = np.clip(index - 1, 0, length - 1)
    right = np.clip(index + 1, 0, length - 1)
    a = heat[np.arange(len(heat)), left]
    b = heat[np.arange(len(heat)), index]
    c = heat[np.arange(len(heat)), right]
    denominator = a - 2.0 * b + c
    delta = np.where(np.abs(denominator) > 1e-12, 0.5 * (a - c) / denominator, 0.0)
    spacing_px = np.clip(index + np.clip(delta, -0.5, 0.5), 0.0, length - 1.0)
    return spacing_px * dataset.dx_m


def report(
    model: FringeCnn,
    dataset: SyntheticDataset,
    *,
    split: str = "test",
    device: str = "cpu",
) -> MethodReport:
    """在某个 split 上评估 CNN，返回和基线同结构的 MethodReport。"""
    subset = dataset.subset(split)
    predictions = predict(model, subset, device=device)
    return evaluate_pairs(
        truth=subset.fringe_spacing_m,
        predictions=predictions,
        method="cnn",
        split=split,
    )


def save_checkpoint(
    path: Path | str,
    model: FringeCnn,
    config: CnnConfig,
    history: dict[str, list[float]],
    *,
    meta: dict | None = None,
) -> Path:
    """保存模型权重、配置和训练历史。"""
    target = Path(path)
    target.parent.mkdir(parents=True, exist_ok=True)
    payload = {
        "state_dict": model.state_dict(),
        "config": config.to_dict(),
        "history": history,
        "meta": meta or {},
    }
    torch.save(payload, target)
    return target


def load_checkpoint(path: Path | str) -> tuple[FringeCnn, CnnConfig, dict[str, list[float]], dict]:
    """读取 save_checkpoint 写出的文件。"""
    payload = torch.load(Path(path), map_location="cpu", weights_only=False)
    config_dict = {
        key: value for key, value in payload["config"].items() if key in CnnConfig.__slots__
    }
    config = CnnConfig(**config_dict)
    model = FringeCnn(config)
    model.load_state_dict(payload["state_dict"])
    model.eval()
    return model, config, payload["history"], payload.get("meta", {})


__all__ = [
    "CnnConfig",
    "FringeCnn",
    "autocorrelation",
    "make_features",
    "normalize_profile",
    "predict",
    "report",
    "save_checkpoint",
    "load_checkpoint",
    "seed_everything",
    "train_cnn",
]
