#!/usr/bin/env bash
set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR"

echo "=========================================="
echo " BikeFlow 协作者一键环境配置脚本"
echo "=========================================="

# 1. 查找 Conda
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

echo "[1/3] 使用 Conda: $CONDA_BIN"
if "$CONDA_BIN" env list | grep -qE "^bikeflow\s"; then
  echo "  -> 检测到已有 bikeflow 环境，正在更新依赖..."
  "$CONDA_BIN" env update -n bikeflow -f environment.yml --prune
else
  echo "  -> 正在创建 bikeflow Conda 环境 (Python 3.12)..."
  "$CONDA_BIN" env create -f environment.yml
fi

# 2. 检查 Node.js / npm 并安装前端依赖
echo "[2/3] 配置前端 Node.js 环境..."
if ! command -v npm >/dev/null 2>&1 && [ -s "$HOME/.nvm/nvm.sh" ]; then
  # 如果通过 nvm 安装了 Node，自动加载
  source "$HOME/.nvm/nvm.sh"
fi

if ! command -v npm >/dev/null 2>&1; then
  echo "[错误] 未找到 npm，请先安装 Node.js (>= 18) 或通过 nvm 安装。"
  exit 1
fi

echo "  -> Node: $(node -v), npm: $(npm -v)"
cd "$ROOT_DIR/frontend"
npm install

echo "[3/3] 预构建前端静态页面 (frontend/dist)..."
npm run build

echo ""
echo "=========================================="
echo " 环境配置完成！"
echo " 下一步："
echo "   1. 若尚未训练模型，先执行: ./run_pipeline.sh"
echo "   2. 启动后端服务: ./start_backend.sh"
echo "   3. 启动前端开发服务 (可选): ./start_frontend.sh"
echo "=========================================="
