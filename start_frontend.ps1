$ErrorActionPreference = "Stop"

$RootDir = Split-Path -Parent $MyInvocation.MyCommand.Path
Set-Location (Join-Path $RootDir "frontend")

Write-Host "[前端启动] 启动 Vite 开发服务器 (http://localhost:5173)"
npm run dev
