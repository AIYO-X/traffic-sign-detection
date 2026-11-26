"""检测模块的 Pydantic 模型，前后端共享的响应契约。"""
from __future__ import annotations

from typing import Literal

from pydantic import BaseModel, Field


class Detection(BaseModel):
    class_id: int
    class_name: str
    confidence: float = Field(ge=0.0, le=1.0)
    bbox: list[float] = Field(min_length=4, max_length=4, description="[x1, y1, x2, y2]")
    is_warning: bool = False
    label: str = ""  # 中文名（后端由 categories 填充）
    group: str = "sign"  # sign | road


class DetectionData(BaseModel):
    detections: list[Detection]
    inference_ms: float
    warning_count: int


class DetectionResponse(BaseModel):
    request_id: str
    data: DetectionData


class RealtimeData(BaseModel):
    frame_id: int
    detections: list[Detection]
    inference_ms: float
    warning_count: int


class RealtimeResponse(BaseModel):
    request_id: str
    data: RealtimeData


class VideoTaskResponse(BaseModel):
    request_id: str
    data: dict


class AnalysisRequest(BaseModel):
    """分析请求：传入前端已有的检测结果列表。"""

    detections: list[Detection]


class AnalysisResponse(BaseModel):
    request_id: str
    data: dict


class ErrorDetail(BaseModel):
    code: str
    message: str
    details: object = None


class ErrorResponse(BaseModel):
    request_id: str
    error: ErrorDetail


TaskStatus = Literal["pending", "processing", "completed", "failed"]
