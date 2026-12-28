#!/bin/bash
# Builds two Debian packages into dist/:
#   pisafe_<ver>-1_all.deb      - the upstream pisafe CLI + PiShrink (pishrink.sh)
#   pisafe-gui_<ver>_all.deb    - this GUI, depending on the pisafe package
#
# Usage: packaging/build-deb.sh [gui|pisafe|all]   (default: all)
#
# Upstream sources are downloaded at build time. To build from local copies
# instead, set PISAFE_SRC=/path/to/pisafe and/or PISHRINK_SRC=/path/to/pishrink.sh
# (and optionally PISAFE_ICON_SRC=/path/to/pisafe_icon.png).
#
# Maintainer field: DEBFULLNAME/DEBEMAIL, falling back to git config and then
# to the author of the current commit (e.g. on CI runners).
set -euo pipefail
umask 022

TARGET="${1:-all}"
REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
DIST_DIR="$REPO_DIR/dist"
BUILD_DIR="$(mktemp -d)"
trap 'rm -rf "$BUILD_DIR"' EXIT

PISAFE_URL="https://raw.githubusercontent.com/RichardMidnight/pi-safe/main/pisafe"
PISAFE_ICON_URL="https://raw.githubusercontent.com/RichardMidnight/pi-safe/main/pisafe_icon.png"
PISHRINK_URL="https://raw.githubusercontent.com/Drewsif/PiShrink/master/pishrink.sh"

git_value() {  # git_value <config key> <log format>
    git -C "$REPO_DIR" config "$1" 2>/dev/null \
        || git -C "$REPO_DIR" log -1 --format="$2" 2>/dev/null \
        || true
}
NAME="${DEBFULLNAME:-$(git_value user.name %an)}"
EMAIL="${DEBEMAIL:-$(git_value user.email %ae)}"
NAME="${NAME:-PiSafe GUI}"
EMAIL="${EMAIL:-noreply@localhost}"
MAINTAINER="$NAME <$EMAIL>"

for tool in dpkg-deb install sed; do
    command -v "$tool" >/dev/null || { echo "Missing tool: $tool" >&2; exit 1; }
done
mkdir -p "$DIST_DIR"

fetch() {  # fetch <local override or empty> <url> <dest>
    if [ -n "$1" ]; then
        cp "$1" "$3"
    else
        echo "==> Downloading $2"
        wget -q "$2" -O "$3"
    fi
}

installed_size() {  # in KiB, excluding DEBIAN/
    du -sk --exclude=DEBIAN "$1" | cut -f1
}

build_pisafe() {
    local src="$BUILD_DIR/src-pisafe"
    mkdir -p "$src"
    fetch "${PISAFE_SRC:-}" "$PISAFE_URL" "$src/pisafe"
    fetch "${PISHRINK_SRC:-}" "$PISHRINK_URL" "$src/pishrink.sh"
    fetch "${PISAFE_ICON_SRC:-}" "$PISAFE_ICON_URL" "$src/pisafe_icon.png"

    # Read versions without executing the downloaded scripts.
    local ver pishrink_ver
    ver="$(sed -n 's/^SCRIPTVER="\([0-9.]*\)".*/\1/p' "$src/pisafe" | head -n1)"
    pishrink_ver="$(sed -n 's/^version="\(.*\)"/\1/p' "$src/pishrink.sh" | head -n1)"
    [ -n "$ver" ] || { echo "Could not read SCRIPTVER from pisafe" >&2; exit 1; }
    local debver="${ver}-1"

    local root="$BUILD_DIR/pisafe"
    install -Dm755 "$src/pisafe" "$root/usr/bin/pisafe"
    install -Dm755 "$src/pishrink.sh" "$root/usr/bin/pishrink.sh"
    install -Dm644 "$src/pisafe_icon.png" "$root/usr/share/icons/hicolor/64x64/apps/pisafe.png"

    # Updates come from the package manager: don't let pisafe check for
    # (and offer to install) updates into /usr/local/bin by default, which
    # would shadow the packaged binary. 'pisafe update' still works manually.
    sed -i 's/^\(\s*config_var_set check_for_updates_on_startup\) on /\1 off /' "$root/usr/bin/pisafe"
    grep -q 'check_for_updates_on_startup off' "$root/usr/bin/pisafe" \
        || { echo "Failed to patch pisafe update default" >&2; exit 1; }

    install -d "$root/usr/share/applications"
    cat > "$root/usr/share/applications/pisafe.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=PiSafe
Comment=Flash and back up disk images (SD cards, USB drives) - terminal interface
Exec=pisafe
Icon=pisafe
Terminal=true
Categories=Utility;
EOF

    install -d "$root/usr/share/doc/pisafe"
    cat > "$root/usr/share/doc/pisafe/copyright" <<EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: pisafe
Source: https://github.com/RichardMidnight/pi-safe

Files: usr/bin/pisafe usr/share/icons/hicolor/64x64/apps/pisafe.png
Copyright: 2018-2023 Richard Reed (RichardMidnight)
License: GPL-3.0+
 On Debian systems, the full text of the GNU General Public License
 version 3 can be found in /usr/share/common-licenses/GPL-3.
Comment: The default of check_for_updates_on_startup is changed to "off".

Files: usr/bin/pishrink.sh
Copyright: Drew Bonasera and PiShrink contributors
License: MIT
Source: https://github.com/Drewsif/PiShrink (version $pishrink_ver)
 Permission is hereby granted, free of charge, to any person obtaining a copy
 of this software and associated documentation files (the "Software"), to deal
 in the Software without restriction, including without limitation the rights
 to use, copy, modify, merge, publish, distribute, sublicense, and/or sell
 copies of the Software, and to permit persons to whom the Software is
 furnished to do so, subject to the following conditions:
 .
 The above copyright notice and this permission notice shall be included in all
 copies or substantial portions of the Software.
 .
 THE SOFTWARE IS PROVIDED "AS IS", WITHOUT WARRANTY OF ANY KIND, EXPRESS OR
 IMPLIED, INCLUDING BUT NOT LIMITED TO THE WARRANTIES OF MERCHANTABILITY,
 FITNESS FOR A PARTICULAR PURPOSE AND NONINFRINGEMENT. IN NO EVENT SHALL THE
 AUTHORS OR COPYRIGHT HOLDERS BE LIABLE FOR ANY CLAIM, DAMAGES OR OTHER
 LIABILITY, WHETHER IN AN ACTION OF CONTRACT, TORT OR OTHERWISE, ARISING FROM,
 OUT OF OR IN CONNECTION WITH THE SOFTWARE OR THE USE OR OTHER DEALINGS IN THE
 SOFTWARE.
EOF

    install -d "$root/DEBIAN"
    cat > "$root/DEBIAN/control" <<EOF
Package: pisafe
Version: $debver
Architecture: all
Maintainer: $MAINTAINER
Installed-Size: $(installed_size "$root")
Depends: bash, coreutils, util-linux, zip, unzip, pv, bc, whiptail, file, nano, parted, e2fsprogs, gzip, wget
Recommends: xz-utils, pigz, zstd, dosfstools, exfatprogs, ntfs-3g, udisks2
Section: utils
Priority: optional
Homepage: https://github.com/RichardMidnight/pi-safe
Description: flash and back up disk images to/from SD cards and USB drives
 PiSafe copies whole SD cards and USB drives to image files (optionally
 shrinking and compressing them) and writes .img/.iso/.zip/.xz/.gz/.zst
 images back to removable media. It also formats drives. Works with any
 disk image - Raspberry Pi OS, Linux ISOs, bootable USB sticks and more.
 .
 This package also ships PiShrink (pishrink.sh), used to shrink backups.
EOF
    cat > "$root/DEBIAN/postinst" <<'EOF'
#!/bin/sh
set -e
if [ "$1" = "configure" ] && [ -x /usr/local/bin/pisafe ]; then
    echo "NOTE: /usr/local/bin/pisafe (a manual install) takes precedence over"
    echo "      /usr/bin/pisafe from this package. Remove it to use the packaged one:"
    echo "      sudo rm /usr/local/bin/pisafe"
fi
exit 0
EOF
    chmod 755 "$root/DEBIAN/postinst"

    dpkg-deb --root-owner-group --build "$root" "$DIST_DIR/pisafe_${debver}_all.deb" >/dev/null
    echo "==> Built $DIST_DIR/pisafe_${debver}_all.deb (pisafe $ver, PiShrink $pishrink_ver)"
}

build_gui() {
    local ver
    ver="$(tr -d '[:space:]' < "$REPO_DIR/VERSION")"
    local root="$BUILD_DIR/pisafe-gui"
    local share="$root/usr/share/pisafe-gui"

    for f in pisafe_gui.py db.py netboard.py translations.py; do
        install -Dm644 "$REPO_DIR/$f" "$share/$f"
    done
    install -Dm755 "$REPO_DIR/netflash.sh" "$share/netflash.sh"
    install -Dm644 "$REPO_DIR/VERSION" "$share/VERSION"
    install -Dm644 "$REPO_DIR/icon.png" "$share/icon.png"
    install -Dm644 "$REPO_DIR/icon.png" "$root/usr/share/icons/hicolor/256x256/apps/pisafe-gui.png"

    install -d "$root/usr/bin"
    cat > "$root/usr/bin/pisafe-gui" <<'EOF'
#!/bin/sh
exec /usr/bin/python3 /usr/share/pisafe-gui/pisafe_gui.py "$@"
EOF
    chmod 755 "$root/usr/bin/pisafe-gui"

    install -d "$root/usr/share/applications"
    cat > "$root/usr/share/applications/pisafe-gui.desktop" <<EOF
[Desktop Entry]
Type=Application
Name=PiSafe GUI
Comment=Flash and back up disk images (ISO/IMG) to SD cards and USB drives
Comment[pl]=Wgrywanie i backup obrazów dysków (ISO/IMG) na karty SD i pendrive'y
Exec=pisafe-gui
Icon=pisafe-gui
Terminal=false
Categories=Utility;
Keywords=flash;iso;img;usb;sd;backup;image;raspberry;
EOF

    install -d "$root/usr/share/doc/pisafe-gui"
    cat > "$root/usr/share/doc/pisafe-gui/copyright" <<EOF
Format: https://www.debian.org/doc/packaging-manuals/copyright-format/1.0/
Upstream-Name: pisafe-gui
Source: https://github.com/cyryllo/pisafe-gui

Files: *
Copyright: $NAME
License: GPL-3.0+
 On Debian systems, the full text of the GNU General Public License
 version 3 can be found in /usr/share/common-licenses/GPL-3.
EOF

    install -d "$root/DEBIAN"
    cat > "$root/DEBIAN/control" <<EOF
Package: pisafe-gui
Version: $ver
Architecture: all
Maintainer: $MAINTAINER
Installed-Size: $(installed_size "$root")
Depends: python3 (>= 3.7), python3-pyqt5, pisafe (>= 1.2.11), pv, coreutils, util-linux, pkexec | policykit-1, xdg-utils, openssh-client (>= 1:8.4), curl, xz-utils, iproute2, iputils-ping
Recommends: sqlite3, zstd
Section: utils
Priority: optional
Homepage: https://github.com/cyryllo/pisafe-gui
Description: graphical tool to flash and back up disk images (SD/USB)
 PiSafe GUI is a PyQt5 interface for pisafe. It writes disk images
 (.img, .iso, .zip, .xz, .gz, .zst) to SD cards, USB flash drives and other
 removable disks - Raspberry Pi OS, Linux installation ISOs, bootable
 USB sticks and more - and backs such drives up to image files.
 .
 Features: flashing to several disks at once, write verification and
 image checksum checks, versioned backups grouped into projects, quick
 formatting, and protection against overwriting the system disk. It can
 also write an image to a running ARM board over the network
 (experimental), without taking the card out of the board.
EOF
    cat > "$root/DEBIAN/prerm" <<'EOF'
#!/bin/sh
set -e
rm -rf /usr/share/pisafe-gui/__pycache__
exit 0
EOF
    chmod 755 "$root/DEBIAN/prerm"

    dpkg-deb --root-owner-group --build "$root" "$DIST_DIR/pisafe-gui_${ver}_all.deb" >/dev/null
    echo "==> Built $DIST_DIR/pisafe-gui_${ver}_all.deb"
}

case "$TARGET" in
    pisafe) build_pisafe ;;
    gui)    build_gui ;;
    all)    build_pisafe; build_gui ;;
    *)      echo "Usage: $0 [gui|pisafe|all]" >&2; exit 1 ;;
esac
