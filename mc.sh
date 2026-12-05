#!/usr/bin/env bash
# Командная строка (macOS/Linux):
#   bash mc.sh main.py -t pdf  |  bash mc.sh notebook.ipynb -t pdf  |  bash mc.sh --engines
set -euo pipefail
source "$(dirname "$0")/_env.sh"
exec "$MC_PY" "$MC_ROOT/app.py" --cli "$@"
