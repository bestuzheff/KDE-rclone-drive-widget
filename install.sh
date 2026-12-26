#!/usr/bin/env bash
# Install or upgrade the Rclone Google Drive plasmoid for the current user.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
PKG_ID="org.bestuzheff.rclonedrive"
PKG_SRC="$ROOT/package/$PKG_ID"
HELPER="$PKG_SRC/contents/tools/rclone-drive-helper.py"

if ! command -v kpackagetool6 >/dev/null 2>&1; then
    echo "Ошибка: kpackagetool6 не найден. Установите пакет plasma-workspace (или аналог с KPackage)." >&2
    exit 1
fi

if [ ! -f "$PKG_SRC/metadata.json" ]; then
    echo "Ошибка: не найден пакет $PKG_SRC" >&2
    exit 1
fi

if ! command -v python3 >/dev/null 2>&1; then
    echo "Ошибка: python3 не найден в PATH (нужен для помощника виджета)." >&2
    exit 1
fi

chmod +x "$HELPER"
find "$PKG_SRC" -type d -name '__pycache__' -prune -exec rm -rf {} +

if kpackagetool6 --type Plasma/Applet --show "$PKG_ID" >/dev/null 2>&1; then
    kpackagetool6 --type Plasma/Applet --upgrade "$PKG_SRC"
else
    kpackagetool6 --type Plasma/Applet --install "$PKG_SRC"
fi

echo
echo "Готово. Виджет «Rclone Google Drive» установлен для пользователя $USER."
echo "Добавьте его на панель: правый клик по панели → «Добавить виджет…» → «Rclone Google Drive»."
echo "Если виджет уже был добавлен ранее, перезапустите plasmashell или перезайдите в сеанс,"
echo "чтобы подхватилась обновлённая версия QML."
