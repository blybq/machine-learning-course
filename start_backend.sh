#!/usr/bin/env bash
set -e

ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
cd "$ROOT_DIR/backend"

# 按优先级自动探测 Python 解释器：bikeflow -> common -> 当前环境 python
find_python() {
  for env_name in bikeflow common; do
    for base in "$HOME/miniconda3" "$HOME/anaconda3" "/opt/conda"; do
      if [ -x "$base/envs/$env_name/bin/python" ]; then
        echo "$base/envs/$env_name/bin/python"
        return 0
      fi
    done
  done
  if command -v python >/dev/null 2>&1; then
    command -v python
  else
    command -v python3
  fi
}

PYTHON_BIN="$(find_python)"
echo "[后端启动] 使用 Python: $PYTHON_BIN"
echo "[访问地址] Web 页面: http://localhost:8000 | API 文档: http://localhost:8000/docs"

exec "$PYTHON_BIN" -m uvicorn app:app --host 0.0.0.0 --port 8000 --reload
