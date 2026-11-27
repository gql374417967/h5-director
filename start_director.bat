@echo off
chcp 65001 >nul
setlocal
cd /d "%~dp0"
title 镜界 · AI 竖屏短剧工作台 V8.2 (Commercial Turnkey Edition)

set "PY_CMD=python"
if exist "%~dp0python_embed\python.exe" (
    set "PY_CMD=%~dp0python_embed\python.exe"
) else if exist "%~dp0.venv\Scripts\python.exe" (
    set "PY_CMD=%~dp0.venv\Scripts\python.exe"
) else (
    where python >nul 2>nul
    if errorlevel 1 (
        echo [错误] 未检测到 Python 环境，请先安装 Python 3.10+ 并勾选 "Add Python to PATH"（或放置便携 python_embed 目录）。
        pause
        exit /b 1
    )
)

set PYTHONUTF8=1
set PYTHONDONTWRITEBYTECODE=1
"%PY_CMD%" -B start.py --auto-install %*
if errorlevel 1 (
    echo.
    echo [提示] 启动过程中遇到问题，请查看上方提示或 storage\logs 目录下的日志。
    pause
    exit /b 1
)
