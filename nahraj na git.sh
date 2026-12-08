#!/usr/bin/env bash
# Nahraje projekt na GitHub (krovak1/herna); s parametrem "release" sestaví balíčky a vydá release
cd "$(dirname "$(readlink -f "$0")")"
REPO="https://github.com/krovak1/herna.git"
VER=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+?)\"',open('herna/core.py').read())[1])")
[ -d .git ] || { git init -b main; git remote add origin "$REPO"; }
git add -A
git commit -m "${2:-Aktualizace $(date '+%d.%m.%Y %H:%M')}" || true
git push -u origin main
if [ "$1" = "release" ]; then
    rm -rf dist
    ./build-rpm.sh && ./build-deb.sh
    command -v makepkg >/dev/null && ./build-arch.sh
    git tag -f "v$VER" && git push -f origin "v$VER"
    gh release create "v$VER" dist/* --title "Herna $VER" --notes "Herna $VER" 2>/dev/null \
        || gh release upload "v$VER" dist/* --clobber
fi
