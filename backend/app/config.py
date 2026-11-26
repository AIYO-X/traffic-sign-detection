"""集中配置与启动校验：所有配置来自环境变量，缺失关键项快速失败。

兼容两种运行形态：
  1. 源码运行：路径相对项目目录解析。
  2. PyInstaller 打包运行：资源位于 sys._MEIPASS，通过 resource_path() 解析。
"""
from __future__ import annotations

import sys
from functools import lru_cache
from pathlib import Path

from pydantic import Field, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


def is_frozen() -> bool:
    """是否运行在 PyInstaller 打包环境中。"""
    return getattr(sys, "frozen", False)


def app_base_dir() -> Path:
    """返回应用资源根目录（源码模式为项目根，打包模式为 _MEIPASS）。"""
    if is_frozen():
        return Path(getattr(sys, "_MEIPASS"))
    return Path(__file__).resolve().parents[2]  # backend/app/config.py -> 项目根


def resource_path(relative: str) -> Path:
    """将相对路径解析为实际资源路径，自动适配源码/打包两种模式。"""
    path = Path(relative)
    if path.is_absolute():
        return path
    return app_base_dir() / path


def resolve_model_path(configured: str) -> str:
    """解析模型路径：打包模式优先从 _MEIPASS/models 查找。"""
    p = Path(configured)
    if p.is_absolute() and p.exists():
        return str(p)
    # 打包环境：优先使用内置 models 目录
    bundled = app_base_dir() / "models" / p.name
    if is_frozen() and bundled.exists():
        return str(bundled)
    # 源码模式：相对项目根
    source_path = app_base_dir() / configured
    if source_path.exists():
        return str(source_path)
    return configured


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env", env_file_encoding="utf-8", case_sensitive=False, extra="ignore"
    )

    app_name: str = "TrafficSignDetection"
    env: str = "dev"
    debug: bool = True
    log_level: str = "INFO"

    model_path: str = "models/best.pt"
    conf_threshold: float = Field(default=0.25, ge=0.0, le=1.0)
    iou_threshold: float = Field(default=0.45, ge=0.0, le=1.0)
    device: str = "cpu"

    # 后处理 / 精度提升（TTA 复用 ultralytics 原生 augment=True，无需额外尺度配置）
    max_det: int = Field(default=300, ge=1)
    agnostic_nms: bool = False
    tta_enabled: bool = False
    name_map: str = "auto"  # "auto" | "coco_demo" | "none"

    max_upload_mb: int = Field(default=20, gt=0)
    max_image_side: int = Field(default=4096, gt=0)

    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    # 前端静态资源目录；打包模式下由启动器指向 _MEIPASS/frontend
    frontend_dir: str = "frontend"

    video_task_ttl_seconds: int = Field(default=3600, gt=0)

    auth_enabled: bool = False
    api_key: str = "change-me-in-production"

    @field_validator("env")
    @classmethod
    def validate_env(cls, v: str) -> str:
        if v not in {"dev", "test", "prod"}:
            raise ValueError("ENV 必须是 dev / test / prod")
        return v

    @field_validator("cors_origins")
    @classmethod
    def validate_cors(cls, v: str) -> str:
        if v.strip() == "*":
            raise ValueError("生产环境禁止 CORS 通配符，请显式列出来源")
        return v

    @field_validator("name_map")
    @classmethod
    def validate_name_map(cls, v: str) -> str:
        if v not in {"auto", "coco_demo", "none"}:
            raise ValueError("NAME_MAP 必须是 auto / coco_demo / none")
        return v

    @property
    def cors_origin_list(self) -> list[str]:
        return [item.strip() for item in self.cors_origins.split(",") if item.strip()]

    @property
    def max_upload_bytes(self) -> int:
        return self.max_upload_mb * 1024 * 1024


@lru_cache
def get_settings() -> Settings:
    settings = Settings()  # type: ignore[call-arg]
    # 解析模型路径为实际存在的路径（打包模式优先 _MEIPASS/models）
    settings.model_path = resolve_model_path(settings.model_path)
    if settings.env == "prod":
        if settings.debug:
            raise RuntimeError("生产环境必须关闭 DEBUG")
        if settings.api_key == "change-me-in-production" and settings.auth_enabled:
            raise RuntimeError("生产环境必须修改 API_KEY")
    return settings
