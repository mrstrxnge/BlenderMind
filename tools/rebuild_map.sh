#!/bin/bash
# Baut ein Karten-Paket (maps/<Name>/) aus dessen source.blend neu (Physik + world.blend + USDZ).
#   tools/rebuild_map.sh ["$HOME/Library/Application Support/BlenderMind/maps/Map_200x200"]
set -euo pipefail
PACK="${1:-$HOME/Library/Application Support/BlenderMind/maps/Map_200x200}"
REPO="$(cd "$(dirname "$0")/.." && pwd)"
SRC="$PACK/source.blend"
[ -f "$SRC" ] || { echo "FEHLT: $SRC (bearbeitbare .blend muss im Kartenordner als source.blend liegen)"; exit 1; }
BL="${BM_BLENDER:-/Applications/Blender.app/Contents/MacOS/Blender}"
[ -x "$BL" ] || BL="/Applications/BlenderMind.app/Contents/Resources/Blender.app/Contents/MacOS/Blender"
echo "Baue $(basename "$PACK") aus source.blend …"
BM_PACK_DIR="$PACK" "$BL" -b "$SRC" --python-exit-code 1 -P "$REPO/world/build_flatmap.py" 2>&1 | grep -E "^CVF|Error|Traceback" || true
echo "FERTIG: $PACK"
