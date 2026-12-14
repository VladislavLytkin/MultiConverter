#!/usr/bin/env bash
# Сборка и установка MultiConverter на macOS и Linux (Ubuntu, Debian, Fedora, Mint…).
#
#   bash build.sh
#
# macOS: ставит MultiConverter.app в ~/Applications и делает MultiConverter-<версия>-mac.dmg
#        (его можно отдать на другой Mac).
# Linux: ставит программу в ~/.local/share/MultiConverter, значок в меню приложений и на
#        рабочий стол, команду multiconverter; делает MultiConverter-<версия>-linux.tar.gz
#        (на другом компьютере: распаковать и запустить install.sh).
# sudo не нужен.
#
#   MC_CI=1 bash build.sh   — только собрать .dmg / .tar.gz, ничего не ставить и не запускать
#
# Релизы для GitHub собирает installer/build_release.py (.github/workflows/release.yml).
set -euo pipefail
export MC_LOG="$(cd "$(dirname "$0")" && pwd)/build.log"
: > "$MC_LOG"
printf '[MultiConverter] Подробный журнал: %s\n' "$MC_LOG"
# shellcheck source=_env.sh
source "$(dirname "$0")/_env.sh"

OS="$(uname -s)"
ARCH="$(uname -m)"

mc_say "Ставлю PyInstaller..."
"$MC_PY" -m pip install --disable-pip-version-check -q --retries 10 --timeout 60 pyinstaller \
  >>"$MC_LOG" 2>&1 || mc_fail "не установился PyInstaller"

VER="$("$MC_PY" "$MC_ROOT/installer/make_version.py" "$MC_WORK")"
DIST="$MC_WORK/dist"
rm -rf "$DIST"
"$MC_PY" "$MC_ROOT/installer/collect_licenses.py" "$MC_WORK/licenses" >>"$MC_LOG" 2>&1 ||
  mc_fail "не собрались тексты лицензий"

EXTRA=()
if [ "$OS" = "Darwin" ]; then
  ICON="$MC_ROOT/assets/icon-mac.png"       # PyInstaller сам сделает из неё .icns
  EXTRA+=(--osx-bundle-identifier com.vladislav.multiconverter)
  # PySide6 для Mac — «универсальный» (Intel + Apple Silicon). Оставляем только свой процессор:
  # встроенный Chromium тогда весит вдвое меньше.
  EXTRA+=(--target-arch "$ARCH")
else
  ICON="$MC_ROOT/assets/icon.png"
fi

mc_say "Собираю программу $VER (пара минут)..."
"$MC_PY" -m PyInstaller --noconfirm --clean --windowed --name MultiConverter \
  --icon "$ICON" \
  --add-data "$MC_ROOT/assets:assets" \
  --add-data "$MC_WORK/licenses:licenses" \
  --collect-submodules markdown \
  --collect-submodules pygments \
  --collect-all pypdfium2 --collect-all pypdfium2_raw \
  --exclude-module tkinter \
  --exclude-module PySide6.QtQml --exclude-module PySide6.QtQuick \
  --exclude-module PySide6.QtQuickWidgets --exclude-module PySide6.QtOpenGL \
  --exclude-module PySide6.QtPositioning \
  ${EXTRA[@]+"${EXTRA[@]}"} \
  --workpath "$MC_WORK/build" --specpath "$MC_WORK" --distpath "$DIST" \
  "$MC_ROOT/app.py" >>"$MC_LOG" 2>&1 || mc_fail "PyInstaller"

# Встроенный Chromium везёт перевод своих служебных сообщений на ~80 языков (~40 МБ).
# Оставляем английский и русский: для остальных он сам возьмёт английский.
find "$DIST" -path "*qtwebengine_locales/*.pak" ! -name "en-US.pak" ! -name "ru.pak" -delete \
  >>"$MC_LOG" 2>&1 || true

# Убрать то, что после сборки уже не нужно: копии программы, папку сборки PyInstaller
# и установочные файлы прошлых версий в папке проекта. Окружение Python (venv) остаётся:
# без него следующая сборка снова скачает ~400 МБ пакетов.
#   mc_cleanup <новый установочный файл> <шаблон старых>
mc_cleanup() {
  local keep="$1" pattern="$2" before after f old=""
  before=$(du -sk "$MC_WORK" 2>/dev/null | cut -f1)
  rm -rf "$DIST" "$MC_WORK/build" "$MC_WORK/dmg" "$MC_WORK/pkg" "$MC_WORK/licenses"
  after=$(du -sk "$MC_WORK" 2>/dev/null | cut -f1)
  if [ -f "$keep" ]; then           # старые удаляем, только если новый файл точно получился
    for f in "$MC_ROOT"/$pattern; do
      [ -f "$f" ] && [ "$f" != "$keep" ] || continue
      old="$old $(basename "$f")"; rm -f "$f"
    done
  fi
  mc_say "Убрал временные файлы сборки: $(( (${before:-0} - ${after:-0}) / 1024 )) МБ."
  if [ -n "$old" ]; then mc_say "Удалил установочные файлы старых версий:$old"; fi
}

# ------------------------------------------------------------------ macOS
if [ "$OS" = "Darwin" ]; then
  APP="$DIST/MultiConverter.app"
  PLIST="$APP/Contents/Info.plist"
  [ -d "$APP" ] || mc_fail "PyInstaller не создал MultiConverter.app"
  # Правки Info.plist не критичны: если какая-то не прошла, программа всё равно соберётся
  plutil -replace CFBundleShortVersionString -string "$VER" "$PLIST" >>"$MC_LOG" 2>&1 || true
  plutil -replace CFBundleVersion -string "$VER" "$PLIST" >>"$MC_LOG" 2>&1 || true
  plutil -replace NSHumanReadableCopyright -string "Made by Vladislav" "$PLIST" >>"$MC_LOG" 2>&1 || true
  plutil -replace NSHighResolutionCapable -bool true "$PLIST" >>"$MC_LOG" 2>&1 || true
  # Файлы и папки можно бросать на значок в Dock и открывать через «Открыть в программе»
  plutil -replace CFBundleDocumentTypes -json '[{"CFBundleTypeName":"Files and folders","CFBundleTypeRole":"Viewer","LSHandlerRank":"Alternate","LSItemContentTypes":["public.item","public.folder"]}]' "$PLIST" >>"$MC_LOG" 2>&1 || true
  # После правки Info.plist подпись нужно обновить (локальная, без сертификата)
  codesign --force --deep --sign - "$APP" >>"$MC_LOG" 2>&1 || true

  if [ -z "${MC_CI:-}" ]; then
    mc_say "Устанавливаю в ~/Applications..."
    pkill -f "MultiConverter.app/Contents/MacOS/MultiConverter" 2>/dev/null || true
    mkdir -p "$HOME/Applications"
    rm -rf "$HOME/Applications/MultiConverter.app"
    ditto "$APP" "$HOME/Applications/MultiConverter.app"
  fi

  mc_say "Делаю образ диска для других компьютеров..."
  STAGE="$MC_WORK/dmg"
  rm -rf "$STAGE"; mkdir -p "$STAGE"
  ditto "$APP" "$STAGE/MultiConverter.app"
  ln -s /Applications "$STAGE/Applications"
  DMG="$MC_ROOT/MultiConverter-$VER-mac-$ARCH.dmg"
  rm -f "$DMG"
  hdiutil create -volname "MultiConverter" -srcfolder "$STAGE" -ov -format UDZO "$DMG" \
    >>"$MC_LOG" 2>&1 || mc_say "Образ диска сделать не удалось (программа при этом установлена)"
  if [ -n "${MC_CI:-}" ] && [ ! -f "$DMG" ]; then mc_fail "образ диска не создан"; fi

  mc_cleanup "$DMG" "MultiConverter-*-mac-*.dmg"

  echo
  mc_say "Готово! MultiConverter $VER — в Launchpad и в ~/Applications."
  if [ -f "$DMG" ]; then mc_say "Для другого Mac ($ARCH): $DMG"; fi
  if [ ! -d "/Applications/LibreOffice.app" ] && [ ! -d "$HOME/Applications/LibreOffice.app" ]; then
    mc_say "LibreOffice не найден: Word/Excel/PowerPoint конвертироваться не будут (libreoffice.org)."
  fi
  if [ -z "${MC_CI:-}" ]; then open "$HOME/Applications/MultiConverter.app" || true; fi
  exit 0
fi

# ------------------------------------------------------------------ Linux
PKG="$MC_WORK/pkg/MultiConverter-$VER"
rm -rf "$MC_WORK/pkg"; mkdir -p "$PKG"
cp -a "$DIST/MultiConverter" "$PKG/app"
cp "$MC_ROOT/assets/icon.png" "$PKG/icon.png"
cp "$MC_ROOT/installer/linux_install.sh" "$PKG/install.sh"
chmod +x "$PKG/install.sh" "$PKG/app/MultiConverter"

if [ -z "${MC_CI:-}" ]; then
  mc_say "Устанавливаю для текущего пользователя..."
  bash "$PKG/install.sh" >>"$MC_LOG" 2>&1 || mc_fail "установка"
fi

TGZ="$MC_ROOT/MultiConverter-$VER-linux-$ARCH.tar.gz"
tar -C "$MC_WORK/pkg" -czf "$TGZ" "MultiConverter-$VER"
mc_cleanup "$TGZ" "MultiConverter-*-linux-*.tar.gz"

echo
if [ -n "${MC_CI:-}" ]; then
  mc_say "Готово: $TGZ"
  exit 0
fi
mc_say "Готово! MultiConverter $VER есть в меню приложений, на рабочем столе и командой multiconverter."
mc_say "Для другого компьютера: $TGZ (распаковать и запустить install.sh)."
grep -E "^\[!\]" "$MC_LOG" || true
(nohup "$HOME/.local/share/MultiConverter/MultiConverter" >/dev/null 2>&1 &) || true
