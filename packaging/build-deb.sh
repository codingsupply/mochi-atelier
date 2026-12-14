#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
dest=$(mktemp -d)
trap 'rm -rf "$dest"' EXIT
mkdir -p dist "$dest/DEBIAN" "$dest/usr/bin"
cat > "$dest/DEBIAN/control" <<'EOF'
Package: mochi-atelier
Version: 0.2.0~alpha1
Architecture: all
Section: utils
Priority: optional
Maintainer: codingsupply <139793317+codingsupply@users.noreply.github.com>
Homepage: https://github.com/codingsupply/mochi-atelier
Depends: python3 (>= 3.10), python3-gi, python3-gi-cairo, gir1.2-gtk-3.0, python3-cairo, libusb-1.0-0
Description: Fan profiles, telemetry and RGB lighting for the Gigabyte AERO 15 XD
 Community GTK desktop utility with a read-only preview on unknown models.
EOF
app="$dest/usr/lib/mochi-atelier"
install -d "$app/lib" "$app/bin" "$dest/usr/lib/systemd/user"
install -m755 bin/aero-steuerung "$app/bin/"
install -m755 lib/aero-skyrim-cooling "$app/lib/"
install -m644 lib/*.py lib/atelier.css "$app/lib/"
ln -s ../lib/mochi-atelier/bin/aero-steuerung "$dest/usr/bin/mochi-atelier"
sed 's@%h/.local/share/@/usr/lib/@g' packaging/aero-skyrim-cooling.service > "$dest/usr/lib/systemd/user/aero-skyrim-cooling.service"
sed 's@%h/.local/share/@/usr/lib/@g' packaging/mochi-lights.service > "$dest/usr/lib/systemd/user/mochi-lights.service"
install -Dm644 packaging/aero-steuerung.desktop "$dest/usr/share/applications/aero-steuerung.desktop"
install -Dm644 assets/mochi-atelier.png "$dest/usr/share/icons/hicolor/256x256/apps/mochi-atelier.png"
install -Dm644 LICENSE "$dest/usr/share/doc/mochi-atelier/copyright"
install -Dm644 README.md "$dest/usr/share/doc/mochi-atelier/README.md"
dpkg-deb --root-owner-group --build "$dest" dist/mochi-atelier_0.2.0-alpha1_all.deb
(cd dist && sha256sum mochi-atelier_0.2.0-alpha1_all.deb > SHA256SUMS)
