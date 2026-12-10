@echo off
@chcp 65001 >nul
setlocal

cd /d "%~dp0..\backend"

echo ==========================================
echo  运行 BikeFlow 全流程离线训练与评估
echo ==========================================

call conda activate bikeflow
if errorlevel 1 (
    echo [错误] 激活 bikeflow 环境失败，请先在 Anaconda Prompt 中运行 scripts\setup_env.bat。
    exit /b 1
)

python prepare_data.py
if errorlevel 1 exit /b 1

python clustering.py
if errorlevel 1 exit /b 1

python forecasting.py
if errorlevel 1 exit /b 1

python train_dqn.py
if errorlevel 1 exit /b 1

python evaluate.py
if errorlevel 1 exit /b 1

echo.
echo [全流程完成] 现在可以运行 scripts\start_backend.bat 启动演示！
