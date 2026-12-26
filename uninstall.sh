#!/usr/bin/env bash
# Remove the plasmoid and its local quota cache.
set -euo pipefail

PKG_ID="org.bestuzheff.rclonedrive"

if command -v kpackagetool6 >/dev/null 2>&1; then
    kpackagetool6 --type Plasma/Applet --remove "$PKG_ID" || true
fi

rm -rf "${XDG_CACHE_HOME:-$HOME/.cache}/rclone-drive-widget"
echo "Виджет $PKG_ID удалён (если он ещё стоял на панели, уберите пустой placeholder в режиме редактирования панели)."
