#!/usr/bin/env python3
"""训练指标可视化：从 runs/detect/<exp>/results.csv 绘制曲线并对比多组实验。

图表：
  1. Loss 曲线（train/box_loss, cls_loss, dfl_loss）-> 分析收敛速度
  2. mAP 曲线（mAP50, mAP50-95）-> 分析精度表现
  3. Precision / Recall 曲线 -> 分析过拟合
  4. 各实验最终指标柱状对比图

用法：
  python visualize_metrics.py --runs runs/detect --out reports/figures
"""
from __future__ import annotations

import argparse
import csv
from pathlib import Path

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt

LOSS_KEYS = ["train/box_loss", "train/cls_loss", "train/dfl_loss"]
METRIC_KEYS = ["metrics/precision(B)", "metrics/recall(B)",
               "metrics/mAP50(B)", "metrics/mAP50-95(B)"]


def load_csv(path: Path) -> dict[str, list[float]]:
    with path.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        cols: dict[str, list[float]] = {k: [] for k in (LOSS_KEYS + METRIC_KEYS)}
        for row in reader:
            for key in cols:
                raw = row.get(key, "")
                try:
                    cols[key].append(float(raw))
                except (TypeError, ValueError):
                    cols[key].append(float("nan"))
    return cols


def plot_curves(experiments: dict[str, dict[str, list[float]]], out: Path) -> None:
    out.mkdir(parents=True, exist_ok=True)

    # 1. Loss 曲线（以第一个实验为例，展示各 loss 分量）
    first_name, first_data = next(iter(experiments.items()))
    plt.figure(figsize=(9, 5))
    for key in LOSS_KEYS:
        plt.plot(first_data[key], label=key)
    plt.title(f"Training Loss - {first_name}")
    plt.xlabel("Epoch")
    plt.ylabel("Loss")
    plt.legend()
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "loss_curves.png", dpi=150)
    plt.close()

    # 2. mAP 多实验对比
    plt.figure(figsize=(9, 5))
    for name, data in experiments.items():
        plt.plot(data["metrics/mAP50(B)"], label=f"{name} mAP50")
    plt.title("mAP50 Comparison")
    plt.xlabel("Epoch")
    plt.ylabel("mAP@0.5")
    plt.legend(fontsize=8)
    plt.grid(alpha=0.3)
    plt.tight_layout()
    plt.savefig(out / "map_comparison.png", dpi=150)
    plt.close()

    # 3. Precision / Recall 多实验对比
    fig, axes = plt.subplots(1, 2, figsize=(12, 4))
    for name, data in experiments.items():
        axes[0].plot(data["metrics/precision(B)"], label=name)
        axes[1].plot(data["metrics/recall(B)"], label=name)
    axes[0].set_title("Precision")
    axes[1].set_title("Recall")
    for ax in axes:
        ax.set_xlabel("Epoch")
        ax.grid(alpha=0.3)
        ax.legend(fontsize=8)
    plt.tight_layout()
    plt.savefig(out / "precision_recall.png", dpi=150)
    plt.close()

    # 4. 最终指标柱状对比
    names = list(experiments.keys())
    final_map = [experiments[n]["metrics/mAP50(B)"][-1] for n in names]
    plt.figure(figsize=(10, 5))
    plt.bar(names, final_map, color="#4f8ef7")
    plt.title("Final mAP50 by Experiment")
    plt.ylabel("mAP@0.5")
    plt.ylim(0, 1)
    plt.tight_layout()
    plt.savefig(out / "final_map_bar.png", dpi=150)
    plt.close()


def main() -> None:
    parser = argparse.ArgumentParser(description="YOLO11 训练指标可视化")
    parser.add_argument("--runs", type=Path, default=Path("runs/detect"))
    parser.add_argument("--out", type=Path, default=Path("reports/figures"))
    args = parser.parse_args()

    experiments: dict[str, dict[str, list[float]]] = {}
    for csv_path in sorted(args.runs.glob("*/results.csv")):
        experiments[csv_path.parent.name] = load_csv(csv_path)

    if not experiments:
        raise SystemExit(f"未在 {args.runs} 下找到 results.csv，请先完成训练")

    plot_curves(experiments, args.out)
    print(f"图表已生成：{args.out}")
    for name in experiments:
        print(f"  - {name}")


if __name__ == "__main__":
    main()
