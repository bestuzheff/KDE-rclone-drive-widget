#!/usr/bin/env bash
# Run helper unit tests and pure QML logic tests.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

PYTHONDONTWRITEBYTECODE=1 python3 -m unittest discover -s tests -v

QML_BIN=""
if [ -x /usr/lib/qt6/bin/qml ]; then
    QML_BIN=/usr/lib/qt6/bin/qml
elif command -v qml6 >/dev/null 2>&1; then
    QML_BIN="$(command -v qml6)"
fi

if [ -n "$QML_BIN" ]; then
    # Qt logs console.log() to the journal on KDE systems, so success is
    # reported by the process exit code.
    QT_QPA_PLATFORM=offscreen "$QML_BIN" -f tests/logic_test.qml
    echo "QML logic tests: OK"
else
    echo "QML logic tests: skipped (Qt 6 qml runtime not found)"
fi
