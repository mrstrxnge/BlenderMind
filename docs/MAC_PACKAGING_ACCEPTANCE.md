# Mac-Abnahme: gebündelter llama-server

## Cloud-Vertragstest

Die Prüfung baut und installiert nichts. Ohne Argument prüft sie nur den Quellvertrag;
mit einem expliziten Resources-Pfad zusätzlich Existenz und Ausführbarkeit der Datei.

```sh
python3 -m unittest tests.test_packaging_paths
python3 tools/check_packaging_paths.py
python3 tools/check_packaging_paths.py /path/to/BlenderMind.app/Contents/Resources
```

Die Engine prüft nach BM_LLAMA_SERVER zuerst llama/bin/llama-server, dann bin/llama-server
und zuletzt Homebrew. Ein ausführbarer Server braucht weiterhin einen echten Bildtest.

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

Für eine isolierte Test-DMG nur den frisch erzeugten synthetischen Yard aus RESIDENT_AGENCY.md verwenden.
Pro Build einen separaten, sauberen Checkout auf dem geprüften Commit und einen frischen,
absoluten Arbeitsordner verwenden. Im Checkout ausführen:

```sh
: "${work:?frischer absoluter Arbeitsordner mit synthetischem yard}"
BM_DIST_DIR="$work/output" BM_TEST_YARD="$work/yard" bash packaging/build_app.sh 35-4b --dmg
hdiutil verify "$work/output/BlenderMind-35-4b.dmg"
```

Das Ziel darf vorher nicht existieren. Auch nach einem Fehler ein neues Ziel wählen.
Ohne BM_DIST_DIR ersetzt ein späterer Build wie bisher die gleichnamigen Ausgaben in dist.
Die Sperre .bm-build.lock schützt auch xcodegen. Bei verwaister Sperre nach Absturz
einen neuen Checkout verwenden. Kein --install.
Vor Start die Bundle-ID com.mrstrxnge.blendermind.yardtest und Foundation Test Yard in
Resources/world/city.json prüfen. Diese ID aktiviert pro Start ein neues privates
/private/tmp/bm-yard-<UUID> ohne Übernahme alter Prozess-IDs. Keine BM_RESOURCES-,
BM_LLAMA_SERVER-, BM_RELOAD_LOG-, BM_FPS_FILE- oder BM_SNAPSHOT-Overrides setzen.
Das Fixture enthält keine USDZ-Grafik. Die reguläre App benötigt weiterhin einen separaten
macOS-Testbenutzer. tools/acceptance_app.sh verweigert den Test bei erkannten laufenden App-,
Blender- oder Serverprozessen. Es prüft die installierte App unter /Applications und
fordert sie per Namen zum Beenden auf. Für diesen Test deshalb nicht verwenden.
