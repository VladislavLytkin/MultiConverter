# Общая подготовка для macOS и Linux (подключается из build.sh, run.sh, mc.sh).
# Окружение Python лежит в кэше пользователя, а не в папке проекта.
MC_ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
if [ "$(uname -s)" = "Darwin" ]; then
  MC_WORK="$HOME/Library/Caches/MultiConverter-dev"
else
  MC_WORK="${XDG_CACHE_HOME:-$HOME/.cache}/MultiConverter-dev"
fi
MC_VENV="$MC_WORK/venv"
MC_PY="$MC_VENV/bin/python"
MC_LOG="${MC_LOG:-$MC_WORK/setup.log}"
mkdir -p "$MC_WORK"

mc_say() { printf '[MultiConverter] %s\n' "$*"; }
mc_fail() {
  mc_say "Не получилось: $*"
  if [ -f "$MC_LOG" ]; then echo "Последние строки журнала ($MC_LOG):"; tail -n 25 "$MC_LOG"; fi
  exit 1
}

if [ ! -x "$MC_PY" ]; then
  MC_SYS_PY=""
  for c in python3.13 python3.12 python3.11 python3.10 python3 python; do
    if command -v "$c" >/dev/null 2>&1 &&
       "$c" -c 'import sys; sys.exit(0 if sys.version_info >= (3, 10) else 1)' 2>/dev/null; then
      MC_SYS_PY="$(command -v "$c")"; break
    fi
  done
  [ -n "$MC_SYS_PY" ] || mc_fail "нужен Python 3.10 или новее (Ubuntu: sudo apt install python3; macOS: python.org или brew install python)"
  mc_say "Создаю окружение Python: $MC_VENV"
  "$MC_SYS_PY" -m venv "$MC_VENV" >>"$MC_LOG" 2>&1 ||
    mc_fail "не создаётся окружение Python (Ubuntu/Debian: sudo apt install python3-venv)"
fi

if ! cmp -s "$MC_ROOT/requirements.txt" "$MC_WORK/requirements.installed"; then
  mc_say "Ставлю зависимости (первый раз — несколько минут)..."
  "$MC_PY" -m pip install --disable-pip-version-check -q --upgrade pip >>"$MC_LOG" 2>&1 || true
  "$MC_PY" -m pip install --disable-pip-version-check --retries 10 --timeout 60 \
    -r "$MC_ROOT/requirements.txt" >>"$MC_LOG" 2>&1 || mc_fail "не установились зависимости"
  cp "$MC_ROOT/requirements.txt" "$MC_WORK/requirements.installed"
fi
