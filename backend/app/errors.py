"""类型化错误体系：所有业务异常均继承自 AppError。"""
from __future__ import annotations


class AppError(Exception):
    code = "INTERNAL_ERROR"
    status_code = 500
    message = "服务器内部错误"

    def __init__(self, message: str | None = None, details: object = None):
        self.message = message or self.message
        self.details = details
        super().__init__(self.message)


class InvalidFileTypeError(AppError):
    code = "INVALID_FILE_TYPE"
    status_code = 400
    message = "不支持的文件类型"


class FileTooLargeError(AppError):
    code = "FILE_TOO_LARGE"
    status_code = 413
    message = "文件超过大小限制"


class InvalidImageError(AppError):
    code = "INVALID_IMAGE"
    status_code = 400
    message = "图片内容无法解析"


class ModelNotReadyError(AppError):
    code = "MODEL_NOT_READY"
    status_code = 503
    message = "模型尚未加载完成"


class InferenceError(AppError):
    code = "INFERENCE_FAILED"
    status_code = 500
    message = "模型推理失败"


class TaskNotFoundError(AppError):
    code = "TASK_NOT_FOUND"
    status_code = 404
    message = "检测任务不存在或已过期"


class UnauthorizedError(AppError):
    code = "UNAUTHORIZED"
    status_code = 401
    message = "API Key 无效或缺失"
