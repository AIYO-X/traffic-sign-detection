"""FastAPI 应用入口：生命周期、横切设施、路由注册、前端静态资源托管。"""
from __future__ import annotations

import logging
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from .config import get_settings, resource_path
from .detection.controller import router as detection_router
from .detection.repository import repository
from .logging import setup_logging
from .middleware import register_middlewares

settings = get_settings()
setup_logging(settings.log_level)
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    logger.info("应用启动，环境=%s", settings.env)
    repository.load()  # 模型未就绪时服务仍可启动，/ready 会反映真实状态
    yield
    logger.info("应用关闭，释放模型资源")
    # 优雅停机：释放推理资源
    repository._model = None


app = FastAPI(
    title=settings.app_name,
    version="1.0.0",
    docs_url="/docs" if settings.debug else None,
    lifespan=lifespan,
)

register_middlewares(app)
app.include_router(detection_router)


@app.get("/health")
async def health():
    return {"status": "ok"}


@app.get("/ready")
async def ready():
    return {"ready": repository.ready, "model": repository.model_info}


# ---------------------------------------------------------------------------
# 前端静态资源托管：使 exe 启动后访问根路径即可打开 Vue3 检测界面。
# API 与健康检查路由注册在前，静态资源 catch-all 注册在最后，避免冲突。
# ---------------------------------------------------------------------------
FRONTEND_DIST = resource_path(f"{settings.frontend_dir}/dist")


def mount_frontend(app: FastAPI) -> None:
    dist = Path(FRONTEND_DIST)
    if not dist.exists():
        logger.warning("未找到前端构建产物：%s，exe 将仅提供 API", dist)
        return

    assets = dist / "assets"
    if assets.exists():
        app.mount("/assets", StaticFiles(directory=str(assets)), name="assets")

    @app.get("/{full_path:path}", include_in_schema=False)
    async def spa_fallback(full_path: str):
        """SPA 路由回退：未知路径返回 index.html。"""
        candidate = dist / full_path
        if candidate.is_file():
            return FileResponse(str(candidate))
        return FileResponse(str(dist / "index.html"))

    logger.info("前端静态资源已挂载：%s", dist)


mount_frontend(app)
