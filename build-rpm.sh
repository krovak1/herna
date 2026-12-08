#!/usr/bin/env bash
# Sestaví noarch RPM (Fedora). Potřeba: sudo dnf install rpm-build
set -e
cd "$(dirname "$(readlink -f "$0")")"
VER=$(python3 -c "import re;print(re.search(r'VERSION = \"(.+?)\"',open('herna/core.py').read())[1])")
TOP="$PWD/build/rpm"; rm -rf "$TOP"; mkdir -p "$TOP"/{SOURCES,SPECS,BUILD,RPMS,SRPMS}
tar czf "$TOP/SOURCES/herna-$VER.tar.gz" --transform "s,^,herna-$VER/," --exclude=__pycache__ herna herna.py herna.desktop herna.svg requirements.txt README.md LICENSE
cat > "$TOP/SPECS/herna.spec" <<SPEC
Name:           herna
Version:        $VER
Release:        1%{?dist}
Summary:        Jednoduchý správce her a prefixů pro Proton-GE
License:        MIT
BuildArch:      noarch
Source0:        herna-%{version}.tar.gz
Requires:       python3 python3-pyqt6 udisks2 util-linux
Recommends:     umu-launcher icoutils winetricks gamemode mangohud
%global __brp_mangle_shebangs %{nil}
%description
Přetáhni instalátor, ISO nebo vlož disk – Herna vytvoří Proton prefix,
doporučí verzi podle ProtonDB, nainstaluje hru a přidá ikonu do menu.
%prep
%setup -q
%install
mkdir -p %{buildroot}/usr/share/herna %{buildroot}/usr/bin %{buildroot}/usr/share/applications %{buildroot}/usr/share/icons/hicolor/scalable/apps
cp -r herna herna.py %{buildroot}/usr/share/herna/
printf '#!/bin/sh\nexec python3 /usr/share/herna/herna.py "\$@"\n' > %{buildroot}/usr/bin/herna
chmod 755 %{buildroot}/usr/bin/herna
install -m644 herna.desktop %{buildroot}/usr/share/applications/herna.desktop
install -m644 herna.svg %{buildroot}/usr/share/icons/hicolor/scalable/apps/herna.svg
%files
/usr/share/herna
/usr/bin/herna
/usr/share/applications/herna.desktop
/usr/share/icons/hicolor/scalable/apps/herna.svg
%license LICENSE
SPEC
rpmbuild --define "_topdir $TOP" -bb "$TOP/SPECS/herna.spec"
mkdir -p dist && cp "$TOP"/RPMS/noarch/*.rpm dist/
echo "✔ $(ls dist/*.rpm)"
