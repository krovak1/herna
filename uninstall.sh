#!/usr/bin/env bash
# Odinstaluje aplikaci; hry, prefixy a knihovnu nechá (smaž ručně ~/.local/share/herna, ~/Games/Herna)
rm -rf "$HOME/.local/share/herna-app" "$HOME/.local/bin/herna" \
       "$HOME/.local/share/applications/herna.desktop" \
       "$HOME/.local/share/icons/hicolor/scalable/apps/herna.svg"
echo "Herna odinstalována. Ikony her (herna-*.desktop) a prefixy zůstaly."
