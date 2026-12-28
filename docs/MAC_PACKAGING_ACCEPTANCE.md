# Mac-Abnahme: gebündelter llama-server

## Cloud-Vertragstest

Die Prüfung baut und installiert nichts. Ohne Argument prüft sie nur den Quellvertrag;
mit einem expliziten Resources-Pfad zusätzlich Existenz und Ausführbarkeit der Datei.

```sh
python3 -m unittest tests.test_packaging_paths
python3 tools/check_packaging_paths.py
python3 tools/check_packaging_paths.py /path/to/BlenderMind.app/Contents/Resources
```

Ohne den expliziten Entwickler-Override BM_LLAMA_SERVER verwendet die Engine ausschließlich Resources/llama/bin/llama-server. Ein ausführbarer Server braucht weiterhin einen echten Bildtest.

## Sichere Standardabnahme: isolierter CLI-Test

Die CLI-Abnahme in `docs/RESIDENT_AGENCY.md` erzeugt eine synthetische Welt und temporäre Profile.
Nutze sie als Standard mit einem eigens gestarteten lokalen Server aus dem vorhandenen App-Bundle.
Keine Modelle herunterladen oder installieren. Vorab die bestehenden Qwen3.5-4B-GGUF- und
passenden mmproj-Dateien, den Alias, die Server-Build-Version und einen freien Loopback-Port prüfen.
In einem eigenen Terminal nur die bereits verifizierten vorhandenen Pfade übergeben:

```sh
: "${RESOURCES:?existing app Contents/Resources}"
: "${MODEL_PATH:?existing verified Qwen3.5-4B GGUF}"
: "${MMPROJ_PATH:?matching vision projector GGUF}"
: "${MODEL:?verified model alias}"
: "${PORT:?unused loopback port}"
test -x "$RESOURCES/llama/bin/llama-server" && test -r "$MODEL_PATH" && test -r "$MMPROJ_PATH" &&
"$RESOURCES/llama/bin/llama-server" \
  -m "$MODEL_PATH" --alias "$MODEL" --mmproj "$MMPROJ_PATH" \
  --port "$PORT" -ngl 99 -c 8192 --no-warmup --host 127.0.0.1 \
  -np 2 --cache-reuse 256 --reasoning off
```

Den eigens gestarteten Server im Vordergrund lassen, dann in einem zweiten Terminal die
CLI-Schritte in `docs/RESIDENT_AGENCY.md` mit genau diesem Port und Modell-Alias ausführen.
Danach nur den selbst gestarteten Server im selben Terminal beenden. Keine fremden Prozesse beenden.
Diese Abnahme prüft den gebündelten Server mit einem realen Bild-Request über `live.py`,
aber noch nicht die Auswahl des Servers durch Swift. Logs mit privaten Chattexten nicht teilen.

## Optionale GUI-Abnahme

Separater, sauberer Checkout und bereits vorhandene lokale Gewichte. Ohne --install arbeiten.
BM_TEST_PROFILE=1 aktiviert eine eigene Bundle-ID und ein neues privates Verzeichnis pro Start.
BM_TEST_YARD ist ein Kompatibilitätsschalter für diese Isolation. Es wird keine Welt daraus kopiert.

~~~sh
set -eu
work="$(mktemp -d)"
out="$work/output"
BM_DIST_DIR="$out" BM_TEST_PROFILE=1 bash packaging/build_app.sh 35-4b --dmg
hdiutil verify "$out/BlenderMind-35-4b.dmg"
app="$out/BlenderMind.app"
test "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$app/Contents/Info.plist")" = com.mrstrxnge.blendermind.yardtest
bash tools/acceptance_app.sh "$app"
python3 tools/check_packaging_paths.py "$app/Contents/Resources"
"$app/Contents/Resources/Blender.app/Contents/MacOS/Blender" -b --factory-startup -Y --python-exit-code 1 -P "$PWD/tests/native_fixture.py" -- "$work/Test.blend"
open -n "$app"
~~~

Im normalen Startfenster das gebündelte Modell und die neu erstellte Test.blend wählen.
Keine Ressourcen- oder Server-Overrides setzen. [Bedienung und Testmatrix](NATIVE_LIVE.md).
Blender vor dem Launcher schließen. Die Paketprüfung startet und beendet keine App.
Ein bestehender Build oder laufende Prozesse bleiben unangetastet. Für jeden Versuch ein neues Ausgabeziel verwenden.
Der normale Build ohne Testschalter verwendet das native Profil des Kontos. Für die isolierte Abnahme ausschließlich die Test-App verwenden.
Ein erfolgreicher Strukturtest belegt keine stabilen Bildanfragen. Den früheren SIGSEGV mit realen Live-Bildern gesondert prüfen.
