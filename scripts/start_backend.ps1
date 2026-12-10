$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir
Set-Location (Join-Path $RootDir "backend")

conda activate bikeflow
if ($LASTEXITCODE -ne 0) {
    Write-Error "[错误] 激活 bikeflow 环境失败，请先在 Anaconda PowerShell Prompt 中运行 .\scripts\setup_env.ps1。"
    exit 1
}

Write-Host "[后端启动] Web 页面: http://localhost:8000 | API 文档: http://localhost:8000/docs"
python -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload
