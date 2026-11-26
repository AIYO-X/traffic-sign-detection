#!/usr/bin/env python3
"""场景化模型评估与错误案例分析（YOLO11）。

将测试集按场景组织为独立小数据集后，逐场景统计 mAP/Precision/Recall 与各类 AP，
并导出低置信度/漏检样本清单，辅助撰写评估报告。

每个场景目录结构（images 与 labels 同名对应）：
  dataset/yolo/scenarios/
  ├── normal/images/*.jpg        normal/labels/*.txt
  ├── complex_background/...
  ├── varying_light/...
  └── occlusion/...

脚本会为每个场景动态生成临时 data.yaml 并调用 model.val()，因此指标是真实计算的。

用法：
  python evaluate_scenarios.py --data configs/data.yaml \
      --weights runs/detect/e1_baseline/weights/best.pt \
      --scenarios-root ../dataset/yolo/scenarios --out reports
"""
from __future__ import annotations

import argparse
import json
from pathlib import Path

import yaml
from ultralytics import YOLO

SCENARIO_DIRS = ["normal", "complex_background", "varying_light", "occlusion"]


def load_class_names(data_yaml: Path) -> list[str]:
    config = yaml.safe_load(data_yaml.read_text(encoding="utf-8"))
    return config["names"]


def make_temp_yaml(scenario_dir: Path, names: list[str], out_dir: Path) -> Path:
    cfg = {
        "path": str(scenario_dir.resolve()),
        "val": "images",
        "nc": len(names),
        "names": names,
    }
    out_dir.mkdir(parents=True, exist_ok=True)
    path = out_dir / f"_data_{scenario_dir.name}.yaml"
    path.write_text(yaml.safe_dump(cfg, allow_unicode=True), encoding="utf-8")
    return path


def evaluate_scenario(model: YOLO, scenario_dir: Path, names: list[str], tmp_dir: Path) -> dict | None:
    images = scenario_dir / "images"
    labels = scenario_dir / "labels"
    if not images.exists() or not any(images.glob("*.*")) or not labels.exists():
        return None
    temp_yaml = make_temp_yaml(scenario_dir, names, tmp_dir)
    metrics = model.val(data=str(temp_yaml), split="val", verbose=False, plots=False)
    box = metrics.box
    return {
        "scenario": scenario_dir.name,
        "image_count": len(list(images.glob("*.*"))),
        "map50": round(float(box.map50), 4),
        "map50_95": round(float(box.map), 4),
        "precision": round(float(box.mp), 4),
        "recall": round(float(box.mr), 4),
        "per_class_ap": {
            names[i]: round(float(box.ap[i]), 4) for i in range(len(names))
        },
    }


def export_error_cases(model: YOLO, scenario_dir: Path, out_dir: Path) -> dict:
    """导出低置信度与疑似漏检样本，供人工分析。"""
    images = scenario_dir / "images"
    if not images.exists():
        return {}
    results = model.predict(source=str(images), conf=0.25, verbose=False)
    low_conf, no_detection = [], []
    for result in results:
        name = Path(result.path).name
        if len(result.boxes) == 0:
            no_detection.append({"image": name, "reason": "no_detection"})
            continue
        for box in result.boxes:
            conf = round(float(box.conf.item()), 4)
            if conf < 0.5:
                low_conf.append({
                    "image": name,
                    "class": model.names[int(box.cls.item())],
                    "confidence": conf,
                })
    out_dir.mkdir(parents=True, exist_ok=True)
    (out_dir / "error_cases.json").write_text(
        json.dumps({
            "low_confidence": low_conf,
            "no_detection": no_detection,
            "analysis_hint": [
                "误检：相似图案（圆形禁令 vs 限速）、背景纹理、异常样本合成痕迹",
                "漏检：小目标像素不足、严重遮挡、极端光照导致特征丢失",
                "优化：补充难例样本、调整置信度阈值、提高输入分辨率、改进异常样本真实性",
            ],
        }, ensure_ascii=False, indent=2),
        encoding="utf-8",
    )
    return {"low_confidence_count": len(low_conf), "no_detection_count": len(no_detection)}


def main() -> None:
    parser = argparse.ArgumentParser(description="YOLO11 场景化评估与错误案例分析")
    parser.add_argument("--data", type=Path, default=Path("configs/data.yaml"))
    parser.add_argument("--weights", type=Path, required=True)
    parser.add_argument("--scenarios-root", type=Path, default=Path("../dataset/yolo/scenarios"))
    parser.add_argument("--out", type=Path, default=Path("reports"))
    args = parser.parse_args()

    if not args.weights.exists():
        raise SystemExit(f"权重文件不存在：{args.weights}")
    if not args.data.exists():
        raise SystemExit(f"数据集配置不存在：{args.data}")

    names = load_class_names(args.data)
    model = YOLO(str(args.weights))
    tmp_dir = args.out / "_tmp"
    report = {"model": str(args.weights), "scenarios": [], "error_cases": {}}

    for name in SCENARIO_DIRS:
        scenario_dir = args.scenarios_root / name
        row = evaluate_scenario(model, scenario_dir, names, tmp_dir)
        if row:
            report["scenarios"].append(row)
            print(f"{name}: mAP50={row['map50']:.4f}  P={row['precision']:.4f}  R={row['recall']:.4f}  ({row['image_count']}张)")
            report["error_cases"][name] = export_error_cases(model, scenario_dir, args.out)
        else:
            print(f"跳过 {name}（目录不完整，需含 images/ 与 labels/）")

    args.out.mkdir(parents=True, exist_ok=True)
    out_path = args.out / "scenario_evaluation.json"
    out_path.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"评估报告已写入 {out_path}")


if __name__ == "__main__":
    main()
