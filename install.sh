#!/usr/bin/env bash
# Instalace Herny pro aktuálního uživatele (bez roota)
set -e
SRC="$(dirname "$(readlink -f "$0")")"
DEST="$HOME/.local/share/herna-app"
BIN="$HOME/.local/bin"
mkdir -p "$DEST" "$BIN" "$HOME/.local/share/applications" "$HOME/.local/share/icons/hicolor/scalable/apps"
rm -rf "$DEST/herna"
cp -r "$SRC/herna" "$SRC/herna.py" "$SRC/requirements.txt" "$DEST/"
cp "$SRC/herna.svg" "$HOME/.local/share/icons/hicolor/scalable/apps/herna.svg"
cat > "$BIN/herna" <<EOS
#!/usr/bin/env bash
exec python3 "$DEST/herna.py" "\$@"
EOS
chmod +x "$BIN/herna"
sed "s|^Exec=.*|Exec=$BIN/herna %f|" "$SRC/herna.desktop" > "$HOME/.local/share/applications/herna.desktop"
update-desktop-database "$HOME/.local/share/applications" 2>/dev/null || true

python3 -c "import PyQt6.QtWidgets" 2>/dev/null || {
    echo "⚠ Chybí PyQt6. Fedora: sudo dnf install python3-pyqt6 | Ubuntu: sudo apt install python3-pyqt6"; }
command -v umu-run >/dev/null || echo "Tip: nainstaluj umu-launcher (sudo dnf install umu-launcher) pro lepší kompatibilitu."
command -v wrestool >/dev/null || echo "Tip: icoutils (sudo dnf install icoutils) = ikony her vytažené přímo z .exe."
echo "✔ Herna nainstalována. Spusť z nabídky Start nebo příkazem: herna"
