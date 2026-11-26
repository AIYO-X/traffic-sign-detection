#!/usr/bin/env python3
"""YOLO 标签校验：检查越界、空标签、非法类别、重复框与类别分布。

用法：
  python validate_labels.py --labels ./yolo/labels --num-classes 28
"""
from __future__ import annotations

import argparse
from collections import Counter
from pathlib import Path


def validate(labels_root: Path, num_classes: int) -> int:
    problems: list[str] = []
    class_counts: Counter[int] = Counter()
    total_files = 0

    for txt in sorted(labels_root.rglob("*.txt")):
        total_files += 1
        lines = [ln.strip() for ln in txt.read_text(encoding="utf-8").splitlines() if ln.strip()]
        if not lines:
            problems.append(f"[空标签] {txt}")
            continue
        boxes_seen: list[tuple[float, ...]] = []
        for line_no, line in enumerate(lines, 1):
            parts = line.split()
            if len(parts) != 5:
                problems.append(f"[字段数错误] {txt}:{line_no} -> {line}")
                continue
            try:
                cls = int(parts[0])
                cx, cy, w, h = map(float, parts[1:])
            except ValueError:
                problems.append(f"[数值解析失败] {txt}:{line_no} -> {line}")
                continue
            if not (0 <= cls < num_classes):
                problems.append(f"[类别ID非法] {txt}:{line_no} -> cls={cls}")
            if not all(0.0 <= v <= 1.0 for v in (cx, cy, w, h)):
                problems.append(f"[坐标越界] {txt}:{line_no} -> {line}")
            if w <= 0 or h <= 0:
                problems.append(f"[宽高非法] {txt}:{line_no} -> {line}")
            sig = (round(cx, 4), round(cy, 4), round(w, 4), round(h, 4))
            if sig in boxes_seen:
                problems.append(f"[重复框] {txt}:{line_no}")
            boxes_seen.append(sig)
            class_counts[cls] += 1

    print(f"校验标签文件：{total_files} 个")
    print("类别分布：")
    for cls in sorted(class_counts):
        print(f"  类别 {cls}: {class_counts[cls]} 个框")

    if class_counts and len(class_counts) < num_classes:
        missing = [i for i in range(num_classes) if i not in class_counts]
        print(f"警告：以下类别在标签中未出现：{missing}")

    if problems:
        print(f"\n发现 {len(problems)} 个问题：")
        for p in problems[:50]:
            print("  " + p)
        if len(problems) > 50:
            print(f"  ... 还有 {len(problems) - 50} 个问题未显示")
        return 1

    print("\n校验通过：未发现问题")
    return 0


def main() -> None:
    parser = argparse.ArgumentParser(description="YOLO 标签校验工具")
    parser.add_argument("--labels", type=Path, required=True)
    parser.add_argument("--num-classes", type=int, default=28)
    args = parser.parse_args()
    if not args.labels.exists():
        raise SystemExit(f"标签目录不存在：{args.labels}")
    raise SystemExit(validate(args.labels, args.num_classes))


if __name__ == "__main__":
    main()
