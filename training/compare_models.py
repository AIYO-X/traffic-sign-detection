#!/usr/bin/env python3
"""真实数据(TT100K) vs 合成数据 模型 mAP 对比。

在同一测试集上公平评估两个模型：
  - 合成数据模型：models/best.pt（合成数据训练）
  - 真实数据模型：runs/e1_tt100k_baseline/weights/best.pt（TT100K 训练）

用法：
  python compare_models.py                          # 用 configs/data.yaml 的 test 集评估
  python compare_models.py --data configs/data.yaml
  python compare_models.py --split val              # 也可用 val 集
"""
from __future__ import annotations

import argparse
import csv
import json
from datetime import datetime
from pathlib import Path

import numpy as np

# numpy 2.x 移除了 np.trapz，ultralytics 8.3.55 的 compute_ap 仍调用它，做兼容补丁。
if not hasattr(np, "trapz"):
    np.trapz = np.trapezoid  # type: ignore[attr-defined]

from ultralytics import YOLO

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "training" / "configs" / "data.yaml"

MODELS = {
    "合成数据模型": ROOT / "models" / "best.pt",
    "真实数据模型(TT100K)": ROOT / "training" / "runs" / "e1_tt100k_baseline" / "weights" / "best.pt",
}


def evaluate(model_path: Path, data_path: Path, split: str, imgsz: int) -> dict | None:
    if not model_path.exists():
        print(f"  [跳过] 权重不存在：{model_path}")
        return None
    model = YOLO(str(model_path))
    metrics = model.val(data=str(data_path), split=split, imgsz=imgsz, verbose=False)

    # ultralytics 8.3.55：Metric 对象没有 names 属性，类别名取自 model.names；
    # ap50 只覆盖测试集中实际出现的类别，用 ap_class_index 对齐回类别 id。
    names = {int(k): v for k, v in model.names.items()}
    per_class: dict[str, float] = {}
    ap50_arr = metrics.box.ap50
    cls_idx = getattr(metrics.box, "ap_class_index", None)
    if cls_idx is not None and len(ap50_arr) == len(cls_idx):
        for i, cid in enumerate(cls_idx):
            per_class[names.get(int(cid), str(cid))] = float(ap50_arr[i])
    else:
        # 退化路径：ap50 与全部类别一一对应
        for cid, ap in enumerate(ap50_arr):
            per_class[names.get(cid, str(cid))] = float(ap)

    return {
        "model": str(model_path),
        "split": split,
        "imgsz": imgsz,
        "map50": float(metrics.box.map50),
        "map50_95": float(metrics.box.map),
        "precision": float(metrics.box.mp),
        "recall": float(metrics.box.mr),
        "per_class_map50": per_class,
    }


def main() -> None:
    parser = argparse.ArgumentParser(description="真实 vs 合成模型 mAP 对比")
    parser.add_argument("--data", type=Path, default=DATA, help="数据集配置")
    parser.add_argument("--split", default="test", choices=["val", "test"], help="评估集")
    parser.add_argument("--imgsz", type=int, default=320, help="输入尺寸")
    parser.add_argument("--out", type=Path, default=Path("compare_models.json"), help="输出 JSON")
    args = parser.parse_args()

    print(f"=== 模型 mAP 对比（split={args.split}, imgsz={args.imgsz}）===")
    print(f"数据集配置：{args.data}\n")

    results = {}
    for label, path in MODELS.items():
        print(f"> 评估 {label}：{path}")
        row = evaluate(path, args.data, args.split, args.imgsz)
        if row:
            results[label] = row
            print(f"    mAP50={row['map50']:.4f}  mAP50-95={row['map50_95']:.4f}  "
                  f"P={row['precision']:.4f}  R={row['recall']:.4f}")
        print()

    # 输出汇总对比
    print("=== 对比汇总 ===")
    print(f"{'模型':<22} {'mAP50':>9} {'mAP50-95':>10} {'Precision':>10} {'Recall':>9}")
    print("-" * 66)
    for label, r in results.items():
        print(f"{label:<22} {r['map50']:>9.4f} {r['map50_95']:>10.4f} "
              f"{r['precision']:>10.4f} {r['recall']:>9.4f}")

    # 计算提升
    syn = results.get("合成数据模型")
    real = results.get("真实数据模型(TT100K)")
    if syn and real:
        print("-" * 66)
        d50 = real["map50"] - syn["map50"]
        d95 = real["map50_95"] - syn["map50_95"]
        print(f"真实 vs 合成  mAP50 提升：{d50:+.4f}   mAP50-95 提升：{d95:+.4f}")

        # 逐类对比
        print("\n=== 逐类 mAP50 对比 ===")
        names = syn["per_class_map50"].keys()
        print(f"{'类别':<22} {'合成':>8} {'真实':>8} {'差值':>8}")
        print("-" * 52)
        for n in names:
            s = syn["per_class_map50"].get(n, 0.0)
            r = real["per_class_map50"].get(n, 0.0)
            print(f"{n:<22} {s:>8.4f} {r:>8.4f} {r-s:>+8.4f}")

    # 写 JSON
    payload = {
        "generated_at": datetime.now().isoformat(timespec="seconds"),
        "split": args.split,
        "imgsz": args.imgsz,
        "models": results,
    }
    args.out.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"\n结果已写入 {args.out}")


if __name__ == "__main__":
    main()
