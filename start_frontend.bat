@echo off
@chcp 65001 >nul
setlocal

cd /d "%~dp0frontend"

echo [前端启动] 启动 Vite 开发服务器 (http://localhost:5173)
call npm run dev
