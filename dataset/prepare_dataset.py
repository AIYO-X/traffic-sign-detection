#!/usr/bin/env python3
"""公开交通标识数据集 -> YOLO 格式转换脚本。

支持数据源：
  - tt100k : 清华交通标志数据集（JSON 标注）
  - gtsdb  : 德国交通标志检测基准（.ppm 图像 + .txt 标注）

并构造 blank_sign / error_sign 两类异常样本，最后按 7:2:1 划分数据集。

道路元素（pedestrian / vehicle / bicycle / zebra_crossing / 红绿灯状态）不在本脚本
构造：TT100K / GTSDB 不含这些目标，请使用 COCO 子集（person/car/bicycle/traffic light）
或 BDD100K / Cityscapes / 人工标注补齐，详见 dataset/README.md。

用法：
  python dataset/prepare_dataset.py --source tt100k --raw ./raw/tt100k --out ./dataset/yolo
  python dataset/prepare_dataset.py --source gtsdb  --raw ./raw/gtsdb  --out ./dataset/yolo
"""
from __future__ import annotations

import argparse
import json
import random
import re
import shutil
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

# 与 training/configs/data.yaml 保持一致的类别顺序（28 类）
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
CLASS_TO_ID = {name: i for i, name in enumerate(CLASS_NAMES)}

# 用于构造 blank_sign / error_sign 的正常标识来源（排除其它/空白/异常类）
ANOMALY_SOURCE_CLASSES = {
    "speed_limit_20", "speed_limit_30", "speed_limit_50", "speed_limit_60",
    "speed_limit_80", "speed_limit_100", "speed_limit_120",
    "prohibitory_no_entry", "prohibitory_no_parking", "prohibitory_no_overtaking",
    "warning_curve", "warning_pedestrian", "mandatory_direction",
    "pedestrian_crossing", "stop", "yield", "roundabout",
}

_SPEED_BUCKETS: dict[int, str] = {
    20: "speed_limit_20",
    30: "speed_limit_30",
    50: "speed_limit_50",
    60: "speed_limit_60",
    80: "speed_limit_80",
    100: "speed_limit_100",
    120: "speed_limit_120",
}


def map_speed_limit(value: int) -> str:
    """把限速数值映射到最近的细分档；偏差 >15 km/h 时并入 other_sign。

    例如 GTSDB 的 70 km/h -> speed_limit_80；罕见值（如 5 / 10 / 15）-> other_sign。
    """
    if value in _SPEED_BUCKETS:
        return _SPEED_BUCKETS[value]
    nearest = min(_SPEED_BUCKETS, key=lambda key: (abs(key - value), key))
    return _SPEED_BUCKETS[nearest] if abs(nearest - value) <= 15 else "other_sign"


# TT100K 标签 -> 本项目类别名。
#
# TT100K 共 221 类，按语义归并到 28 类体系（标识部分 20 类）。分类规律：
#   pl*  = 限速（prohibitory speed limit），pl5~pl120 -> 7 档限速
#   il*  = 最低限速指示（il50~il110）-> mandatory_direction
#   pn/pne = 禁止驶入（no entry）
#   po   = 禁止超车（no overtaking）
#   p10/p11/p12/p26/p27 = 禁止停车（no parking/stopping）
#   ps   = 停车让行（stop）
#   pr*  = 环岛/圆形指示（roundabout）
#   pc   = 人行横道标志
#   w*   = 警告（warning），细分为弯道/行人，其余归 other_sign
#   i*/io/ip = 指示（informative），归入 mandatory_direction
#   ph*/pw* = 限高/限宽，pm* = 最低限速，均归 other_sign（未单独设类）
#   pa*  = 停车相关，归 other_sign
#
# 采用「精确映射 + 前缀兜底」策略：精确表覆盖高频/语义明确的类别，
# 兜底规则按前缀把剩余低频类别归入语义相近的既有类，保证不丢标。
TT100K_MAP = {
    # ---- 禁止驶入 ----
    "pn": "prohibitory_no_entry", "pne": "prohibitory_no_entry",
    "pn40": "prohibitory_no_entry", "pnl": "prohibitory_no_entry",
    "p13": "prohibitory_no_entry",
    # ---- 禁止超车 ----
    "po": "prohibitory_no_overtaking",
    # ---- 禁止停车 ----
    "p10": "prohibitory_no_parking", "p11": "prohibitory_no_parking",
    "p12": "prohibitory_no_parking",
    "p26": "prohibitory_no_parking", "p27": "prohibitory_no_parking",
    # ---- 停止 ----
    "ps": "stop",
    # ---- 人行横道 ----
    "pc": "pedestrian_crossing",
    # ---- 环岛（圆形指示） ----
    "pr40": "roundabout", "pr20": "roundabout", "pr30": "roundabout",
    "pr50": "roundabout", "pr60": "roundabout", "pr70": "roundabout",
    "pr80": "roundabout", "pr100": "roundabout", "pr10": "roundabout",
    "pr45": "roundabout",
    # ---- 警告：弯道 ----
    "w32": "warning_curve", "w55": "warning_curve", "w57": "warning_curve",
    "w59": "warning_curve", "w1": "warning_curve", "w13": "warning_curve",
    "w20": "warning_curve", "w21": "warning_curve", "w24": "warning_curve",
    "w3": "warning_curve", "w5": "warning_curve", "w8": "warning_curve",
    "w16": "warning_curve", "w18": "warning_curve", "w22": "warning_curve",
    "w34": "warning_curve", "w37": "warning_curve", "w41": "warning_curve",
    "w42": "warning_curve", "w43": "warning_curve", "w44": "warning_curve",
    "w45": "warning_curve", "w46": "warning_curve", "w47": "warning_curve",
    "w48": "warning_curve", "w49": "warning_curve", "w50": "warning_curve",
    "w58": "warning_curve", "w60": "warning_curve", "w66": "warning_curve",
    # ---- 警告：行人 ----
    "wo": "warning_pedestrian", "w56": "warning_pedestrian",
    "w62": "warning_pedestrian", "w63": "warning_pedestrian",
}

# 兜底映射：按前缀把剩余类别归入语义相近的既有类（保证不漏标）。
# 顺序很重要：更具体的前缀应排在更宽泛的前缀之前。
_TT100K_FALLBACK = [
    ("pl", lambda tag: None),          # 由 _SPEED_TAG_RE 处理
    ("il", lambda tag: "mandatory_direction"),  # 最低限速指示
    ("i", lambda tag: "mandatory_direction"),   # 指示类 i1~i15 / io / ip
    ("w", lambda tag: "other_sign"),           # 其余警告类
    ("p", lambda tag: "other_sign"),           # 其余禁止类
    ("ph", lambda tag: "other_sign"),          # 限高
    ("pw", lambda tag: "other_sign"),          # 限宽
    ("pm", lambda tag: "other_sign"),          # 最低限速（解除）
    ("pa", lambda tag: "other_sign"),          # 停车相关
]

# TT100K 的限速标签：pl 开头 + 数字 -> 7 档限速
_SPEED_TAG_RE = re.compile(r"^pl(\d+)$")


def map_tt100k_tag(tag: str) -> str | None:
    """把 TT100K 标签映射为本项目类别名；完全无法识别时返回 None（丢弃）。"""
    if not tag:
        return None
    mapped = TT100K_MAP.get(tag)
    if mapped is not None:
        return mapped
    # 限速 pl5~pl120 -> 最近档位
    match = _SPEED_TAG_RE.match(tag)
    if match:
        return map_speed_limit(int(match.group(1)))
    # 前缀兜底
    for prefix, fn in _TT100K_FALLBACK:
        if tag.startswith(prefix):
            return fn(tag)
    return None


# GTSDB 官方类别 ID（0~42）-> 本项目类别名；无法细分或语义不明确的并入 other_sign。
GTSDB_MAP = {
    0: "speed_limit_20",
    1: "speed_limit_30",
    2: "speed_limit_50",
    3: "speed_limit_60",
    4: "speed_limit_80",  # 70 km/h -> 最近档 80
    5: "speed_limit_80",
    6: "speed_limit_80",  # 解除 80 标志，仍归 80
    7: "speed_limit_100",
    8: "speed_limit_120",
    9: "prohibitory_no_overtaking",
    10: "prohibitory_no_overtaking",  # 禁止货车超车
    11: "other_sign",                 # 下一路口优先
    12: "mandatory_direction",        # 优先道路
    13: "yield",
    14: "stop",
    15: "prohibitory_no_entry",       # 禁止通行
    16: "prohibitory_no_entry",       # 禁止货车
    17: "prohibitory_no_entry",       # 禁止驶入
    18: "warning_curve",              # 危险
    19: "warning_curve",              # 左弯
    20: "warning_curve",              # 右弯
    21: "warning_curve",              # 连续弯道
    22: "other_sign",                 # 颠簸
    23: "other_sign",                 # 湿滑
    24: "other_sign",                 # 道路变窄
    25: "other_sign",                 # 施工
    26: "traffic_light_red",          # 信号灯（状态未知，默认红灯）
    27: "warning_pedestrian",         # 注意行人 / 人行横道警告
    28: "warning_pedestrian",         # 注意儿童
    29: "warning_pedestrian",         # 注意非机动车
    30: "other_sign",                 # 冰雪
    31: "other_sign",                 # 野生动物
    32: "other_sign",                 # 解除限速
    33: "mandatory_direction",        # 右转
    34: "mandatory_direction",        # 左转
    35: "mandatory_direction",        # 直行
    36: "mandatory_direction",        # 直行或右转
    37: "mandatory_direction",        # 直行或左转
    38: "mandatory_direction",        # 靠右
    39: "mandatory_direction",        # 靠左
    40: "roundabout",
    41: "other_sign",                 # 解除禁止超车
    42: "other_sign",                 # 解除禁止货车超车
}


@dataclass
class Record:
    image_path: Path
    bbox: tuple[float, float, float, float]  # x1, y1, x2, y2
    class_name: str


def yolo_line(bbox: tuple[float, float, float, float], class_name: str,
              img_w: int, img_h: int) -> str:
    x1, y1, x2, y2 = bbox
    cx = (x1 + x2) / 2 / img_w
    cy = (y1 + y2) / 2 / img_h
    w = (x2 - x1) / img_w
    h = (y2 - y1) / img_h
    return f"{CLASS_TO_ID[class_name]} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}"


def parse_tt100k(raw: Path) -> list[Record]:
    """解析 TT100K 的 annotations.json。

    annotations.json 结构（官方格式）：
      {
        "types": ["i1", "i10", ..., "ph2.6"],   # 221 个类别名
        "imgs": {
          "32770": {"path": "other/32770.jpg", "id": 32770, "objects": [
              {"category": "pl50", "bbox": {"xmin", "ymin", "xmax", "ymax"}}
          ]}
        }
      }

    图片文件按 path 字段散落在 raw/ 下的 train/、test/、other/ 等子目录，
    或由魔搭镜像拆分为 train.zip / test.zip / validation.zip 解压后统一放在 raw/。
    这里以 `raw / meta["path"]` 定位图片；bbox 为绝对像素坐标 (xmin,ymin,xmax,ymax)。
    """
    ann_path = raw / "annotations.json"
    if not ann_path.exists():
        raise FileNotFoundError(f"未找到 TT100K 标注文件：{ann_path}")
    data = json.loads(ann_path.read_text(encoding="utf-8"))
    records: list[Record] = []
    skipped_missing = 0
    # 预建「图片 id -> 实际路径」索引，兼容两种目录组织：
    #   1. 官方结构：raw/train/xxx.jpg、raw/test/xxx.jpg、raw/other/xxx.jpg（path 字段直接可用）
    #   2. 魔搭镜像：raw/train|test|validation/{id}.jpg（按 id 平铺，path 字段前缀不可用）
    id_to_path: dict[str, Path] = {}
    for ext in ("*.jpg", "*.png", "*.jpeg"):
        for p in raw.rglob(ext):
            id_to_path[p.stem] = p
    for img_id, meta in data.get("imgs", {}).items():
        rel = meta.get("path", "")
        img_path = raw / rel if rel else None
        if img_path is None or not img_path.exists():
            img_path = id_to_path.get(str(img_id))
        if img_path is None or not img_path.exists():
            skipped_missing += 1
            continue
        for obj in meta.get("objects", []):
            tag = obj.get("category", "")
            mapped = map_tt100k_tag(tag)
            if mapped is None:
                continue
            bbox = obj.get("bbox", {})
            x1 = float(bbox.get("xmin", 0))
            y1 = float(bbox.get("ymin", 0))
            x2 = float(bbox.get("xmax", 0))
            y2 = float(bbox.get("ymax", 0))
            if x2 <= x1 or y2 <= y1:
                continue
            records.append(Record(img_path, (x1, y1, x2, y2), mapped))
    if skipped_missing:
        print(f"提示：{skipped_missing} 张图片文件未找到（请确认图片已解压到 --raw 目录）")
    return records


def parse_gtsdb(raw: Path) -> list[Record]:
    """解析 GTSDB 标注，兼容两种格式：

    1. 官方集中标注 `gt.txt`：分号分隔，每行 `filename.ppm;x1;y1;x2;y2;classid`。
    2. 同名 `.txt` 标注（空格分隔，`classid x1 y1 x2 y2`），便于自定义子集扩展。

    图像为同名 `.ppm` 文件，与标注文件同目录（或 gt.txt 所在目录）。
    """
    records: list[Record] = []

    # 优先解析官方集中标注 gt.txt（GTSDB 原始发布格式）
    gt_file = raw / "gt.txt"
    if gt_file.exists():
        for line in gt_file.read_text(encoding="utf-8").splitlines():
            line = line.strip()
            if not line:
                continue
            # 分号分隔：filename;x1;y1;x2;y2;classid（首行可能为表头）
            parts = line.split(";")
            if len(parts) != 6:
                continue
            fname, *coords, class_str = parts
            try:
                class_id = int(class_str.strip())
            except ValueError:
                continue  # 跳过表头或非法行
            mapped = GTSDB_MAP.get(class_id)
            if mapped is None:
                continue
            x1, y1, x2, y2 = map(float, coords)
            img_path = raw / fname.strip()
            if img_path.exists():
                records.append(Record(img_path, (x1, y1, x2, y2), mapped))
        return records

    # 回退：同名 .txt 标注（空格分隔）
    for ann_path in sorted(raw.rglob("*.txt")):
        img_path = ann_path.with_suffix(".ppm")
        if not img_path.exists():
            continue
        for line in ann_path.read_text(encoding="utf-8").splitlines():
            parts = line.strip().split()
            if len(parts) < 5:
                continue
            class_id = int(parts[0])
            mapped = GTSDB_MAP.get(class_id)
            if mapped is None:
                continue
            x1, y1, x2, y2 = map(float, parts[1:5])
            records.append(Record(img_path, (x1, y1, x2, y2), mapped))
    return records


def _crop_with_padding(image: np.ndarray, bbox: tuple[float, float, float, float],
                       pad: float = 0.05) -> tuple[np.ndarray, tuple[int, int, int, int]]:
    h, w = image.shape[:2]
    x1, y1, x2, y2 = bbox
    pw, ph = (x2 - x1) * pad, (y2 - y1) * pad
    nx1, ny1 = max(0, int(x1 - pw)), max(0, int(y1 - ph))
    nx2, ny2 = min(w, int(x2 + pw)), min(h, int(y2 + ph))
    return image[ny1:ny2, nx1:nx2], (nx1, ny1, nx2, ny2)


def construct_blank_sign(image: np.ndarray, bbox: tuple[float, float, float, float],
                         rng: np.random.Generator) -> np.ndarray:
    """构造空白标识：擦除牌面内容，保留边框与杆件，叠加轻微噪声。"""
    out = image.copy()
    x1, y1, x2, y2 = map(int, bbox)
    roi = out[y1:y2, x1:x2]
    if roi.size == 0:
        return out
    # 用牌面主色填充模拟空白牌面
    color = np.median(roi.reshape(-1, 3), axis=0).astype(np.uint8)
    roi[:] = color
    noise = rng.normal(0, 6, roi.shape).astype(np.int16)
    out[y1:y2, x1:x2] = np.clip(roi.astype(np.int16) + noise, 0, 255).astype(np.uint8)
    return out


def construct_error_sign(image: np.ndarray, bbox: tuple[float, float, float, float],
                         rng: np.random.Generator) -> np.ndarray:
    """构造错误标识：水平翻转牌面 + 局部涂抹，模拟反向安装/篡改。"""
    out = image.copy()
    x1, y1, x2, y2 = map(int, bbox)
    roi = out[y1:y2, x1:x2]
    if roi.size == 0:
        return out
    flipped = np.fliplr(roi).copy()
    # 随机涂抹一块区域
    if rng.random() < 0.7:
        fh, fw = flipped.shape[:2]
        sx1, sx2 = int(fw * 0.2), int(fw * 0.6)
        sy1, sy2 = int(fh * 0.25), int(fh * 0.55)
        flipped[sy1:sy2, sx1:sx2] = np.median(flipped.reshape(-1, 3), axis=0).astype(np.uint8)
    out[y1:y2, x1:x2] = flipped
    return out


def build_anomaly_samples(records: list[Record], out_root: Path, rng: np.random.Generator,
                          max_per_class: int = 400) -> list[Record]:
    """从正常标识样本中构造 blank_sign / error_sign 样本。"""
    candidates = [r for r in records if r.class_name in ANOMALY_SOURCE_CLASSES]
    rng.shuffle(candidates)
    created: list[Record] = []
    counts = {"blank_sign": 0, "error_sign": 0}
    for rec in candidates:
        if all(c >= max_per_class for c in counts.values()):
            break
        image = cv2.imread(str(rec.image_path))
        if image is None:
            continue
        target = "blank_sign" if counts["blank_sign"] <= counts["error_sign"] else "error_sign"
        if counts[target] >= max_per_class:
            continue
        new_image = (construct_blank_sign(image, rec.bbox, rng) if target == "blank_sign"
                     else construct_error_sign(image, rec.bbox, rng))
        name = f"{target}_{counts[target]:05d}.jpg"
        save_path = out_root / "_anomaly_cache" / name
        save_path.parent.mkdir(parents=True, exist_ok=True)
        cv2.imwrite(str(save_path), new_image)
        created.append(Record(save_path, rec.bbox, target))
        counts[target] += 1
    print(f"构造异常样本：{counts}")
    return created


def write_yolo(records: list[Record], out_root: Path, seed: int = 42) -> None:
    """划分数据集并写出 YOLO 格式标签。"""
    rng = random.Random(seed)
    rng.shuffle(records)
    n = len(records)
    splits = {"train": records[: int(n * 0.7)],
              "val": records[int(n * 0.7): int(n * 0.9)],
              "test": records[int(n * 0.9):]}
    for split, items in splits.items():
        img_dir = out_root / "images" / split
        lbl_dir = out_root / "labels" / split
        img_dir.mkdir(parents=True, exist_ok=True)
        lbl_dir.mkdir(parents=True, exist_ok=True)
        for idx, rec in enumerate(items):
            dst_img = img_dir / f"{split}_{idx:06d}.jpg"
            shutil.copyfile(rec.image_path, dst_img)
            image = cv2.imread(str(dst_img))
            if image is None:
                dst_img.unlink(missing_ok=True)
                continue
            h, w = image.shape[:2]
            line = yolo_line(rec.bbox, rec.class_name, w, h)
            (lbl_dir / f"{split}_{idx:06d}.txt").write_text(line + "\n", encoding="utf-8")
        print(f"{split}: {len(items)} 张")


def main() -> None:
    parser = argparse.ArgumentParser(description="交通标识数据集 -> YOLO 格式")
    parser.add_argument("--source", choices=["tt100k", "gtsdb"], required=True)
    parser.add_argument("--raw", type=Path, required=True, help="原始数据集根目录")
    parser.add_argument("--out", type=Path, default=Path("dataset/yolo"))
    parser.add_argument("--no-anomaly", action="store_true", help="跳过空白/错误样本构造")
    parser.add_argument("--seed", type=int, default=42)
    args = parser.parse_args()

    np.random.seed(args.seed)
    rng = np.random.default_rng(args.seed)
    records = (parse_tt100k(args.raw) if args.source == "tt100k"
               else parse_gtsdb(args.raw))
    print(f"解析到 {len(records)} 条标注")
    if not records:
        raise SystemExit("没有解析到有效标注，请检查 --raw 路径与数据格式")

    if not args.no_anomaly:
        records += build_anomaly_samples(records, args.out, rng)

    # 注意：道路元素（行人/车辆/非机动车/斑马线/红绿灯状态）不在本脚本构造，
    # 请按 dataset/README.md 的指引使用 COCO 子集或真实道路数据补齐标注。
    write_yolo(records, args.out, args.seed)
    print(f"完成，输出目录：{args.out}")


if __name__ == "__main__":
    main()
