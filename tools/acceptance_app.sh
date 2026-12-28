#!/bin/bash
# Non-invasive native bundle check. No GUI launch or access to user profiles.
set -eu
APP="${1:-/Applications/BlenderMind.app}"
leftover() {
  local pat="$1"
  pgrep -fl "$pat" 2>/dev/null | grep -v "acceptance_app" | grep -v "pgrep" || true
}
# Vorbedingung: saubere Ausgangslage
for pattern in "$APP" "llama-server" "Blender.app/Contents/MacOS/Blender"; do
  if [ -n "$(leftover "$pattern")" ]; then
    echo "FAIL Vorbedingung: $pattern läuft bereits"
    exit 1
  fi
done

RES="$APP/Contents/Resources"
for binary in "$APP/Contents/MacOS/BlenderMind" "$RES/Blender.app/Contents/MacOS/Blender" "$RES/llama/bin/llama-server"; do
  [[ -f "$binary" && -x "$binary" ]] || { echo "Fehlendes Programm: $binary"; exit 1; }
done
for file in models/manifest.json agent/native.py agent/native_view.py agent/native_debug.py agent/native_items.py agent/live.py agent/lila_model.py; do
  [[ -s "$RES/$file" ]] || { echo "Fehlt: $file"; exit 1; }
done
for legacy in world agent/blend_source.py agent/foundation.py; do
  [[ ! -e "$RES/$legacy" ]] || { echo "Alte Ressource: $legacy"; exit 1; }
done
echo "PASS Paketstruktur. Interaktiver Start separat gemäß docs/NATIVE_LIVE.md."
