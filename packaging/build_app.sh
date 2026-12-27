#!/bin/bash
# Baut BlenderMind.app (+ DMG) für ein Modell.
# BM_DIST_DIR: optionaler absoluter, noch nicht vorhandener Ausgabeordner.
set -euo pipefail

MODEL="${1:-35-4b}"
shift || true
DO_DMG=0
DO_INSTALL=0
for a in "$@"; do
  case "$a" in
    --dmg) DO_DMG=1 ;;
    --install) DO_INSTALL=1 ;;
    *) echo "unbekannte Option: $a" >&2; exit 2 ;;
  esac
done

if [[ -n "${BM_TEST_YARD:-}" && "$DO_INSTALL" == 1 ]]; then
  echo "Test-Yard darf die installierte App nicht ersetzen." >&2
  exit 2
fi

case "$MODEL" in
  35-4b) M_FILE="qwen35-4b-q4.gguf"; MM_FILE="qwen35-4b-mmproj.gguf"; M_LABEL="Qwen3.5 4B" ;;
  35-2b) M_FILE="qwen35-2b-q4.gguf"; MM_FILE="qwen35-2b-mmproj.gguf"; M_LABEL="Qwen3.5 2B (Turbo)" ;;
  lfm3-2b) M_FILE="lfm3vl-2b-q4.gguf"; MM_FILE="lfm3vl-2b-mmproj.gguf"; M_LABEL="LFM3-VL 2B" ;;
  8b) M_FILE="qwen3vl-8b-q4.gguf"; MM_FILE="qwen3vl-8b-mmproj.gguf"; M_LABEL="Qwen3-VL 8B" ;;
  4b) M_FILE="qwen3vl-4b-q4.gguf"; MM_FILE="qwen3vl-4b-mmproj.gguf"; M_LABEL="Qwen3-VL 4B" ;;
  *) echo "Modell: 35-4b | 35-2b | lfm3-2b | 8b | 4b" >&2; exit 2 ;;
esac

ROOT="$(cd "$(dirname "$0")/.." && pwd)"
APP_NAME="BlenderMind"
DIST="$ROOT/dist"
# Bauen/Signieren in $TMPDIR, nicht auf dem Desktop: dort setzt macOS FinderInfo-
# /fileprovider-Attribute, die codesign ablehnt ("detritus not allowed").
WORK="$(mktemp -d "${TMPDIR:-/tmp}/blendermind_build.XXXXXXXX")"
trap 'rm -rf -- "$WORK"' EXIT
APP="$WORK/$APP_NAME.app"
RES="$APP/Contents/Resources"
export DEVELOPER_DIR="${DEVELOPER_DIR:-/Applications/Xcode.app/Contents/Developer}"
BLENDER_APP="/Applications/Blender.app"
LLAMA_PREFIX="/opt/homebrew/opt/llama.cpp"
GGML_LIB="/opt/homebrew/opt/ggml/lib"
OPENSSL_LIB="/opt/homebrew/opt/openssl@4/lib"
OMP_LIB="/opt/homebrew/opt/libomp/lib"

echo "== 1/6 Xcode-Build"
DD="$WORK/dd"
# xcodegen also writes into the checkout. Lock before touching any shared output.
LOCK="$ROOT/.bm-build.lock"
if ! mkdir "$LOCK"; then
  echo "Build-Sperre nicht verfügbar: $LOCK" >&2
  exit 1
fi
trap 'rmdir "$LOCK"; rm -rf -- "$WORK"' EXIT
if [[ -n "${BM_DIST_DIR:-}" ]]; then
  [[ "$BM_DIST_DIR" == /* ]] || { echo "BM_DIST_DIR muss absolut sein." >&2; exit 2; }
  DIST="$BM_DIST_DIR"
  mkdir "$DIST" || { echo "Neues Ausgabeverzeichnis erforderlich." >&2; exit 1; }
else
  mkdir -p "$DIST"
fi
(cd "$ROOT/app/BlenderMind" && xcodegen generate >/dev/null && \
  xcodebuild -project BlenderMind.xcodeproj -scheme BlenderMind -configuration Release \
    -derivedDataPath "$DD" build >/dev/null)
ditto "$DD/Build/Products/Release/$APP_NAME.app" "$APP"
mkdir -p "$APP/Contents/Resources"
cp "$ROOT/app/BlenderMind/Resources/AppIcon.icns" "$APP/Contents/Resources/AppIcon.icns"   # App-Icon

echo "== 2/6 Blender bündeln"
ditto "$BLENDER_APP" "$RES/Blender.app"

echo "== 3/6 llama-server bündeln"
mkdir -p "$RES/llama/bin" "$RES/llama/lib"
cp "$LLAMA_PREFIX/bin/llama-server" "$RES/llama/bin/llama-server"
cp -L "$LLAMA_PREFIX/lib/libllama.1.dylib" "$LLAMA_PREFIX/lib/libllama-common.1.dylib" \
      "$LLAMA_PREFIX/lib/libllama-server-impl.dylib" "$LLAMA_PREFIX/lib/libmtmd.1.dylib" "$RES/llama/lib/"
cp -L "$GGML_LIB/libggml.1.dylib" "$GGML_LIB/libggml-base.1.dylib" "$RES/llama/lib/"
cp -L "$OPENSSL_LIB/libssl.4.dylib" "$OPENSSL_LIB/libcrypto.4.dylib" "$RES/llama/lib/"
cp -L "$OMP_LIB/libomp.dylib" "$RES/llama/lib/"
chmod -R u+w "$RES/llama"

# Absolute Homebrew-Pfade → @rpath/<name>; libs bekommen @loader_path als rpath
fix_file() {
  local f="$1"
  otool -L "$f" | tail -n +2 | awk '{print $1}' | while read -r dep; do
    case "$dep" in
      /opt/homebrew/*)
        base="$(basename "$dep")"
        if [ ! -f "$RES/llama/lib/$base" ]; then echo "FEHLT: $base (für $f)" >&2; exit 3; fi
        install_name_tool -change "$dep" "@rpath/$base" "$f"
        ;;
    esac
  done
  codesign --force -s - "$f" || { echo "codesign fehlgeschlagen: $f" >&2; exit 1; }
}
for lib in "$RES/llama/lib"/*.dylib; do
  install_name_tool -id "@rpath/$(basename "$lib")" "$lib"
  if ! otool -l "$lib" | grep -q "@loader_path"; then
    install_name_tool -add_rpath "@loader_path" "$lib"
  fi
  fix_file "$lib"
done
fix_file "$RES/llama/bin/llama-server"

echo "== 4/6 Modell + Agent-Dateien"
mkdir -p "$RES/models"
cp "$ROOT/models/$M_FILE" "$ROOT/models/$MM_FILE" "$RES/models/"
printf '[{"id":"%s","label":"%s","model":"%s","mmproj":"%s"}]\n' "$MODEL" "$M_LABEL" "$M_FILE" "$MM_FILE" > "$RES/models/manifest.json"
mkdir -p "$RES/world" "$RES/agent"

cp "$ROOT"/agent/*.py "$RES/agent/"
if [ -n "${BM_TEST_YARD:-}" ]; then
  # Distinct preferences domain and disposable profiles even after Finder relaunch.
  /usr/libexec/PlistBuddy -c 'Set :CFBundleIdentifier com.mrstrxnge.blendermind.yardtest' "$APP/Contents/Info.plist"
  cp "$BM_TEST_YARD/world.blend" "$BM_TEST_YARD/city.json" "$RES/world/"
else
cp "$ROOT/world/world.blend" "$RES/world/world.blend"
cp "$ROOT/world/city.json" "$RES/world/city.json"
cp "$ROOT/world/city.usdz" "$RES/world/city.usdz"
cp "$ROOT/world/char_robot.usdz" "$RES/world/char_robot.usdz"
fi
cp "$ROOT"/world/*.py "$RES/world/"          # Builder-Skripte (Auto-Neubau bearbeiteter Karten)
[ -z "${BM_TEST_YARD:-}" ] && [ -f "$ROOT/world/objekte.json" ] && cp "$ROOT/world/objekte.json" "$RES/world/objekte.json"   # Namen für "geh zu <Name>"
mkdir -p "$RES/assets/chars"                 # Figuren für den Auto-Neubau (Worker + Ritter)
cp "$ROOT/assets/chars/worker.fbx" "$ROOT/assets/chars/character-knight.glb" "$RES/assets/chars/"

echo "== 5/6 Signieren"
codesign --force -s - "$APP"

echo "== 6/6 Prüfen"
leaks="$(otool -L "$RES/llama/bin/llama-server" "$RES/llama/lib"/*.dylib | grep /opt/homebrew || true)"
if [ -n "$leaks" ]; then echo "WARNUNG: Homebrew-Referenzen übrig:"; echo "$leaks"; fi
"$RES/llama/bin/llama-server" --version 2>&1 | head -1 || { echo "llama-server läuft nicht aus dem Bundle"; exit 1; }
du -sh "$APP"

rm -rf "$DIST/$APP_NAME.app"
ditto "$APP" "$DIST/$APP_NAME.app"

if [ "$DO_DMG" = "1" ]; then
  echo "== DMG bauen"
  STAGE="$WORK/dmg_stage"
  rm -rf "$STAGE"
  mkdir -p "$STAGE"
  ditto "$APP" "$STAGE/$APP_NAME.app"
  ln -s /Applications "$STAGE/Applications"
  echo "Beenden der App (CMD+Q oder Fenster schliessen) beendet auch Welt und Modell-Server." > "$STAGE/LIESMICH.txt"
  # Same filesystem for atomic publication. Preserve the old image on failure.
  (
    image_dir="$(mktemp -d "$DIST/.image.XXXXXXXX")"
    trap 'rm -rf -- "$image_dir"' EXIT
    image="$image_dir/$APP_NAME-$MODEL.dmg"
    hdiutil create -volname "$APP_NAME" -srcfolder "$STAGE" -format UDZO "$image" >/dev/null
    hdiutil verify "$image"
    mv -f "$image" "$DIST/$APP_NAME-$MODEL.dmg"
  )
  rm -rf "$STAGE"
  ls -lh "$DIST/$APP_NAME-$MODEL.dmg"
fi

if [ "$DO_INSTALL" = "1" ]; then
  echo "== Nach /Applications installieren"
  rm -rf "/Applications/$APP_NAME.app"
  ditto "$APP" "/Applications/$APP_NAME.app"
  ls -d "/Applications/$APP_NAME.app"
fi
echo "FERTIG"
