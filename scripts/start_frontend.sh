#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR/frontend"

if ! command -v npm >/dev/null 2>&1 && [ -s "$HOME/.nvm/nvm.sh" ]; then
  source "$HOME/.nvm/nvm.sh"
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "[错误] 未找到 npm，请先运行 ./scripts/setup_env.sh 或安装 Node.js。"
  exit 1
fi

echo "[前端启动] 启动 Vite 开发服务器 (将自动代理 /api 到 http://127.0.0.1:8000)"
echo "[访问地址] http://localhost:5173"

exec npm run dev
