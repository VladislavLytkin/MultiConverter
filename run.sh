#!/usr/bin/env bash
# Запуск из исходников без сборки (macOS/Linux): bash run.sh [файлы]
set -euo pipefail
source "$(dirname "$0")/_env.sh"
nohup "$MC_PY" "$MC_ROOT/app.py" "$@" >/dev/null 2>&1 &
