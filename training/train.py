#!/usr/bin/env python3
"""YOLO11 训练入口：基于 Ultralytics 训练交通标识检测模型。

用法：
  python train.py --data configs/data.yaml --model yolo11n.pt \
      --imgsz 640 --epochs 50 --batch 16 --optimizer SGD --name e1_baseline

关键指标（mAP/Precision/Recall/Loss）由 Ultralytics 自动写入
runs/detect/<name>/results.csv，供 visualize_metrics.py 绘图。
"""
from __future__ import annotations

import argparse
from pathlib import Path

import numpy as np

# numpy 2.x 移除了 np.trapz（改用 np.trapezoid），而 ultralytics 8.3.55 的
# compute_ap 仍调用 np.trapz，故在导入 ultralytics 前做兼容性补丁。
if not hasattr(np, "trapz"):
    np.trapz = np.trapezoid  # type: ignore[attr-defined]

import yaml
from ultralytics import YOLO

OPTIMIZERS = ["SGD", "Adam", "AdamW", "RMSprop"]


def resolve_dataset_root(data_yaml: Path) -> Path:
    """解析 data.yaml 中的 path 字段，返回数据集绝对根目录。

    注意：ultralytics 将相对 path 相对于其 settings 里的 datasets 目录（DATASETS_DIR）
    解析，而非 data.yaml 所在目录或运行目录。为保持校验与训练一致，推荐 data.yaml
    使用绝对路径；此处对绝对路径直接返回，相对路径则相对 cwd 解析并给出提示。
    """
    config = yaml.safe_load(data_yaml.read_text(encoding="utf-8")) or {}
    raw_path = config.get("path", ".")
    root = Path(raw_path)
    if not root.is_absolute():
        # 相对路径：ultralytics 实际相对 DATASETS_DIR 解析，这里仅做提示性解析
        root = Path.cwd() / root
    return root.resolve()


def validate_dataset(data_yaml: Path) -> None:
    """校验训练数据目录存在且非空，缺失时给出可操作的友好提示。"""
    dataset_root = resolve_dataset_root(data_yaml)
    train_dir = dataset_root / "images" / "train"
    has_images = train_dir.exists() and any(train_dir.glob("*.*"))
    if not has_images:
        raise SystemExit(
            f"训练数据目录为空或不存在：{train_dir}\n"
            "请先运行 dataset/prepare_dataset.py 生成数据，再开始训练。"
        )


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser(description="训练 YOLO11 交通标识检测模型")
    parser.add_argument("--data", type=Path, default=Path("configs/data.yaml"))
    parser.add_argument("--model", default="yolo11n.pt", help="YOLO11 预训练权重，如 yolo11n.pt / yolo11s.pt")
    parser.add_argument("--imgsz", type=int, default=640, help="输入尺寸，如 640 / 960")
    parser.add_argument("--epochs", type=int, default=50, help="训练轮数")
    parser.add_argument("--batch", type=int, default=16, help="batch 大小")
    parser.add_argument("--lr0", type=float, default=0.01, help="初始学习率")
    parser.add_argument("--optimizer", choices=OPTIMIZERS, default="SGD", help="优化器类型")
    parser.add_argument("--name", default="exp", help="实验名称，对应 runs/detect/<name>")
    parser.add_argument("--project", type=Path, default=Path("runs"))
    parser.add_argument("--device", default="", help="如 0 / cpu，留空自动选择")
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--no-augment", action="store_true", help="关闭数据增强（用于 E5 对照实验）")
    return parser.parse_args()


def main() -> None:
    args = parse_args()
    if not args.data.exists():
        raise SystemExit(f"数据集配置不存在：{args.data}")
    validate_dataset(args.data)
    if "yolo11" not in Path(args.model).name.lower():
        print(f"警告：当前模型 {args.model} 可能不是 YOLO11，建议使用 yolo11*.pt")

    model = YOLO(args.model)
    augment = not args.no_augment
    results = model.train(
        data=str(args.data),
        imgsz=args.imgsz,
        epochs=args.epochs,
        batch=args.batch,
        lr0=args.lr0,
        optimizer=args.optimizer.lower(),
        name=args.name,
        project=str(args.project),
        device=args.device or None,
        resume=args.resume,
        # 数据增强参数；--no-augment 时关闭，便于分析增强对性能的影响
        mosaic=1.0 if augment else 0.0,
        copy_paste=0.3 if augment else 0.0,
        hsv_h=0.015 if augment else 0.0,
        hsv_s=0.7 if augment else 0.0,
        hsv_v=0.4 if augment else 0.0,
        degrees=10.0 if augment else 0.0,
        perspective=0.001 if augment else 0.0,
        flipud=0.0,
        fliplr=0.5 if augment else 0.0,
        verbose=True,
    )
    out_dir = args.project / args.name
    # ultralytics 在目标目录已存在时会自动追加数字后缀（如 e1_baseline2），
    # 因此从 trainer.save_dir 取真实输出目录，避免打印错误路径。
    actual_dir = Path(getattr(model.trainer, "save_dir", out_dir))
    print(f"训练完成：{actual_dir}")
    print(f"最佳权重：{actual_dir / 'weights' / 'best.pt'}")
    print(f"指标记录：{actual_dir / 'results.csv'}")


if __name__ == "__main__":
    main()
