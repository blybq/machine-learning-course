@echo off
@chcp 65001 >nul
setlocal

cd /d "%~dp0.."

echo ==========================================
echo  BikeFlow 环境配置脚本 (Anaconda Prompt / CMD)
echo ==========================================

where conda >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 conda，请在 Anaconda Prompt 中运行本脚本。
    exit /b 1
)

echo [1/3] 配置 bikeflow Conda 环境 (Python 3.12)...
call conda env list | findstr /R /C:"^bikeflow " >nul
if errorlevel 1 (
    call conda env create -f environment.yml
) else (
    call conda env update -n bikeflow -f environment.yml --prune
)
if errorlevel 1 exit /b 1

echo [2/3] 安装前端 Node.js 依赖...
where npm >nul 2>nul
if errorlevel 1 (
    echo [错误] 未找到 npm，请先安装 Node.js (^>= 18)。
    exit /b 1
)

cd /d "%~dp0..\frontend"
call npm install
if errorlevel 1 exit /b 1

echo [3/3] 预构建前端静态页面 (frontend\dist)...
call npm run build
if errorlevel 1 exit /b 1

echo.
echo [完成] 下一步请运行 scripts\run_pipeline.bat 或 scripts\start_backend.bat
