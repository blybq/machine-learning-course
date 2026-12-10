$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir
Set-Location $RootDir

Write-Host "=========================================="
Write-Host " BikeFlow 环境配置脚本 (Anaconda PowerShell)"
Write-Host "=========================================="

if (-not (Get-Command conda -ErrorAction SilentlyContinue)) {
    Write-Error "[错误] 未找到 conda，请在 Anaconda PowerShell Prompt 中运行本脚本。"
    exit 1
}

Write-Host "[1/3] 配置 bikeflow Conda 环境 (Python 3.12)..."
$envExists = (conda env list | Select-String -Pattern "^bikeflow\s") -ne $null
if ($envExists) {
    conda env update -n bikeflow -f environment.yml --prune
} else {
    conda env create -f environment.yml
}
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[2/3] 安装前端 Node.js 依赖..."
if (-not (Get-Command npm -ErrorAction SilentlyContinue)) {
    Write-Error "[错误] 未找到 npm，请先安装 Node.js (>= 18)。"
    exit 1
}

Set-Location (Join-Path $RootDir "frontend")
npm install
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host "[3/3] 预构建前端静态页面 (frontend/dist)..."
npm run build
if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }

Write-Host ""
Write-Host "[完成] 下一步请运行 .\scripts\run_pipeline.ps1 或 .\scripts\start_backend.ps1"
