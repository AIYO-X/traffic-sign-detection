"""仓储层：封装 YOLO 模型加载与推理，对上只暴露 detect 接口。

替换模型实现（如换成 ONNX Runtime）只需修改本文件，不影响 service/controller。
"""
from __future__ import annotations

import logging
import threading
import time
from dataclasses import dataclass
from pathlib import Path

import cv2
import numpy as np

from ..config import get_settings
from ..errors import InferenceError, ModelNotReadyError
from .categories import CLASS_NAMES

logger = logging.getLogger(__name__)


@dataclass
class RawDetection:
    class_id: int
    class_name: str
    confidence: float
    bbox: tuple[float, float, float, float]


# COCO 80 类模型类别名 -> 项目类别名（演示阶段复用 yolo11n.pt 的 COCO 能力）。
# 说明：COCO 无法区分红绿灯状态，故 "traffic light" 归为红灯（最常见的安全关键态），
# 真实红绿黄/熄灭状态需待道路元素数据到位后由专用模型输出。
COCO_TO_PROJECT: dict[str, str] = {
    "person": "pedestrian",
    "car": "vehicle",
    "bicycle": "bicycle",
    "motorcycle": "bicycle",
    "bus": "vehicle",
    "truck": "vehicle",
    "traffic light": "traffic_light_red",
}


class YoloRepository:
    """YOLO 推理仓储：线程安全地懒加载模型并提供检测能力。"""

    def __init__(self) -> None:
        self._model = None
        self._lock = threading.Lock()
        self._loaded_path: str | None = None
        self._model_names: list[str] = []
        self._names_match_project = False
        self._looks_like_coco = False

    def load(self) -> None:
        settings = get_settings()
        model_path = Path(settings.model_path)
        if not model_path.exists():
            logger.warning("模型权重不存在，服务以未就绪状态启动：%s", model_path)
            return
        with self._lock:
            if self._model is None:
                from ultralytics import YOLO

                self._model = YOLO(str(model_path))
                self._loaded_path = str(model_path)
                self._cache_name_strategy()
                logger.info("模型加载完成：%s", model_path)

    def _cache_name_strategy(self) -> None:
        """加载后缓存模型类别名，用于运行时名称重映射策略判断。"""
        names = self._model.names
        if isinstance(names, dict):
            name_values = [names[index] for index in sorted(names)]
        elif isinstance(names, (list, tuple)):
            name_values = [str(name) for name in names]
        else:
            name_values = []
        self._model_names = name_values
        self._names_match_project = name_values == CLASS_NAMES
        self._looks_like_coco = any(name in COCO_TO_PROJECT for name in name_values)

    @property
    def ready(self) -> bool:
        return self._model is not None

    @property
    def model_info(self) -> str:
        return self._loaded_path or "not-loaded"

    def detect(self, image_bytes: bytes, tta: bool = False) -> tuple[list[RawDetection], float]:
        """对单张图片执行推理，返回 (检测列表, 耗时毫秒)。

        精度提升全部通过 ultralytics 原生 predict 参数完成：
          - conf / iou  ：全局置信度与 NMS IoU 阈值；
          - max_det    ：每图最大检测框数；
          - agnostic_nms：类无关 NMS（缓解相近类别空间重叠误删）；
          - augment    ：测试时增强（TTA），复用原生 3 分支（3 尺度 × 翻转）融合去重。

        Args:
            image_bytes: JPEG/PNG 等编码的图片字节。
            tta: 是否开启测试时增强；与配置 tta_enabled 取或，任一为真即开启。
        """
        if not self.ready:
            raise ModelNotReadyError()

        array = np.frombuffer(image_bytes, dtype=np.uint8)
        image = cv2.imdecode(array, cv2.IMREAD_COLOR)
        if image is None:
            raise InferenceError("图片内容无法解析")

        settings = get_settings()
        started = time.perf_counter()
        try:
            with self._lock:
                results = self._model.predict(
                    image,
                    conf=settings.conf_threshold,
                    iou=settings.iou_threshold,
                    max_det=settings.max_det,
                    agnostic_nms=settings.agnostic_nms,
                    augment=tta or settings.tta_enabled,
                    device=settings.device,
                    verbose=False,
                )
        except Exception as exc:  # noqa: BLE001 - 统一转为类型化错误
            logger.exception("模型推理失败")
            raise InferenceError(str(exc)) from exc
        elapsed_ms = (time.perf_counter() - started) * 1000

        return self._to_detections(results[0]), elapsed_ms

    def _to_detections(self, result) -> list[RawDetection]:
        """把 ultralytics Results 对象解析为 RawDetection 列表。"""
        names = result.names or {}
        detections: list[RawDetection] = []
        for box in result.boxes:
            cls_id = int(box.cls.item())
            conf = float(box.conf.item())
            raw_name = names.get(cls_id, str(cls_id))
            x1, y1, x2, y2 = (float(v) for v in box.xyxy[0].tolist())
            detections.append(
                RawDetection(
                    class_id=cls_id,
                    class_name=self._remap_name(raw_name),
                    confidence=conf,
                    bbox=(x1, y1, x2, y2),
                )
            )
        return detections

    def _remap_name(self, raw_name: str) -> str:
        """运行时类别名重映射，让演示阶段的 COCO 权重也能显示项目中文类别。

        策略由 NAME_MAP 配置决定：
          - none      ：原样返回。
          - coco_demo ：强制套用 COCO -> 项目映射。
          - auto      ：模型类别与项目 28 类一致则直接使用；否则若检测到
                        COCO 特征类别则套用映射，其余原样。
        """
        settings = get_settings()
        mode = settings.name_map
        if mode == "none":
            return raw_name
        if mode == "coco_demo":
            return COCO_TO_PROJECT.get(raw_name, raw_name)
        # auto
        if self._names_match_project:
            return raw_name
        if self._looks_like_coco:
            return COCO_TO_PROJECT.get(raw_name, raw_name)
        return raw_name


# 应用级单例
repository = YoloRepository()
