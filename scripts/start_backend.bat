@echo off
@chcp 65001 >nul
setlocal

cd /d "%~dp0..\backend"

call conda activate bikeflow
if errorlevel 1 (
    echo [错误] 激活 bikeflow 环境失败，请先在 Anaconda Prompt 中运行 scripts\setup_env.bat。
    exit /b 1
)

echo [后端启动] Web 页面: http://localhost:8000 ^| API 文档: http://localhost:8000/docs
python -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload
