#!/usr/bin/env bash
# Установка MultiConverter для текущего пользователя в Linux — без sudo.
#
#   ./install.sh               установить или обновить
#   ./install.sh --uninstall   удалить
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
DATA="${XDG_DATA_HOME:-$HOME/.local/share}"
DEST="$DATA/MultiConverter"
APPS="$DATA/applications"
ICONS="$DATA/icons/hicolor/256x256/apps"
BIN="$HOME/.local/bin"
DESK="$(xdg-user-dir DESKTOP 2>/dev/null || echo "$HOME/Desktop")"
DESKTOP_FILE="multiconverter.desktop"

if [ "${1:-}" = "--uninstall" ]; then
  pkill -f "$DEST/MultiConverter" 2>/dev/null || true
  rm -rf "$DEST" "$APPS/$DESKTOP_FILE" "$ICONS/multiconverter.png" "$BIN/multiconverter" \
         "$DESK/$DESKTOP_FILE"
  update-desktop-database "$APPS" 2>/dev/null || true
  echo "MultiConverter удалён."
  exit 0
fi

if [ ! -x "$HERE/app/MultiConverter" ]; then
  echo "Рядом с install.sh нет папки app/ — распакуй архив целиком." >&2
  exit 1
fi

pkill -f "$DEST/MultiConverter" 2>/dev/null || true
rm -rf "$DEST"
mkdir -p "$DEST" "$APPS" "$ICONS" "$BIN"
cp -a "$HERE/app/." "$DEST/"
cp "$HERE/install.sh" "$DEST/uninstall.sh"     # чтобы потом удалить: uninstall.sh --uninstall
cp "$HERE/icon.png" "$ICONS/multiconverter.png"
ln -sf "$DEST/MultiConverter" "$BIN/multiconverter"

cat > "$APPS/$DESKTOP_FILE" <<EOF
[Desktop Entry]
Type=Application
Name=MultiConverter
GenericName=Конвертер файлов
Comment=Код, документы и картинки в PDF и другие форматы. Made by Vladislav
Exec="$DEST/MultiConverter" %F
Icon=multiconverter
Terminal=false
Categories=Utility;Office;
StartupWMClass=MultiConverter
Keywords=pdf;convert;converter;конвертер;jupyter;
EOF
chmod +x "$APPS/$DESKTOP_FILE"
update-desktop-database "$APPS" 2>/dev/null || true
gtk-update-icon-cache -q -t "$DATA/icons/hicolor" 2>/dev/null || true

# Значок на рабочем столе (в GNOME его ещё нужно «разрешить запуск» — делаем это сами)
if [ -d "$DESK" ]; then
  cp "$APPS/$DESKTOP_FILE" "$DESK/$DESKTOP_FILE"
  chmod +x "$DESK/$DESKTOP_FILE"
  gio set "$DESK/$DESKTOP_FILE" metadata::trusted true 2>/dev/null || true
fi

echo "MultiConverter установлен: $DEST"

# Подсказки, если чего-то не хватает
if command -v ldconfig >/dev/null 2>&1 && ! ldconfig -p 2>/dev/null | grep -q "libxcb-cursor.so.0"; then
  if [ "${XDG_SESSION_TYPE:-}" != "wayland" ]; then
    echo "[!] Для окна программы может понадобиться библиотека: sudo apt install libxcb-cursor0"
  fi
fi
if ! command -v google-chrome >/dev/null 2>&1 && ! command -v chromium >/dev/null 2>&1 &&
   ! command -v chromium-browser >/dev/null 2>&1 && ! command -v microsoft-edge >/dev/null 2>&1; then
  echo "[!] Для PDF из кода и ноутбуков нужен Chrome, Chromium или Edge (например: sudo snap install chromium)"
fi
if ! command -v soffice >/dev/null 2>&1; then
  echo "[!] Для документов Word/Excel/PowerPoint поставь LibreOffice: sudo apt install libreoffice"
fi
