#!/bin/bash
# Assembles the static website into <out_dir> (default: _site):
# copies site/, adds the app icon and screenshot, and fills in the version.
set -euo pipefail

REPO_DIR="$(cd "$(dirname "${BASH_SOURCE[0]}")/.." && pwd)"
OUT="${1:-_site}"
VERSION="$(tr -d '[:space:]' < "$REPO_DIR/VERSION")"

rm -rf "$OUT"
mkdir -p "$OUT"
cp -r "$REPO_DIR/site/." "$OUT/"
rm -f "$OUT/build.sh"
mkdir -p "$OUT/assets"
cp "$REPO_DIR/icon.png" "$REPO_DIR/doc/screenshot.png" "$OUT/assets/"
find "$OUT" -name '*.html' -exec sed -i "s/__VERSION__/$VERSION/g" {} +
echo "Site assembled in $OUT (version $VERSION)"
