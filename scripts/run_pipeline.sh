#!/usr/bin/env bash
set -e

SCRIPT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
ROOT_DIR="$(cd "$SCRIPT_DIR/.." && pwd)"
cd "$ROOT_DIR/backend"

find_python() {
  if [ -n "${CONDA_PREFIX:-}" ] && [ -x "$CONDA_PREFIX/bin/python" ]; then
    echo "$CONDA_PREFIX/bin/python"
    return 0
  fi
  for env_name in bikeflow common; do
    for base in "$HOME/miniconda3" "$HOME/anaconda3" "/opt/conda"; do
      if [ -x "$base/envs/$env_name/bin/python" ]; then
        echo "$base/envs/$env_name/bin/python"
        return 0
      fi
    done
  done
  command -v python3 || command -v python
}

PYTHON_BIN="$(find_python)"
echo "=========================================="
echo " 运行 BikeFlow 全流程离线训练与评估"
echo " 使用 Python: $PYTHON_BIN"
echo "=========================================="

"$PYTHON_BIN" prepare_data.py
"$PYTHON_BIN" clustering.py
"$PYTHON_BIN" forecasting.py
"$PYTHON_BIN" train_dqn.py
"$PYTHON_BIN" evaluate.py

echo ""
echo "[全流程完成] 现在可以运行 ./scripts/start_backend.sh 启动演示！"
