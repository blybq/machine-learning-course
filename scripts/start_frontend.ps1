$ErrorActionPreference = "Stop"

$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Path
$RootDir = Split-Path -Parent $ScriptDir
Set-Location (Join-Path $RootDir "frontend")

Write-Host "[前端启动] 启动 Vite 开发服务器 (http://localhost:5173)"
npm run dev
