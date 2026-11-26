@echo off
chcp 65001 >nul
title 打包交通信号标识检测系统为 Windows 可执行程序
cd /d "%~dp0"

echo ============================================================
echo   交通信号标识视觉检测系统 - Windows 打包工具
echo ============================================================
echo.

echo [1/4] 检查并安装 Python 依赖 (PyInstaller / ultralytics)...
python -m pip install pyinstaller ultralytics==8.3.55
if errorlevel 1 goto :fail

echo.
echo [2/4] 检查并安装前端依赖...
cd frontend
if not exist node_modules (
    call npm install
    if errorlevel 1 goto :fail
)
echo 构建前端静态资源...
call npm run build
if errorlevel 1 goto :fail
cd ..

echo.
echo [3/4] 执行 PyInstaller 打包...
python build_exe.py
if errorlevel 1 goto :fail

echo.
echo [4/4] 打包完成！
echo 可执行文件位置：
echo   %~dp0dist\TrafficSignDetector\TrafficSignDetector.exe
echo.
echo 双击该 exe 即可运行，程序会自动打开浏览器。
echo.
pause
exit /b 0

:fail
echo.
echo 打包失败，请检查上方错误信息。
pause
exit /b 1
