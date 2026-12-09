#!/usr/bin/env bash
# Nahraje projekt na GitHub (krovak1/herna).
#   ./"nahraj na git.sh"            – commit + push + release (pokud verze ještě není vydaná)
#   ./"nahraj na git.sh" release    – vynutí release / přenahraje balíčky
#   ./"nahraj na git.sh" kod        – jen commit + push
# Release potřebuje GitHub CLI: sudo dnf install gh && gh auth login
cd "$(dirname "$(readlink -f "$0")")"
REPO="https://github.com/krovak1/herna.git"
VER=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+?)\"',open('herna/core.py').read())[1])")
[ -d .git ] || { git init -b main; git remote add origin "$REPO"; }
git add -A
git commit -m "${2:-Aktualizace $(date '+%d.%m.%Y %H:%M')}" || true
git pull --rebase origin main 2>/dev/null || true      # změny nahrané odjinud
git push -u origin main || exit 1

[ "$1" = "kod" ] && exit 0
if [ "$1" != "release" ]; then
    command -v gh >/dev/null || { echo "Release: chybí GitHub CLI (sudo dnf install gh && gh auth login)."; exit 0; }
    gh release view "v$VER" >/dev/null 2>&1 && { echo "Release v$VER už existuje."; exit 0; }
fi
mkdir -p dist
ls dist/herna-"$VER"-*.rpm   >/dev/null 2>&1 || { command -v rpmbuild >/dev/null && ./build-rpm.sh; }
ls dist/herna_"$VER"_all.deb >/dev/null 2>&1 || { command -v dpkg-deb >/dev/null && ./build-deb.sh; }
ls dist/herna-"$VER"-*.pkg.tar.* >/dev/null 2>&1 || { command -v makepkg >/dev/null && ./build-arch.sh; }
FILES=$(ls dist/herna-"$VER"-*.rpm dist/herna_"$VER"_all.deb dist/herna-"$VER"-*.pkg.tar.* 2>/dev/null)
[ -n "$FILES" ] || { echo "V dist/ nejsou žádné balíčky verze $VER."; exit 1; }
echo "Balíčky do releasu:"; echo "$FILES"

NOTES="## Herna $VER

| Distribuce | Instalace |
|---|---|
| Fedora | \`sudo dnf install ./herna-$VER-1.noarch.rpm\` |
| Kubuntu / KDE Neon / Debian | \`sudo apt install ./herna_${VER}_all.deb\` |
| Arch / Manjaro | \`sudo pacman -U herna-$VER-1-any.pkg.tar.zst\` |

Doporučeno: \`umu-launcher\`, \`icoutils\`, \`winetricks\`."

if gh release view "v$VER" >/dev/null 2>&1; then
    gh release upload "v$VER" $FILES --clobber
else
    gh release create "v$VER" $FILES --target main --title "Herna $VER" --notes "$NOTES"
fi
