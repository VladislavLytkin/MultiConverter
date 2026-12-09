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

EXTRA=()
if [ "$OS" = "Darwin" ]; then
  ICON="$MC_ROOT/assets/icon-mac.png"       # PyInstaller сам сделает из неё .icns
  EXTRA+=(--osx-bundle-identifier com.vladislav.multiconverter)
else
  ICON="$MC_ROOT/assets/icon.png"
fi

mc_say "Собираю программу $VER (пара минут)..."
"$MC_PY" -m PyInstaller --noconfirm --clean --windowed --name MultiConverter \
  --icon "$ICON" \
  --add-data "$MC_ROOT/assets:assets" \
  --collect-submodules markdown \
  --collect-submodules pygments \
  --collect-all pypdfium2 --collect-all pypdfium2_raw \
  --exclude-module tkinter \
  ${EXTRA[@]+"${EXTRA[@]}"} \
  --workpath "$MC_WORK/build" --specpath "$MC_WORK" --distpath "$DIST" \
  "$MC_ROOT/app.py" >>"$MC_LOG" 2>&1 || mc_fail "PyInstaller"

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

  mc_say "Устанавливаю в ~/Applications..."
  pkill -f "MultiConverter.app/Contents/MacOS/MultiConverter" 2>/dev/null || true
  mkdir -p "$HOME/Applications"
  rm -rf "$HOME/Applications/MultiConverter.app"
  ditto "$APP" "$HOME/Applications/MultiConverter.app"

  mc_say "Делаю образ диска для других компьютеров..."
  STAGE="$MC_WORK/dmg"
  rm -rf "$STAGE"; mkdir -p "$STAGE"
  ditto "$APP" "$STAGE/MultiConverter.app"
  ln -s /Applications "$STAGE/Applications"
  DMG="$MC_ROOT/MultiConverter-$VER-mac-$ARCH.dmg"
  rm -f "$DMG"
  hdiutil create -volname "MultiConverter" -srcfolder "$STAGE" -ov -format UDZO "$DMG" \
    >>"$MC_LOG" 2>&1 || mc_say "Образ диска сделать не удалось (программа при этом установлена)"

  echo
  mc_say "Готово! MultiConverter $VER — в Launchpad и в ~/Applications."
  if [ -f "$DMG" ]; then mc_say "Для другого Mac ($ARCH): $DMG"; fi
  HAVE_BROWSER=""
  for b in "Google Chrome" "Microsoft Edge" "Chromium" "Brave Browser" "Google Chrome Canary" "Vivaldi"; do
    for r in /Applications "$HOME/Applications"; do
      if [ -d "$r/$b.app" ]; then HAVE_BROWSER=1; fi
    done
  done
  if [ -z "$HAVE_BROWSER" ]; then
    mc_say "Внимание: не найден Google Chrome. Без него не работает PDF из кода, ноутбуков и Markdown"
    mc_say "(Safari и Firefox не подходят). Поставь Chrome с google.com/chrome — пересобирать не нужно."
  fi
  if [ ! -d "/Applications/LibreOffice.app" ] && [ ! -d "$HOME/Applications/LibreOffice.app" ]; then
    mc_say "LibreOffice не найден: Word/Excel/PowerPoint конвертироваться не будут (libreoffice.org)."
  fi
  open "$HOME/Applications/MultiConverter.app" || true
  exit 0
fi

# ------------------------------------------------------------------ Linux
PKG="$MC_WORK/pkg/MultiConverter-$VER"
rm -rf "$MC_WORK/pkg"; mkdir -p "$PKG"
cp -a "$DIST/MultiConverter" "$PKG/app"
cp "$MC_ROOT/assets/icon.png" "$PKG/icon.png"
cp "$MC_ROOT/installer/linux_install.sh" "$PKG/install.sh"
chmod +x "$PKG/install.sh" "$PKG/app/MultiConverter"

mc_say "Устанавливаю для текущего пользователя..."
bash "$PKG/install.sh" >>"$MC_LOG" 2>&1 || mc_fail "установка"

TGZ="$MC_ROOT/MultiConverter-$VER-linux-$ARCH.tar.gz"
tar -C "$MC_WORK/pkg" -czf "$TGZ" "MultiConverter-$VER"

echo
mc_say "Готово! MultiConverter $VER есть в меню приложений, на рабочем столе и командой multiconverter."
mc_say "Для другого компьютера: $TGZ (распаковать и запустить install.sh)."
grep -E "^\[!\]" "$MC_LOG" || true
(nohup "$HOME/.local/share/MultiConverter/MultiConverter" >/dev/null 2>&1 &) || true
