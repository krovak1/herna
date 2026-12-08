#!/usr/bin/env bash
# Sestaví balíček pro Arch / Manjaro z lokálních zdrojáků (makepkg, bez roota)
set -e
cd "$(dirname "$(readlink -f "$0")")"
VER=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+?)\"',open('herna/core.py').read())[1])")
B="build/arch"; rm -rf "$B"; mkdir -p "$B"
tar czf "$B/herna-$VER.tar.gz" --exclude=__pycache__ --transform "s,^,herna-$VER/," \
    herna herna.py herna.desktop herna.svg LICENSE README.md
sed -e "s/^pkgver=.*/pkgver=$VER/" -e "s|^source=.*|source=(\"herna-$VER.tar.gz\")|" PKGBUILD > "$B/PKGBUILD"
(cd "$B" && makepkg -f --nodeps)
mkdir -p dist && cp "$B"/*.pkg.tar.* dist/
echo "✔ Instalace: sudo pacman -U dist/herna-$VER-*.pkg.tar.zst"
