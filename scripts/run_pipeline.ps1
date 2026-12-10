$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir
Set-Location (Join-Path $RootDir "backend")

Write-Host "=========================================="
Write-Host " 运行 BikeFlow 全流程离线训练与评估"
Write-Host "=========================================="

conda activate bikeflow
if ($LASTEXITCODE -ne 0) {
    Write-Error "[错误] 激活 bikeflow 环境失败，请先在 Anaconda PowerShell Prompt 中运行 .\scripts\setup_env.ps1。"
    exit 1
}

foreach ($script in @("prepare_data.py", "clustering.py", "forecasting.py", "train_dqn.py", "evaluate.py")) {
    python $script
    if ($LASTEXITCODE -ne 0) { exit $LASTEXITCODE }
}

Write-Host ""
Write-Host "[全流程完成] 现在可以运行 .\scripts\start_backend.ps1 启动演示！"
