"""服务层：检测业务编排，不依赖 HTTP 请求/响应对象。"""
from __future__ import annotations

import logging
import uuid
from dataclasses import dataclass, field
from datetime import datetime, timedelta
from pathlib import Path

from ..config import get_settings
from ..errors import TaskNotFoundError
from .analysis import build_analysis, report_to_dict
from .categories import GROUP_BY_NAME, LABEL_BY_NAME, WARNING_CLASSES
from .repository import RawDetection, repository
from .schemas import Detection

logger = logging.getLogger(__name__)


@dataclass
class VideoTask:
    task_id: str
    status: str = "pending"
    progress: int = 0
    total_frames: int = 0
    detections: list[Detection] = field(default_factory=list)
    error: str | None = None
    created_at: datetime = field(default_factory=datetime.utcnow)


class DetectionService:
    def __init__(self):
        self._tasks: dict[str, VideoTask] = {}

    @staticmethod
    def _to_schema(raw: list[RawDetection]) -> list[Detection]:
        return [
            Detection(
                class_id=d.class_id,
                class_name=d.class_name,
                confidence=round(d.confidence, 4),
                bbox=[round(v, 2) for v in d.bbox],
                is_warning=d.class_name in WARNING_CLASSES,
                label=LABEL_BY_NAME.get(d.class_name, d.class_name),
                group=GROUP_BY_NAME.get(d.class_name, "sign"),
            )
            for d in raw
        ]

    def detect_image(self, image_bytes: bytes) -> dict:
        # TTA 开关由 repository.detect 内部统一兜底（augment=tta or settings.tta_enabled），
        # service 层无需再透传；未来 controller 若需按请求覆盖，可直接传 tta 给 detect()。
        raw, elapsed = repository.detect(image_bytes)
        detections = self._to_schema(raw)
        return {
            "detections": detections,
            "inference_ms": round(elapsed, 2),
            "warning_count": sum(d.is_warning for d in detections),
        }

    def detect_frame(self, image_bytes: bytes, frame_id: int = 0) -> dict:
        """实时视频帧检测：复用图片检测逻辑，附加帧 ID 便于前端匹配。"""
        data = self.detect_image(image_bytes)
        return {"frame_id": frame_id, **data}

    def analyze_detections(self, detections: list[dict]) -> dict:
        """基于检测结果生成结构化分析报告。"""
        # 将 dict 列表转为 Detection schema，复用 is_warning 语义
        items = [Detection(**d) for d in detections]
        report = build_analysis(items)
        return report_to_dict(report)

    def create_video_task(self, video_bytes: bytes, filename: str) -> str:
        task_id = str(uuid.uuid4())
        task = VideoTask(task_id=task_id, status="pending")
        self._tasks[task_id] = task
        # 用后台线程逐帧推理。生产环境应换成独立 worker + 死信队列。
        import threading

        def worker():
            try:
                task.status = "processing"
                import cv2
                import numpy as np

                array = np.frombuffer(video_bytes, dtype=np.uint8)
                temp_path = f"/tmp/{task_id}_{filename}"
                with open(temp_path, "wb") as f:
                    f.write(array)
                capture = cv2.VideoCapture(temp_path)
                task.total_frames = int(capture.get(cv2.CAP_PROP_FRAME_COUNT)) or 0
                frame_index = 0
                try:
                    while True:
                        ok, frame = capture.read()
                        if not ok:
                            break
                        ok_buf, buf = cv2.imencode(".jpg", frame)
                        if ok_buf:
                            raw, _ = repository.detect(buf.tobytes())
                            task.detections.extend(self._to_schema(raw))
                        frame_index += 1
                        task.progress = frame_index
                finally:
                    capture.release()
                    Path(temp_path).unlink(missing_ok=True)
                task.status = "completed"
            except Exception as exc:  # noqa: BLE001
                logger.exception("视频检测任务失败：%s", task_id)
                task.status = "failed"
                task.error = str(exc)

        threading.Thread(target=worker, daemon=True).start()
        return task_id

    def get_task(self, task_id: str) -> dict:
        self._cleanup()
        task = self._tasks.get(task_id)
        if task is None:
            raise TaskNotFoundError()
        return {
            "task_id": task.task_id,
            "status": task.status,
            "progress": task.progress,
            "total_frames": task.total_frames,
            "warning_count": sum(d.is_warning for d in task.detections),
            "detections": [d.model_dump() for d in task.detections],
            "error": task.error,
        }

    def _cleanup(self) -> None:
        ttl = timedelta(seconds=get_settings().video_task_ttl_seconds)
        now = datetime.utcnow()
        expired = [k for k, v in self._tasks.items() if now - v.created_at > ttl]
        for key in expired:
            self._tasks.pop(key, None)


service = DetectionService()
