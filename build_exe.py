#!/usr/bin/env python3
"""一键打包脚本：生成 Windows 独立可执行程序。

前置条件：
  1. pip install pyinstaller ultralytics
  2. cd frontend && npm install && npm run build   （生成 dist/）

执行：
  python build_exe.py

产物：
  dist/TrafficSignDetector/TrafficSignDetector.exe
"""
from __future__ import annotations

import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
SPEC = ROOT / "TrafficSignDetector.spec"
DIST = ROOT / "dist" / "TrafficSignDetector"
EXE = DIST / "TrafficSignDetector.exe"


def run(cmd: list[str], cwd: Path | None = None) -> int:
    print(f"\n>>> {' '.join(cmd)}")
    return subprocess.run(cmd, cwd=cwd, check=False).returncode


def check_prerequisites() -> None:
    errors = []
    try:
        import PyInstaller  # noqa: F401
    except ImportError:
        errors.append("缺少 PyInstaller，请执行：pip install pyinstaller")
    try:
        import ultralytics  # noqa: F401
    except ImportError:
        errors.append("缺少 ultralytics，请执行：pip install ultralytics==8.3.55")

    if not (ROOT / "frontend" / "dist" / "index.html").exists():
        errors.append("缺少前端构建产物，请在 frontend/ 目录执行：npm install && npm run build")

    if not SPEC.exists():
        errors.append(f"缺少打包配置：{SPEC}")

    if errors:
        print("前置条件检查失败：")
        for e in errors:
            print(f"  - {e}")
        raise SystemExit(1)
    print("前置条件检查通过")


def main() -> None:
    check_prerequisites()

    # 旧产物处理：不直接删除大量文件（避免误删与安全策略拦截），
    # 改为重命名归档；PyInstaller --noconfirm 会生成全新目录。
    if DIST.exists():
        import datetime

        stamp = datetime.datetime.now().strftime("%Y%m%d_%H%M%S")
        backup = DIST.parent / f"{DIST.name}_old_{stamp}"
        print(f"\n旧产物已归档为：{backup}")
        DIST.rename(backup)

    # PyInstaller 的 workpath / distpath 默认在项目根的 build/ 与 dist/
    code = run(
        [sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", str(SPEC)],
        cwd=ROOT,
    )
    if code != 0:
        raise SystemExit(f"打包失败，PyInstaller 退出码：{code}")

    if not EXE.exists():
        raise SystemExit(f"打包结束但未找到可执行文件：{EXE}")

    size_mb = sum(f.stat().st_size for f in DIST.rglob("*") if f.is_file()) / 1024 / 1024
    print("\n" + "=" * 60)
    print("打包完成")
    print(f"  可执行文件：{EXE}")
    print(f"  分发目录：{DIST}")
    print(f"  目录总大小：{size_mb:.1f} MB")
    print("  运行方式：双击 TrafficSignDetector.exe")
    print("=" * 60)


if __name__ == "__main__":
    main()
