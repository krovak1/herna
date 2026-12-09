# Maintainer: Marek Chromý <marekchromy@seznam.cz>
pkgname=herna
pkgver=1.2.3
pkgrel=1
pkgdesc="Jednoduchý správce Windows her a prefixů pro Proton-GE (instalace z ISO/disku/instalátoru, ProtonDB, ikony v menu)"
arch=('any')
url="https://github.com/krovak1/herna"
license=('MIT')
depends=('python' 'python-pyqt6' 'udisks2' 'util-linux')
optdepends=('umu-launcher: spouštění ve stejném prostředí jako Steam (protonfixes)'
            'icoutils: ikony her vytažené z .exe'
            'winetricks: úpravy prefixu'
            'gamemode: Feral GameMode'
            'mangohud: overlay s FPS')
source=("$pkgname-$pkgver.tar.gz::https://github.com/krovak1/herna/archive/refs/tags/v$pkgver.tar.gz")
sha256sums=('SKIP')

package() {
    cd "$srcdir/$pkgname-$pkgver"
    install -d "$pkgdir/usr/share/herna" "$pkgdir/usr/bin"
    cp -r herna herna.py "$pkgdir/usr/share/herna/"
    find "$pkgdir" -name __pycache__ -prune -exec rm -rf {} +
    printf '#!/bin/sh\nexec python3 /usr/share/herna/herna.py "$@"\n' > "$pkgdir/usr/bin/herna"
    chmod 755 "$pkgdir/usr/bin/herna"
    install -Dm644 herna.desktop "$pkgdir/usr/share/applications/herna.desktop"
    install -Dm644 herna.svg "$pkgdir/usr/share/icons/hicolor/scalable/apps/herna.svg"
    install -Dm644 LICENSE "$pkgdir/usr/share/licenses/$pkgname/LICENSE"
}
