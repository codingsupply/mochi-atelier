#!/bin/sh
set -eu
cd "$(dirname "$0")"
if [ "$(id -u)" = 0 ]; then echo "Run without sudo." >&2; exit 1; fi
/usr/bin/python3 -c 'import gi, cairo; gi.require_version("Gtk","3.0"); from gi.repository import Gtk'
base="$HOME/.local"
app="$base/share/mochi-atelier"
desktop="$base/share/applications/aero-steuerung.desktop"
units="$HOME/.config/systemd/user"
install -d "$app/bin" "$app/lib" "$base/bin" "$base/share/applications" "$units"
install -m 755 bin/aero-steuerung "$app/bin/"
install -m 644 lib/*.py lib/atelier.css "$app/lib/"
install -m 755 lib/aero-skyrim-cooling "$app/lib/"
install -m 644 packaging/aero-skyrim-cooling.service "$units/"
install -Dm644 assets/mochi-atelier.png "$base/share/icons/hicolor/256x256/apps/mochi-atelier.png"
ln -sfn "$app/bin/aero-steuerung" "$base/bin/mochi-atelier"
ln -sfn "$app/bin/aero-steuerung" "$base/bin/aero-steuerung"
python3 - "$desktop" "$base/bin/mochi-atelier" <<'PY'
from pathlib import Path
import sys
exe=sys.argv[2].replace('%','%%')
for ch in ('\\','"','`','$'):
    exe=exe.replace(ch,'\\'+ch)
Path(sys.argv[1]).write_text(Path('packaging/aero-steuerung.desktop').read_text().replace('Exec=mochi-atelier','Exec="'+exe.replace('\\','\\\\')+'"'))
PY
systemctl --user daemon-reload || echo "Log in again to reload the profile service."
if command -v update-desktop-database >/dev/null; then update-desktop-database "$base/share/applications"; fi
echo "Installed. Search for Mochi Atelier or Aero Control."
