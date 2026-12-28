#!/usr/bin/env bash
# Build a self-contained KanaQuiz AppImage.
# Requirements: python3 with tkinter, PyInstaller, curl, desktop-file-utils.
set -euo pipefail

ROOT="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

APP_ID="io.github.iz0fiu.KanaQuiz"
VERSION="$(python3 -c 'import kanaquiz; print(kanaquiz.__version__)')"
ARCH="$(uname -m)"
APPDIR="$ROOT/AppDir"
OUT="$ROOT/dist/KanaQuiz-${VERSION}-${ARCH}.AppImage"

rm -rf "$APPDIR" "$ROOT/build" "$ROOT/dist"

# 1) Bundle Python + Tkinter + the app with PyInstaller (onedir)
python3 -m PyInstaller \
    --noconfirm --clean --onedir --windowed \
    --name kanaquiz \
    --paths "$ROOT" \
    --add-data "$ROOT/assets/io.github.iz0fiu.KanaQuiz.png:assets" \
    --workpath "$ROOT/build/pyinstaller" \
    --specpath "$ROOT/build" \
    --distpath "$ROOT/dist/pyinstaller" \
    "$ROOT/packaging/launcher.py"

# 2) Assemble the AppDir
mkdir -p "$APPDIR/usr/bin" \
         "$APPDIR/usr/share/applications" \
         "$APPDIR/usr/share/icons/hicolor/256x256/apps" \
         "$APPDIR/usr/share/metainfo"

cp -a "$ROOT/dist/pyinstaller/kanaquiz" "$APPDIR/usr/bin/kanaquiz"

cp "$ROOT/packaging/$APP_ID.desktop" "$APPDIR/$APP_ID.desktop"
cp "$ROOT/packaging/$APP_ID.desktop" "$APPDIR/usr/share/applications/$APP_ID.desktop"
cp "$ROOT/packaging/$APP_ID.metainfo.xml" "$APPDIR/usr/share/metainfo/$APP_ID.metainfo.xml"
cp "$ROOT/assets/io.github.iz0fiu.KanaQuiz-256.png" "$APPDIR/$APP_ID.png"
cp "$ROOT/assets/io.github.iz0fiu.KanaQuiz-256.png" "$APPDIR/usr/share/icons/hicolor/256x256/apps/$APP_ID.png"

cat > "$APPDIR/AppRun" <<'EOF'
#!/bin/sh
HERE="$(dirname "$(readlink -f "$0")")"
exec "$HERE/usr/bin/kanaquiz/kanaquiz" "$@"
EOF
chmod +x "$APPDIR/AppRun"

# 3) Build the AppImage
TOOL="$ROOT/build/appimagetool"
if [ ! -x "$TOOL" ]; then
    curl -fsSL -o "$TOOL" \
        "https://github.com/AppImage/appimagetool/releases/download/continuous/appimagetool-${ARCH}.AppImage"
    chmod +x "$TOOL"
fi
ARCH="$ARCH" "$TOOL" --appimage-extract-and-run --no-appstream "$APPDIR" "$OUT"

echo "Built: $OUT"
