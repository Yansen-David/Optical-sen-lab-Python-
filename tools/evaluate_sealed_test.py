"""最终冻结评估：在封存测试集上跑 CNN 与三个基线，只允许一次。

协议（docs/05-封存测试集协议.md）：

- 模型、预处理、超参数全部冻结后才运行本脚本；
- 先校验 sealed_test.npz 的 SHA256，不一致立即中止；
- 结果文件已存在时拒绝重跑，保证“最后只考一次”。

用法（项目根目录、项目 venv）：

    python tools/evaluate_sealed_test.py --model "<DATA_ROOT>/audit/cnn/cnn_model.pt"

``<DATA_ROOT>`` 优先取环境变量 ``OPTILAB_DATA``，否则为当前用户桌面的
``OptiLab_Data``。
"""

from __future__ import annotations

import argparse
import hashlib
import json
from datetime import datetime, timezone
from pathlib import Path

from optical_lab.analysis.baseline import evaluate_dataset
from optical_lab.analysis.cnn import load_checkpoint, report
from optical_lab.analysis.dataset import load_dataset
from optical_lab.analysis.io import default_data_root

DEFAULT_DATA_ROOT = default_data_root()


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="在封存测试集上做唯一一次最终评估")
    parser.add_argument("--data-root", type=Path, default=DEFAULT_DATA_ROOT)
    parser.add_argument("--model", type=Path, default=None)
    parser.add_argument("--out", type=Path, default=None)
    args = parser.parse_args(argv)

    data_root: Path = args.data_root
    out_dir = args.out or (data_root / "audit" / "sealed")
    npz = data_root / "synthetic" / "sealed_test.npz"
    lock_path = data_root / "synthetic" / "sealed_test.lock.json"
    result_path = out_dir / "sealed_test_results.json"

    lock = json.loads(lock_path.read_text(encoding="utf-8"))
    digest = hashlib.sha256(npz.read_bytes()).hexdigest()
    if digest != lock["sha256"]:
        raise SystemExit(f"sealed_test.npz 哈希不一致：{digest} != {lock['sha256']}，中止评估")
    if result_path.exists():
        raise SystemExit(f"结果已存在（{result_path}），封存测试集只能开封一次")

    model_path = args.model
    if model_path is None or not Path(model_path).exists():
        raise SystemExit("请用 --model 指定冻结后的 CNN checkpoint 路径")

    model, config, _history, _meta = load_checkpoint(model_path)
    dataset = load_dataset(npz)

    cnn = report(model, dataset, split="test")
    baselines = evaluate_dataset(dataset, split="test")

    out_dir.mkdir(parents=True, exist_ok=True)
    payload = {
        "opened_at": datetime.now(timezone.utc).isoformat(),
        "sealed_sha256": digest,
        "seeded": lock.get("seed"),
        "samples": len(dataset.profiles),
        "config": config.to_dict(),
        "model_file": str(Path(model_path)),
        "cnn": cnn.to_dict(),
        "baselines": [item.to_dict() for item in baselines],
    }
    result_path.write_text(
        json.dumps(payload, ensure_ascii=False, indent=2) + "\n",
        encoding="utf-8",
    )

    print("=== 封存测试集最终结果（只此一次） ===")
    for item in [("cnn", cnn)] + [(b.method, b) for b in baselines]:
        print(
            f"{item[0]:<14} MAE {item[1].mae * 1e3:.4f} mm  "
            f"MAPE {item[1].mape_pct:6.2f}%  "
            f"within5 {item[1].within_5pct * 100:5.2f}%  n={item[1].n}"
        )
    print(f"result: {result_path}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
