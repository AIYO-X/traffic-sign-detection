"""Windows 独立可执行程序入口。

双击 exe 后：
  1. 启动内嵌的 uvicorn 服务（托管 FastAPI 后端 + Vue3 前端）
  2. 在默认浏览器中打开检测界面
  3. 控制台打印访问地址，按 Ctrl+C 或关闭窗口即可停止

该脚本同时兼容源码运行（python launcher.py）与 PyInstaller 打包运行。
"""
from __future__ import annotations

import multiprocessing
import os
import socket
import sys
import threading
import time
import webbrowser

# ---------------------------------------------------------------------------
# 关键：必须在导入 app.main 之前设置环境变量，使其指向打包内的资源目录。
# PyInstaller 打包后 sys._MEIPASS 指向解压临时目录；源码模式下用项目目录。
# ---------------------------------------------------------------------------
if getattr(sys, "frozen", False):
    _BASE = getattr(sys, "_MEIPASS")
else:
    _BASE = os.path.dirname(os.path.abspath(__file__))

# backend 目录需要进入导入路径（源码模式；打包模式由 spec 的 pathex 处理）
_BACKEND = os.path.join(_BASE, "backend")
if not getattr(sys, "frozen", False) and _BACKEND not in sys.path:
    sys.path.insert(0, _BACKEND)

os.environ.setdefault("ENV", "prod")
os.environ.setdefault("DEBUG", "false")
os.environ.setdefault("FRONTEND_DIR", os.path.join(_BASE, "frontend"))
# 模型权重：打包时放在 _BASE/models/best.pt，可被 config.resolve_model_path 找到
os.environ.setdefault("MODEL_PATH", os.path.join(_BASE, "models", "best.pt"))

import uvicorn  # noqa: E402
from app.main import app  # noqa: E402


def find_free_port(preferred: int = 8000) -> int:
    """优先使用 8000，被占用则自动找一个空闲端口。"""
    for port in [preferred] + list(range(8001, 8021)):
        with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
            s.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
            try:
                s.bind(("127.0.0.1", port))
                return port
            except OSError:
                continue
    # 兜底：让系统分配
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def open_browser_later(url: str, delay: float = 1.5) -> None:
    def _open():
        time.sleep(delay)
        try:
            webbrowser.open(url)
        except Exception:  # noqa: BLE001
            pass

    threading.Thread(target=_open, daemon=True).start()


def main() -> None:
    port = find_free_port()
    url = f"http://127.0.0.1:{port}"

    print("=" * 60)
    print("  交通信号标识视觉检测系统  (YOLO11)")
    print("=" * 60)
    print(f"  服务地址: {url}")
    print(f"  健康检查: {url}/health")
    print(f"  接口文档: {url}/docs")
    print("  关闭方式: 按 Ctrl+C 或直接关闭本窗口")
    print("=" * 60)

    open_browser_later(url)

    uvicorn.run(
        app,
        host="127.0.0.1",
        port=port,
        log_level="info",
        access_log=False,
    )


if __name__ == "__main__":
    # Windows + PyInstaller 必须：防止 torch/ultralytics 触发的 multiprocessing
    # 子进程重新执行主模块（否则会启动多个服务实例导致端口冲突/推理卡死）
    multiprocessing.freeze_support()
    main()
