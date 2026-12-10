#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR"

echo "=========================================="
echo " BikeFlow 环境配置脚本 (Linux / macOS / WSL2)"
echo "=========================================="

if command -v conda >/dev/null 2>&1; then
  CONDA_BIN="$(command -v conda)"
elif [ -x "$HOME/miniconda3/bin/conda" ]; then
  CONDA_BIN="$HOME/miniconda3/bin/conda"
elif [ -x "$HOME/anaconda3/bin/conda" ]; then
  CONDA_BIN="$HOME/anaconda3/bin/conda"
else
  echo "[错误] 未找到 conda，请先安装 Miniconda 或 Anaconda。"
  exit 1
fi

echo "[1/3] 配置 bikeflow Conda 环境 (Python 3.12)..."
if "$CONDA_BIN" env list | grep -qE "^bikeflow\s"; then
  "$CONDA_BIN" env update -n bikeflow -f environment.yml --prune
else
  "$CONDA_BIN" env create -f environment.yml
fi

echo "[2/3] 配置前端 Node.js 环境..."
if ! command -v npm >/dev/null 2>&1 && [ -s "$HOME/.nvm/nvm.sh" ]; then
  source "$HOME/.nvm/nvm.sh"
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "[错误] 未找到 npm，请先安装 Node.js (>= 18)。"
  exit 1
fi

cd "$ROOT_DIR/frontend"
npm install

echo "[3/3] 预构建前端静态页面 (frontend/dist)..."
npm run build

echo ""
echo "[完成] 下一步可运行 ./scripts/run_pipeline.sh 或 ./scripts/start_backend.sh"
