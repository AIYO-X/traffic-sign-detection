#!/usr/bin/env python3
"""YOLO11 实验对比编排：可调学习率/batch/轮数/输入尺寸/优化器/数据增强。

最少完成 E1、E2 两组即达标；建议全部完成。
每组实验的 mAP/Precision/Recall/Loss 由 Ultralytics 写入 results.csv，
本脚本训练后汇总最终指标到 experiment_summary.csv / .json。
"""
from __future__ import annotations

import argparse
import csv
import json
from dataclasses import asdict, dataclass, field
from pathlib import Path

import numpy as np

# numpy 2.x 移除了 np.trapz，ultralytics 8.3.55 的 compute_ap 仍调用它，做兼容补丁。
if not hasattr(np, "trapz"):
    np.trapz = np.trapezoid  # type: ignore[attr-defined]

from ultralytics import YOLO

DATA = Path("configs/data.yaml")
PROJECT = Path("runs")


@dataclass(frozen=True)
class Experiment:
    name: str
    model: str = "yolo11n.pt"
    imgsz: int = 640
    epochs: int = 50
    batch: int = 16
    lr0: float = 0.01
    optimizer: str = "SGD"
    no_augment: bool = False
    note: str = ""


# 覆盖主要可调参数：学习率、batch、轮数、输入尺寸、优化器、数据增强
EXPERIMENTS: list[Experiment] = [
    Experiment("e1_baseline", note="基线：yolo11n / 640 / SGD"),
    Experiment("e2_low_lr", lr0=0.001, note="学习率 0.01 -> 0.001，观察收敛速度与过拟合"),
    Experiment("e3_highres", imgsz=960, note="输入尺寸 640 -> 960，观察小目标召回"),
    Experiment("e4_adamw_bigbatch", batch=32, lr0=0.001, optimizer="AdamW",
               note="batch 16->32 + 优化器 SGD->AdamW"),
    Experiment("e5_no_augment", model="yolo11s.pt", no_augment=True,
               note="模型 n->s 且关闭数据增强，分析模型结构与增强的影响"),
]

METRIC_KEYS = [
    "metrics/mAP50(B)", "metrics/mAP50-95(B)",
    "metrics/precision(B)", "metrics/recall(B)",
]


def run_one(exp: Experiment, data_path: Path = DATA) -> dict:
    model = YOLO(exp.model)
    augment = not exp.no_augment
    result = model.train(
        data=str(data_path),
        imgsz=exp.imgsz,
        epochs=exp.epochs,
        batch=exp.batch,
        lr0=exp.lr0,
        optimizer=exp.optimizer.lower(),
        name=exp.name,
        project=str(PROJECT),
        mosaic=1.0 if augment else 0.0,
        copy_paste=0.3 if augment else 0.0,
        hsv_h=0.015 if augment else 0.0,
        hsv_s=0.7 if augment else 0.0,
        hsv_v=0.4 if augment else 0.0,
        degrees=10.0 if augment else 0.0,
        perspective=0.001 if augment else 0.0,
        fliplr=0.5 if augment else 0.0,
        verbose=False,
    )
    metrics = getattr(result, "results_dict", {}) or {}
    row = asdict(exp)
    row.update({
        "map50": metrics.get(METRIC_KEYS[0]),
        "map50_95": metrics.get(METRIC_KEYS[1]),
        "precision": metrics.get(METRIC_KEYS[2]),
        "recall": metrics.get(METRIC_KEYS[3]),
        "results_csv": str(PROJECT / "detect" / exp.name / "results.csv"),
    })
    return row


def main() -> None:
    parser = argparse.ArgumentParser(description="YOLO11 多组实验对比")
    parser.add_argument("--data", type=Path, default=DATA, help="数据集配置，默认 configs/data.yaml")
    parser.add_argument("--only", nargs="*", help="只运行指定实验名，如 e1_baseline e2_low_lr")
    args = parser.parse_args()

    if not args.data.exists():
        raise SystemExit(f"数据集配置不存在：{args.data}")

    selected = [e for e in EXPERIMENTS if not args.only or e.name in args.only]
    if not selected:
        raise SystemExit("没有匹配的实验，请检查 --only 参数")

    rows = [run_one(exp, args.data) for exp in selected]
    out_csv = Path("experiment_summary.csv")
    with out_csv.open("w", newline="", encoding="utf-8-sig") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        writer.writeheader()
        writer.writerows(rows)
    Path("experiment_summary.json").write_text(
        json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(f"实验汇总已写入 {out_csv}")
    for row in rows:
        print(json.dumps(row, ensure_ascii=False))


if __name__ == "__main__":
    main()
