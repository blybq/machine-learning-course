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
echo "[后端启动] 使用 Python: $PYTHON_BIN"
echo "[访问地址] Web 页面: http://localhost:8000 | API 文档: http://localhost:8000/docs"

exec "$PYTHON_BIN" -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload
