"""控制器层：解析请求、边界校验、调用 service、格式化响应。"""
from __future__ import annotations

import logging

from fastapi import APIRouter, Body, File, Form, UploadFile

from ..config import get_settings
from ..errors import FileTooLargeError, InvalidFileTypeError
from ..logging import request_id_var
from .schemas import (
    AnalysisRequest,
    AnalysisResponse,
    DetectionResponse,
    RealtimeResponse,
    VideoTaskResponse,
)
from .service import service

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/v1/detections", tags=["detections"])

IMAGE_TYPES = {"image/jpeg", "image/png", "image/bmp", "image/webp"}
VIDEO_TYPES = {"video/mp4", "video/avi", "video/x-msvideo", "video/quicktime", "video/webm"}


def _check_file(file: UploadFile, allowed: set[str]) -> bytes:
    if file.content_type not in allowed:
        raise InvalidFileTypeError(f"不支持的文件类型：{file.content_type}")
    content = file.file.read()
    if len(content) > get_settings().max_upload_bytes:
        raise FileTooLargeError()
    if not content:
        raise InvalidFileTypeError("文件为空")
    return content


@router.post("/image", response_model=DetectionResponse)
async def detect_image(file: UploadFile = File(...)):
    content = _check_file(file, IMAGE_TYPES)
    data = service.detect_image(content)
    return DetectionResponse(request_id=request_id_var.get(), data=data)  # type: ignore[arg-type]


@router.post("/realtime", response_model=RealtimeResponse)
async def detect_realtime(
    file: UploadFile = File(...),
    frame_id: int = Form(default=0, ge=0),
):
    """实时摄像头帧检测：单帧同步推理，返回带帧 ID 的检测结果。"""
    content = _check_file(file, IMAGE_TYPES)
    data = service.detect_frame(content, frame_id)
    return RealtimeResponse(request_id=request_id_var.get(), data=data)  # type: ignore[arg-type]


@router.post("/video", response_model=VideoTaskResponse)
async def detect_video(file: UploadFile = File(...)):
    content = _check_file(file, VIDEO_TYPES)
    task_id = service.create_video_task(content, file.filename or "video.mp4")
    return VideoTaskResponse(request_id=request_id_var.get(), data={"task_id": task_id})


@router.get("/tasks/{task_id}", response_model=VideoTaskResponse)
async def get_task(task_id: str):
    return VideoTaskResponse(request_id=request_id_var.get(), data=service.get_task(task_id))


@router.post("/analysis", response_model=AnalysisResponse)
async def analyze(body: AnalysisRequest = Body(...)):
    """基于检测结果生成结构化分析报告（告警说明 + 处置建议 + 统计）。"""
    data = service.analyze_detections([d.model_dump() for d in body.detections])
    return AnalysisResponse(request_id=request_id_var.get(), data=data)
