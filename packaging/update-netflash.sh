#!/bin/bash
# Copies netflash.sh from the banana-a20 repository into this one.
#
# Usage: packaging/update-netflash.sh [LOCAL_FILE]
# Without an argument the file is downloaded from the master branch.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")/.."
URL="https://raw.githubusercontent.com/cyryllo/banana-a20/master/netflash/netflash.sh"
TMP="$(mktemp)"
trap 'rm -f "$TMP"' EXIT
if [ -n "${1:-}" ]; then cp "$1" "$TMP"; else curl -fsSL -o "$TMP" "$URL"; fi
bash -n "$TMP"
# The window reads the "@netflash" lines, so an older version is useless here.
grep -q -- '--machine)' "$TMP" || { echo "This netflash.sh has no --machine option" >&2; exit 1; }
install -m 755 "$TMP" netflash.sh
echo "netflash.sh updated: $(sha256sum netflash.sh | cut -c1-12)"
