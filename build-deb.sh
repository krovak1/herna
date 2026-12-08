#!/usr/bin/env bash
# Sestaví .deb (Kubuntu / KDE Neon)
set -e
cd "$(dirname "$(readlink -f "$0")")"
VER=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+?)\"',open('herna/core.py').read())[1])")
R="build/deb/herna_$VER"; rm -rf build/deb
mkdir -p "$R/DEBIAN" "$R/usr/share/herna" "$R/usr/bin" "$R/usr/share/applications" "$R/usr/share/icons/hicolor/scalable/apps"
cp -r herna herna.py "$R/usr/share/herna/"
find "$R" -name __pycache__ -exec rm -rf {} +
printf '#!/bin/sh\nexec python3 /usr/share/herna/herna.py "$@"\n' > "$R/usr/bin/herna"; chmod 755 "$R/usr/bin/herna"
install -m644 herna.desktop "$R/usr/share/applications/"
install -m644 herna.svg "$R/usr/share/icons/hicolor/scalable/apps/"
cat > "$R/DEBIAN/control" <<CTL
Package: herna
Version: $VER
Architecture: all
Maintainer: Marek Chromý <marekchromy@seznam.cz>
Depends: python3, python3-pyqt6, udisks2
Recommends: icoutils, winetricks, gamemode, mangohud
Description: Jednoduchý správce her a prefixů pro Proton-GE
CTL
mkdir -p dist && dpkg-deb --build --root-owner-group "$R" "dist/herna_${VER}_all.deb"
