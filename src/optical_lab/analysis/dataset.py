"""合成条纹数据集的容器、切分与磁盘读写。

切分单位是 **参数组**，不是单条波形：同一组 (λ, d, L, 屏宽) 的不同噪声样本
只能落在同一个 split，避免同一组参数泄漏到测试集。
"""

from __future__ import annotations

import io
import json
import math
from dataclasses import dataclass
from pathlib import Path

import numpy as np

LABEL_NAMES: tuple[str, ...] = (
    "fringe_spacing_m",
    "slit_spacing_m",
    "wavelength_m",
    "screen_distance_m",
)

SPLIT_NAMES: tuple[str, ...] = ("train", "val", "test")


@dataclass(frozen=True, slots=True)
class SyntheticDataset:
    """一维合成条纹数据集。"""

    profiles: np.ndarray
    labels: np.ndarray
    dx_m: np.ndarray
    group_ids: np.ndarray
    split: np.ndarray

    def __post_init__(self) -> None:
        profiles = np.asarray(self.profiles, dtype=np.float32)
        labels = np.asarray(self.labels, dtype=np.float64)
        dx_m = np.asarray(self.dx_m, dtype=np.float64).ravel()
        group_ids = np.asarray(self.group_ids, dtype=np.int64).ravel()
        split = np.asarray(self.split).astype(str).ravel()

        if profiles.ndim != 2 or profiles.shape[0] == 0:
            raise ValueError("profiles 必须是 (样本数, 采样点数) 的二维数组")
        count = profiles.shape[0]
        if labels.shape != (count, len(LABEL_NAMES)):
            raise ValueError(f"labels 必须是 ({count}, {len(LABEL_NAMES)})")
        if dx_m.shape != (count,) or group_ids.shape != (count,) or split.shape != (count,):
            raise ValueError("dx_m / group_ids / split 的长度必须与样本数一致")
        if not np.all(np.isfinite(profiles)):
            raise ValueError("profiles 含非有限值")
        if not np.all(np.isfinite(labels)) or np.any(labels <= 0):
            raise ValueError("labels 必须是正有限数")
        if np.any(dx_m <= 0):
            raise ValueError("dx_m 必须大于 0")
        if not set(np.unique(split)).issubset(set(SPLIT_NAMES)):
            raise ValueError(f"split 只能是 {SPLIT_NAMES}")

        object.__setattr__(self, "profiles", profiles)
        object.__setattr__(self, "labels", labels)
        object.__setattr__(self, "dx_m", dx_m)
        object.__setattr__(self, "group_ids", group_ids)
        object.__setattr__(self, "split", split)

    @property
    def fringe_spacing_m(self) -> np.ndarray:
        return self.labels[:, 0]

    @property
    def slit_spacing_m(self) -> np.ndarray:
        return self.labels[:, 1]

    @property
    def wavelength_m(self) -> np.ndarray:
        return self.labels[:, 2]

    @property
    def screen_distance_m(self) -> np.ndarray:
        return self.labels[:, 3]

    def subset(self, split: str) -> SyntheticDataset:
        mask = self.split == split
        return SyntheticDataset(
            profiles=self.profiles[mask],
            labels=self.labels[mask],
            dx_m=self.dx_m[mask],
            group_ids=self.group_ids[mask],
            split=self.split[mask],
        )

    def summary(self) -> dict[str, object]:
        counts = {name: int(np.sum(self.split == name)) for name in SPLIT_NAMES}
        return {
            "samples": int(self.profiles.shape[0]),
            "samples_per_split": counts,
            "groups": int(np.unique(self.group_ids).size),
            "samples_per_profile": int(self.profiles.shape[1]),
            "fringe_spacing_m": [
                float(np.min(self.fringe_spacing_m)),
                float(np.median(self.fringe_spacing_m)),
                float(np.max(self.fringe_spacing_m)),
            ],
        }


def split_groups(
    group_ids: np.ndarray,
    *,
    train: float = 0.70,
    val: float = 0.15,
    test: float = 0.15,
    seed: int = 0,
) -> np.ndarray:
    """按参数组切分，返回与 group_ids 等长的 split 标签数组。"""
    if not math.isclose(train + val + test, 1.0, abs_tol=1e-9):
        raise ValueError("train + val + test 必须等于 1")
    if min(train, val, test) <= 0:
        raise ValueError("每个 split 的比例都必须大于 0")

    groups = np.unique(np.asarray(group_ids, dtype=np.int64))
    if groups.size < len(SPLIT_NAMES):
        raise ValueError("参数组数量至少为 3，才能切出 train/val/test")
    rng = np.random.default_rng(seed)
    shuffled = rng.permutation(groups)
    n_train = max(1, int(round(groups.size * train)))
    n_val = max(1, int(round(groups.size * val)))
    n_test = groups.size - n_train - n_val
    if n_test < 1:
        n_train -= 1
        n_test = 1
    if n_train < 1:
        raise ValueError("参数组数量不足以切分")

    mapping = {}
    for index in shuffled[:n_train]:
        mapping[int(index)] = "train"
    for index in shuffled[n_train : n_train + n_val]:
        mapping[int(index)] = "val"
    for index in shuffled[n_train + n_val :]:
        mapping[int(index)] = "test"
    return np.asarray([mapping[int(item)] for item in group_ids], dtype=str)


def encode_dataset(dataset: SyntheticDataset) -> bytes:
    """把数据集编码成 npz 字节，便于测试和网络传输。"""
    buffer = io.BytesIO()
    np.savez_compressed(
        buffer,
        profiles=dataset.profiles,
        labels=dataset.labels,
        dx_m=dataset.dx_m,
        group_ids=dataset.group_ids,
        split=dataset.split,
        label_names=np.asarray(LABEL_NAMES),
    )
    return buffer.getvalue()


def decode_dataset(payload: bytes) -> SyntheticDataset:
    """从 npz 字节恢复数据集。"""
    with np.load(io.BytesIO(payload), allow_pickle=False) as data:
        return SyntheticDataset(
            profiles=data["profiles"],
            labels=data["labels"],
            dx_m=data["dx_m"],
            group_ids=data["group_ids"],
            split=data["split"],
        )


def save_dataset(path: Path | str, dataset: SyntheticDataset, *, meta: dict | None = None) -> Path:
    """保存为压缩 npz，并写同名 json 元数据。"""
    target = Path(path)
    if target.suffix.lower() != ".npz":
        target = target.with_suffix(".npz")
    target.parent.mkdir(parents=True, exist_ok=True)
    target.write_bytes(encode_dataset(dataset))
    metadata = {
        "label_names": list(LABEL_NAMES),
        "summary": dataset.summary(),
    }
    if meta:
        metadata.update(meta)
    target.with_suffix(".json").write_text(
        json.dumps(metadata, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return target


def load_dataset(path: Path | str) -> SyntheticDataset:
    """读取 ``save_dataset`` 写出的 npz。"""
    target = Path(path)
    if not target.exists() and target.suffix.lower() != ".npz":
        target = target.with_suffix(".npz")
    return decode_dataset(target.read_bytes())


__all__ = [
    "LABEL_NAMES",
    "SPLIT_NAMES",
    "SyntheticDataset",
    "decode_dataset",
    "encode_dataset",
    "load_dataset",
    "save_dataset",
    "split_groups",
]
