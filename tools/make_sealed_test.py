"""Create the sealed test set for the double-slit spacing task.

The sealed set is generated once and must not be used for model selection,
hyper-parameter tuning, early stopping, or debugging. It is only opened for
the final comparison of the fixed baselines and the frozen CNN.

Run from the project root with the project venv:

    python tools/make_sealed_test.py

The default destination is ``%USERPROFILE%/Desktop/OptiLab_Data``. Override
with ``--data-root`` or the ``OPTILAB_DATA`` environment variable.
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

import numpy as np

from optical_lab.analysis.dataset import SyntheticDataset, load_dataset, save_dataset
from optical_lab.analysis.io import default_data_root
from optical_lab.analysis.synthetic import generate_dataset

DEFAULT_DATA_ROOT = default_data_root()
DEFAULT_SEED = 20261124
DEFAULT_GROUPS = 90
DEFAULT_PER_GROUP = 10
DEFAULT_SAMPLES = 512
GROUP_ID_OFFSET = 100_000


def _unique_parameter_rows(labels: np.ndarray) -> set[tuple[float, ...]]:
    return {
        tuple(float(value) for value in np.round(row, 12))
        for row in np.asarray(labels, dtype=float)
    }


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the one-shot sealed test set")
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument("--seed", type=int, default=DEFAULT_SEED)
    parser.add_argument("--groups", type=int, default=DEFAULT_GROUPS)
    parser.add_argument("--per-group", type=int, default=DEFAULT_PER_GROUP)
    parser.add_argument("--samples", type=int, default=DEFAULT_SAMPLES)
    args = parser.parse_args(argv)

    data_root: Path = args.data_root
    target = data_root / "synthetic" / "sealed_test.npz"
    if target.exists():
        raise SystemExit(f"refusing to overwrite sealed test: {target}")

    generated = generate_dataset(
        groups=args.groups,
        per_group=args.per_group,
        samples=args.samples,
        seed=args.seed,
    )
    group_ids = generated.group_ids + GROUP_ID_OFFSET
    sealed = SyntheticDataset(
        profiles=generated.profiles,
        labels=generated.labels,
        dx_m=generated.dx_m,
        group_ids=group_ids,
        split=np.array(["test"] * group_ids.size, dtype=str),
    )

    source = data_root / "synthetic" / "double_slit.npz"
    old_rows: set[tuple[float, ...]] = set()
    if source.exists():
        old_rows = _unique_parameter_rows(load_dataset(source).labels)
    new_rows = _unique_parameter_rows(sealed.labels)
    overlap = old_rows & new_rows
    if overlap:
        raise SystemExit(
            f"sealed test overlaps {len(overlap)} parameter groups with the old dataset; "
            "choose another seed"
        )

    created_at = datetime.now(timezone.utc).isoformat()
    save_dataset(
        target,
        sealed,
        meta={
            "purpose": "sealed final test; do not use for tuning",
            "seed": args.seed,
            "groups": args.groups,
            "per_group": args.per_group,
            "samples": args.samples,
            "group_id_offset": GROUP_ID_OFFSET,
            "created_at": created_at,
            "overlap_with_old_dataset": 0,
        },
    )

    digest = hashlib.sha256(target.read_bytes()).hexdigest()
    lock = {
        "path": str(target),
        "sha256": digest,
        "bytes": target.stat().st_size,
        "samples": int(sealed.profiles.shape[0]),
        "groups": int(np.unique(sealed.group_ids).size),
        "samples_per_group": int(args.per_group),
        "seed": int(args.seed),
        "created_at": created_at,
        "status": "sealed",
        "rule": (
            "Do not use this file for model selection, tuning, early stopping, "
            "or debugging. Open it only for the final frozen evaluation."
        ),
    }
    lock_path = target.with_suffix(".lock.json")
    lock_path.write_text(
        json.dumps(lock, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )
    print(f"sealed test: {target}")
    print(f"sha256: {digest}")
    print(f"lock: {lock_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
