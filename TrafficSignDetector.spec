# -*- mode: python ; coding: utf-8 -*-
"""PyInstaller 打包配置：交通信号标识视觉检测系统（YOLO11 + FastAPI + Vue3）。

使用 onedir 模式（单文件夹分发）：
  - 启动快，避免 onefile 每次解压 torch/ultralytics 的大体积依赖
  - 双击 dist/TrafficSignDetector/TrafficSignDetector.exe 即可运行
"""
from pathlib import Path

from PyInstaller.utils.hooks import collect_data_files, collect_submodules

ROOT = Path(SPECPATH)  # type: ignore[name-defined]

# ---------------------------------------------------------------------------
# 数据文件：前端构建产物、模型目录
# ---------------------------------------------------------------------------
datas = []
frontend_dist = ROOT / "frontend" / "dist"
if frontend_dist.exists():
    # 挂载到 _MEIPASS/frontend/dist
    datas.append((str(frontend_dist), "frontend/dist"))
else:
    print("WARNING: frontend/dist 不存在，请先执行 npm run build")

models_dir = ROOT / "models"
if models_dir.exists():
    datas.append((str(models_dir), "models"))

# ultralytics / cv2 运行所需数据文件
datas += collect_data_files("ultralytics", includes=["**/*.yaml", "**/*.pt", "**/*.txt"])
datas += collect_data_files("cv2")

# ---------------------------------------------------------------------------
# 二进制文件：torch / torchvision 的动态链接库（CPU 版也需要）
# ---------------------------------------------------------------------------
binaries = []
try:
    from PyInstaller.utils.hooks import collect_dynamic_libs

    binaries += collect_dynamic_libs("torch")
    binaries += collect_dynamic_libs("torchvision")
except Exception as exc:  # noqa: BLE001
    print(f"WARNING: 收集动态库时出现异常：{exc}")

# torchvision 的 C++ 扩展（提供 torchvision::nms 等算子）。
# 新版本命名为 _C_stable.pyd / image_stable.pyd，PyInstaller 默认 hook 可能漏收，
# 必须显式加入，否则打包后推理报 "operator torchvision::nms does not exist"。
import torchvision  # noqa: E402

_tv_dir = Path(torchvision.__file__).parent
for _pyd in _tv_dir.glob("*.pyd"):
    binaries.append((str(_pyd), "torchvision"))
    print(f"显式收集 torchvision 扩展：{_pyd.name}")

# ---------------------------------------------------------------------------
# 隐式导入：PyInstaller 静态分析无法发现的动态导入
# ---------------------------------------------------------------------------
hiddenimports = [
    # uvicorn
    "uvicorn.logging",
    "uvicorn.loops",
    "uvicorn.loops.auto",
    "uvicorn.protocols",
    "uvicorn.protocols.http",
    "uvicorn.protocols.http.auto",
    "uvicorn.protocols.websockets",
    "uvicorn.protocols.websockets.auto",
    "uvicorn.lifespan",
    "uvicorn.lifespan.on",
    # fastapi / starlette
    "fastapi.encoders",
    "pydantic_settings",
    "multipart",
    # 应用包
    "app",
    "app.main",
    "app.config",
    "app.errors",
    "app.logging",
    "app.middleware",
    "app.detection",
    "app.detection.controller",
    "app.detection.service",
    "app.detection.repository",
    "app.detection.schemas",
    "app.detection.categories",
    "app.detection.analysis",
    # YOLO11 推理链
    "ultralytics",
    "ultralytics.cfg",
    "ultralytics.data",
    "ultralytics.engine",
    "ultralytics.models",
    "ultralytics.nn",
    "ultralytics.utils",
    "yaml",
    "cv2",
    "numpy",
    "PIL",
    "PIL.Image",
]
# 收集 ultralytics 全部子模块，避免动态导入丢失
try:
    hiddenimports += collect_submodules("ultralytics")
except Exception:  # noqa: BLE001
    pass

# ---------------------------------------------------------------------------
# 排除项：仅排除确实与运行无关的开发/交互库。
# 注意：ultralytics.utils 强制 import matplotlib、pandas；torch 依赖 scipy，
#       这些不能排除，否则打包后导入 ultralytics 会失败。
# ---------------------------------------------------------------------------
excludes = [
    "jupyter",
    "notebook",
    "tkinter",
    "pytest",
]

a = Analysis(  # type: ignore[name-defined]
    ["launcher.py"],
    pathex=[str(ROOT), str(ROOT / "backend")],
    binaries=binaries,
    datas=datas,
    hiddenimports=hiddenimports,
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=excludes,
    noarchive=False,
)

pyz = PYZ(a.pure)  # type: ignore[name-defined]

exe = EXE(  # type: ignore[name-defined]
    pyz,
    a.scripts,
    [],
    exclude_binaries=True,
    name="TrafficSignDetector",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=False,
    console=True,  # 保留控制台，便于查看日志与访问地址
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
)

coll = COLLECT(  # type: ignore[name-defined]
    exe,
    a.binaries,
    a.datas,
    strip=False,
    upx=False,
    upx_exclude=[],
    name="TrafficSignDetector",
)
