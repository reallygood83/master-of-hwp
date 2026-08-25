#!/usr/bin/env bash
set -euo pipefail

MODE="${1:-build}"
ROOT_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
PYTHON="${PYTHON:-$ROOT_DIR/.venv/bin/python}"
if [ ! -x "$PYTHON" ]; then
  PYTHON="${PYTHON_FALLBACK:-python3}"
fi

DIST_DIR="$ROOT_DIR/dist"
BUILD_DIR="$ROOT_DIR/build/pyinstaller-macos"
APP_BUNDLE="$DIST_DIR/MasterOfHwp.app"
APP_VERSION="${APP_VERSION:-0.8.3}"
WEB_DIR="$ROOT_DIR/studio/master_of_hwp_studio/web"
EDITOR_DIR="$ROOT_DIR/studio/master_of_hwp_studio/rhwp_editor"
ENTRYPOINT="$ROOT_DIR/studio/master_of_hwp_studio/desktop.py"

case "$MODE" in
  build|--build|verify|--verify)
    ;;
  clean|--clean)
    rm -rf "$APP_BUNDLE" "$BUILD_DIR"
    exit 0
    ;;
  *)
    echo "usage: $0 [build|--verify|--clean]" >&2
    exit 2
    ;;
esac

if ! "$PYTHON" -c 'import PyInstaller, webview' >/dev/null 2>&1; then
  echo "PyInstaller and pywebview are required in $PYTHON" >&2
  echo "install with: $PYTHON -m pip install -e 'studio[desktop]' pyinstaller" >&2
  exit 3
fi

if [ ! -f "$ENTRYPOINT" ] || [ ! -f "$WEB_DIR/index.html" ] || [ ! -f "$EDITOR_DIR/index.html" ]; then
  echo "desktop packaging inputs are incomplete" >&2
  exit 4
fi

pkill -x MasterOfHwp >/dev/null 2>&1 || true
rm -rf "$APP_BUNDLE" "$BUILD_DIR"

"$PYTHON" -m PyInstaller \
  --noconfirm \
  --clean \
  --onedir \
  --windowed \
  --name MasterOfHwp \
  --osx-bundle-identifier com.reallygood83.masterofhwp \
  --distpath "$DIST_DIR" \
  --workpath "$BUILD_DIR" \
  --specpath "$BUILD_DIR" \
  --paths "$ROOT_DIR/studio" \
  --add-data "$WEB_DIR:master_of_hwp_studio/web" \
  --add-data "$EDITOR_DIR:master_of_hwp_studio/rhwp_editor" \
  --collect-all webview \
  --hidden-import master_of_hwp_studio.desktop \
  --hidden-import master_of_hwp_studio.server \
  "$ENTRYPOINT"

test -d "$APP_BUNDLE"
test -f "$APP_BUNDLE/Contents/MacOS/MasterOfHwp"
test -f "$APP_BUNDLE/Contents/Resources/master_of_hwp_studio/rhwp_editor/index.html"
/usr/bin/plutil -replace CFBundleShortVersionString -string "$APP_VERSION" "$APP_BUNDLE/Contents/Info.plist"
/usr/bin/plutil -replace CFBundleVersion -string "$APP_VERSION" "$APP_BUNDLE/Contents/Info.plist"
/usr/bin/codesign --deep --force --sign - "$APP_BUNDLE"

if [ "$MODE" = "verify" ] || [ "$MODE" = "--verify" ]; then
  /usr/bin/open -n "$APP_BUNDLE"
  trap 'pkill -x MasterOfHwp >/dev/null 2>&1 || true' EXIT
  sleep 4
  pgrep -f "$APP_BUNDLE/Contents/MacOS/MasterOfHwp" >/dev/null
fi

echo "$APP_BUNDLE"
