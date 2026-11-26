"""中间件：请求 ID、CORS、安全头、全局异常处理、API Key 认证。"""
from __future__ import annotations

import logging
import uuid

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from .config import get_settings
from .errors import AppError, UnauthorizedError
from .logging import request_id_var

logger = logging.getLogger(__name__)


def register_middlewares(app: FastAPI) -> None:
    settings = get_settings()

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.cors_origin_list,
        allow_credentials=True,
        allow_methods=["POST", "GET", "OPTIONS"],
        allow_headers=["Content-Type", "X-API-Key", "X-Request-ID"],
    )

    @app.middleware("http")
    async def request_context(request: Request, call_next):
        rid = request.headers.get("X-Request-ID", str(uuid.uuid4()))
        token = request_id_var.set(rid)
        try:
            if settings.auth_enabled and request.url.path.startswith("/api/"):
                if request.headers.get("X-API-Key") != settings.api_key:
                    raise UnauthorizedError()
            response = await call_next(request)
        except AppError as exc:
            response = JSONResponse(
                status_code=exc.status_code,
                content={
                    "request_id": rid,
                    "error": {"code": exc.code, "message": exc.message, "details": exc.details},
                },
            )
        except Exception:
            logger.exception("未处理异常")
            response = JSONResponse(
                status_code=500,
                content={
                    "request_id": rid,
                    "error": {"code": "INTERNAL_ERROR", "message": "服务器内部错误", "details": None},
                },
            )
        finally:
            request_id_var.reset(token)
        response.headers["X-Request-ID"] = rid
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["X-Frame-Options"] = "DENY"
        return response

    @app.exception_handler(AppError)
    async def app_error_handler(request: Request, exc: AppError):
        rid = request_id_var.get()
        return JSONResponse(
            status_code=exc.status_code,
            content={
                "request_id": rid,
                "error": {"code": exc.code, "message": exc.message, "details": exc.details},
            },
        )
