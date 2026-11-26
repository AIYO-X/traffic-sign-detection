#!/usr/bin/env python3
"""合成交通标识检测数据生成器（用于在无真实数据时跑通全链路）。

用 OpenCV 程序化绘制 28 类目标（交通标识 + 道路元素，含 blank_sign/error_sign
告警类），随机贴到生成的道路背景上，输出 YOLO 格式数据集（images + labels），
按 7:2:1 划分 train/val/test。

目的：验证「数据准备 -> 训练 -> 推理 -> 部署」整条链路正确、28 类代码无误。
真实数据（TT100K / GTSDB / CCTSDB）下载后，请改用 prepare_dataset.py 并替换本数据集。

用法：
  python dataset/generate_synthetic.py --count 800 --out dataset/yolo --seed 42
"""
from __future__ import annotations

import argparse
import random
from pathlib import Path

import cv2
import numpy as np

# 与 categories.py / data.yaml 严格一致的 28 类（顺序即 id）
CLASS_NAMES = [
    "speed_limit_20", "speed_limit_30", "speed_limit_50", "speed_limit_60",
    "speed_limit_80", "speed_limit_100", "speed_limit_120",
    "prohibitory_no_entry", "prohibitory_no_parking", "prohibitory_no_overtaking",
    "warning_curve", "warning_pedestrian", "mandatory_direction",
    "pedestrian_crossing", "stop", "yield", "roundabout", "other_sign",
    "blank_sign", "error_sign",
    "pedestrian", "vehicle", "bicycle", "zebra_crossing",
    "traffic_light_red", "traffic_light_green", "traffic_light_yellow", "traffic_light_off",
]

# 标识类（sign，可绘制成规范牌面）
SIGN_CLASSES = CLASS_NAMES[:20]
# 道路元素类（road，绘制成简单图形）
ROAD_CLASSES = CLASS_NAMES[20:]

RED = (60, 40, 200)      # BGR 红（边框/禁止）
WHITE = (245, 245, 245)
BLUE = (200, 60, 30)     # BGR 蓝（指示）
YELLOW = (40, 200, 220)  # BGR 黄（警告/背景）
BLACK = (30, 30, 30)
GREEN = (40, 160, 40)
DARK = (50, 50, 50)


def _draw_speed_limit(canvas: np.ndarray, value: int) -> None:
    """圆形限速牌：红圈 + 白底 + 黑数字。"""
    h, w = canvas.shape[:2]
    cx, cy = w // 2, h // 2
    r = int(min(w, h) * 0.42)
    cv2.circle(canvas, (cx, cy), r, RED, -1)
    cv2.circle(canvas, (cx, cy), int(r * 0.8), WHITE, -1)
    cv2.putText(canvas, str(value), (cx - r // 2, cy + r // 3),
                cv2.FONT_HERSHEY_SIMPLEX, max(0.6, r / 45), BLACK, max(2, r // 20),
                cv2.LINE_AA)


def _draw_sign_patch(size: int, class_name: str) -> np.ndarray:
    """返回一个正方形 RGB 牌面图（用于粘贴）。"""
    img = np.full((size, size, 3), 255, dtype=np.uint8)
    r = int(size * 0.46)
    cx = cy = size // 2
    if class_name.startswith("speed_limit"):
        value = int(class_name.split("_")[-1])
        _draw_speed_limit(img, value)
    elif class_name == "prohibitory_no_entry":
        cv2.circle(img, (cx, cy), r, RED, -1)
        cv2.circle(img, (cx, cy), int(r * 0.72), WHITE, -1)
        cv2.rectangle(img, (cx - int(r * 0.62), cy - int(r * 0.18)),
                      (cx + int(r * 0.62), cy + int(r * 0.18)), RED, -1)
    elif class_name == "prohibitory_no_parking":
        cv2.circle(img, (cx, cy), r, RED, -1)
        cv2.circle(img, (cx, cy), int(r * 0.72), BLUE, -1)
        cv2.line(img, (cx - int(r * 0.5), cy - int(r * 0.5)),
                 (cx + int(r * 0.5), cy + int(r * 0.5)), RED, max(3, r // 12))
    elif class_name == "prohibitory_no_overtaking":
        cv2.circle(img, (cx, cy), r, RED, -1)
        cv2.circle(img, (cx, cy), int(r * 0.72), WHITE, -1)
        # 两辆小车剪影示意
        cv2.rectangle(img, (cx - int(r * 0.5), cy - int(r * 0.25)),
                      (cx - int(r * 0.1), cy + int(r * 0.25)), RED, -1)
        cv2.rectangle(img, (cx + int(r * 0.1), cy - int(r * 0.25)),
                      (cx + int(r * 0.5), cy + int(r * 0.25)), BLACK, -1)
    elif class_name in ("warning_curve", "warning_pedestrian", "warning_pedestrian"):
        # 三角警告牌
        pts = np.array([[cx, cy - r], [cx - r, cy + r], [cx + r, cy + r]], np.int32)
        cv2.fillPoly(img, [pts], YELLOW)
        cv2.polylines(img, [pts], True, RED, max(2, r // 14))
        if class_name == "warning_curve":
            cv2.ellipse(img, (cx, cy + r // 3), (r // 3, r // 4), 0, 180, 360, BLACK, max(2, r // 14))
        else:
            cv2.circle(img, (cx, cy - r // 5), r // 6, BLACK, -1)  # 头
            cv2.line(img, (cx, cy), (cx, cy + r // 2), BLACK, max(2, r // 14))  # 身
    elif class_name == "mandatory_direction":
        cv2.circle(img, (cx, cy), r, BLUE, -1)
        # 白色箭头
        cv2.arrowedLine(img, (cx - int(r * 0.4), cy), (cx + int(r * 0.4), cy),
                        WHITE, max(4, r // 8), tipLength=0.4)
    elif class_name == "pedestrian_crossing":
        cv2.rectangle(img, (cx - r, cy - r), (cx + r, cy + r), BLUE, -1)
        for i in range(3):
            x = cx - r + (i + 1) * (2 * r) // 4
            cv2.line(img, (x, cy - r // 2), (x, cy + r // 2), WHITE, max(2, r // 12))
    elif class_name == "stop":
        pts = np.array([[cx, cy - r], [cx + r, cy], [cx, cy + r], [cx - r, cy]], np.int32)
        cv2.fillPoly(img, [pts], RED)
        cv2.polylines(img, [pts], True, WHITE, max(2, r // 14))
        cv2.putText(img, "STOP", (cx - r // 2, cy + r // 5),
                    cv2.FONT_HERSHEY_SIMPLEX, r / 40, WHITE, max(2, r // 18), cv2.LINE_AA)
    elif class_name == "yield":
        pts = np.array([[cx, cy - r], [cx - r, cy + r], [cx + r, cy + r]], np.int32)
        cv2.fillPoly(img, [pts], WHITE)
        cv2.polylines(img, [pts], True, RED, max(3, r // 12))
    elif class_name == "roundabout":
        cv2.circle(img, (cx, cy), r, BLUE, -1)
        for a in range(0, 360, 120):
            ang = np.deg2rad(a)
            x = int(cx + r * 0.5 * np.cos(ang))
            y = int(cy + r * 0.5 * np.sin(ang))
            cv2.circle(img, (x, y), r // 5, WHITE, -1)
    elif class_name == "other_sign":
        cv2.rectangle(img, (cx - r, cy - r), (cx + r, cy + r), DARK, -1)
        cv2.putText(img, "?", (cx - r // 4, cy + r // 3),
                    cv2.FONT_HERSHEY_SIMPLEX, r / 30, WHITE, max(2, r // 16), cv2.LINE_AA)
    elif class_name == "blank_sign":
        # 空白牌：白底圆，无内容（模拟牌面被擦除）
        cv2.circle(img, (cx, cy), r, WHITE, -1)
        cv2.circle(img, (cx, cy), r, (210, 210, 210), max(2, r // 14))
    elif class_name == "error_sign":
        # 异常牌：红圈内杂乱图形（模拟反向/篡改）
        cv2.circle(img, (cx, cy), r, RED, -1)
        cv2.circle(img, (cx, cy), int(r * 0.72), WHITE, -1)
        cv2.line(img, (cx - r, cy - r), (cx + r, cy + r), BLACK, max(3, r // 10))
        cv2.line(img, (cx + r, cy - r), (cx - r, cy + r), BLACK, max(3, r // 10))
    return img


def _draw_road_object(canvas: np.ndarray, class_name: str, size: int) -> None:
    """在画布上绘制道路元素（返回 bbox）。"""
    h, w = canvas.shape[:2]
    cx, cy = w // 2, h // 2
    if class_name == "pedestrian":
        cv2.circle(canvas, (cx, cy - size // 4), size // 6, BLACK, -1)
        cv2.rectangle(canvas, (cx - size // 8, cy), (cx + size // 8, cy + size // 2), BLACK, -1)
    elif class_name == "vehicle":
        cv2.rectangle(canvas, (cx - size // 2, cy - size // 3),
                      (cx + size // 2, cy + size // 3), BLUE, -1)
        cv2.rectangle(canvas, (cx - size // 4, cy - size // 2),
                      (cx + size // 4, cy - size // 6), BLUE, -1)
    elif class_name == "bicycle":
        cv2.circle(canvas, (cx - size // 4, cy + size // 4), size // 4, BLACK, 2)
        cv2.circle(canvas, (cx + size // 4, cy + size // 4), size // 4, BLACK, 2)
        cv2.line(canvas, (cx - size // 4, cy + size // 4), (cx, cy - size // 4), BLACK, 2)
    elif class_name == "zebra_crossing":
        for i in range(5):
            x0 = cx - size // 2 + i * size // 5
            cv2.rectangle(canvas, (x0, cy - size // 4), (x0 + size // 8, cy + size // 4), WHITE, -1)
    elif class_name.startswith("traffic_light"):
        cv2.rectangle(canvas, (cx - size // 4, cy - size // 2),
                      (cx + size // 4, cy + size // 2), DARK, -1)
        color = {"red": RED, "green": GREEN, "yellow": (0, 200, 220)}.get(
            class_name.replace("traffic_light_", ""), (80, 80, 80))
        cv2.circle(canvas, (cx, cy), size // 6, color, -1)


def _make_background(rng: np.random.Generator) -> np.ndarray:
    """生成道路背景：灰路面 + 天空渐变 + 随机噪声。"""
    h, w = 640, 640
    img = np.zeros((h, w, 3), dtype=np.uint8)
    horizon = int(h * 0.55)
    # 天空
    for y in range(horizon):
        t = y / horizon
        img[y, :] = (int(200 - 60 * t), int(180 - 40 * t), int(120 - 20 * t))
    # 路面
    img[horizon:, :] = (90, 90, 95)
    # 车道线
    for x in range(w // 2 - 10, w // 2 + 10):
        for y in range(horizon, h, 40):
            img[y:y + 20, x] = (200, 200, 200)
    # 噪声
    noise = rng.normal(0, 6, img.shape).astype(np.int16)
    return np.clip(img.astype(np.int16) + noise, 0, 255).astype(np.uint8)


def _place_object(bg: np.ndarray, patch: np.ndarray, rng: np.random.Generator) -> tuple[int, int, int, int]:
    """把对象贴到背景随机位置，返回 (x1, y1, x2, y2)。"""
    h, w = bg.shape[:2]
    ph, pw = patch.shape[:2]
    x1 = rng.integers(0, max(1, w - pw))
    y1 = rng.integers(int(h * 0.3), max(int(h * 0.3) + 1, h - ph))
    x2, y2 = x1 + pw, y1 + ph
    # 简单 alpha 混合边缘，避免生硬
    roi = bg[y1:y2, x1:x2]
    bg[y1:y2, x1:x2] = patch
    return x1, y1, x2, y2


def _yolo_line(bbox: tuple[int, int, int, int], class_id: int, img_w: int, img_h: int) -> str:
    x1, y1, x2, y2 = bbox
    cx = (x1 + x2) / 2 / img_w
    cy = (y1 + y2) / 2 / img_h
    w = (x2 - x1) / img_w
    h = (y2 - y1) / img_h
    return f"{class_id} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}"


def generate(count: int, out_root: Path, seed: int = 42) -> None:
    rng = np.random.default_rng(seed)
    out_root = Path(out_root)
    # 每类至少出现，多余样本随机分配
    per_class = max(1, count // len(CLASS_NAMES))
    # 构建样本任务列表：保证 28 类均衡，再随机补足
    tasks: list[int] = []
    for cid in range(len(CLASS_NAMES)):
        tasks.extend([cid] * per_class)
    rng.shuffle(tasks)
    tasks = tasks[:count]

    n = len(tasks)
    splits = {
        "train": tasks[: int(n * 0.7)],
        "val": tasks[int(n * 0.7): int(n * 0.9)],
        "test": tasks[int(n * 0.9):],
    }
    for split, items in splits.items():
        img_dir = out_root / "images" / split
        lbl_dir = out_root / "labels" / split
        img_dir.mkdir(parents=True, exist_ok=True)
        lbl_dir.mkdir(parents=True, exist_ok=True)
        for idx, cid in enumerate(items):
            bg = _make_background(rng)
            class_name = CLASS_NAMES[cid]
            if cid < 20:
                size = int(rng.integers(60, 140))
                patch = _draw_sign_patch(size, class_name)
                x1, y1, x2, y2 = _place_object(bg, patch, rng)
            else:
                size = int(rng.integers(60, 160))
                # 道路元素画在路面区域
                cx = int(rng.integers(80, 560))
                cy = int(rng.integers(420, 600))
                _draw_road_object(bg, class_name, size)
                x1, y1, x2, y2 = cx - size // 2, cy - size // 2, cx + size // 2, cy + size // 2
            h, w = bg.shape[:2]
            line = _yolo_line((x1, y1, x2, y2), cid, w, h)
            stem = f"{split}_{idx:06d}"
            cv2.imwrite(str(img_dir / f"{stem}.jpg"), bg)
            (lbl_dir / f"{stem}.txt").write_text(line + "\n", encoding="utf-8")
        print(f"{split}: {len(items)} 张")

    print(f"完成，输出目录：{out_root}")
    print(f"共 {n} 张，覆盖 {len(CLASS_NAMES)} 类（每类约 {per_class} 张）")


def main() -> None:
    parser = argparse.ArgumentParser(description="生成合成交通标识检测数据")
    parser.add_argument("--count", type=int, default=800, help="总样本数")
    parser.add_argument("--out", type=Path, default=Path("dataset/yolo"))
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()
    generate(args.count, args.out, args.seed)


if __name__ == "__main__":
    main()
