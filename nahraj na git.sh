#!/usr/bin/env bash
# Nahraje projekt na GitHub (krovak1/herna).
#   ./"nahraj na git.sh"            – commit + push
#   ./"nahraj na git.sh" release    – navíc vydá release s balíčky z dist/
#                                     (chybějící balíčky dostaví, pokud je k tomu nástroj)
# Release potřebuje GitHub CLI: sudo dnf install gh && gh auth login
cd "$(dirname "$(readlink -f "$0")")"
REPO="https://github.com/krovak1/herna.git"
VER=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+?)\"',open('herna/core.py').read())[1])")
[ -d .git ] || { git init -b main; git remote add origin "$REPO"; }
git add -A
git commit -m "${2:-Aktualizace $(date '+%d.%m.%Y %H:%M')}" || true
git push -u origin main || exit 1

[ "$1" = "release" ] || exit 0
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
