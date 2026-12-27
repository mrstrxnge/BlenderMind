# Mac-Abnahme: gebündelter llama-server

## Cloud-Vertragstest

Die Prüfung baut und installiert nichts. Ohne Argument prüft sie nur den Quellvertrag;
mit einem expliziten Resources-Pfad zusätzlich Existenz und Ausführbarkeit der Datei.

```sh
python3 -m unittest tests.test_packaging_paths
python3 tools/check_packaging_paths.py
python3 tools/check_packaging_paths.py /path/to/BlenderMind.app/Contents/Resources
```

Der aktuelle Quellstand meldet den Pfadunterschied: Builder `llama/bin/llama-server`,
Engine `bin/llama-server`. Die Engine bleibt unverändert beim bisherigen Homebrew-Fallback,
bis der gebündelte Server einen echten Bildtest bestanden hat. Ein passender Pfad und eine
als ausführbar markierte Datei sind noch kein Beleg für einen funktionsfähigen Server.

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

Nur in einem bereits getrennten macOS-Testbenutzer ausführen. Vor Start ausdrücklich prüfen, dass
`~/Library/Application Support/BlenderMind` des Testbenutzers ein eigenes Verzeichnis ist, nicht das
Produktivprofil. `Engine.swift` leitet `supportDir` über `FileManager` und `.userDomainMask` ab;
eine App-Kopie allein isoliert die Profildaten nicht. Keine produktiven Prozesse beenden.
`tools/acceptance_app.sh` ist dafür ungeeignet, weil es vorhandene BlenderMind-/llama-Prozesse
beendet und auf das aktuelle Application-Support-Profil zugreift.

Bei einem Crash des gebündelten Servers abbrechen. Zuerst seine Multimodal-Kompatibilität prüfen;
die Engine erst nach erfolgreichem Bildtest auf `llama/bin/llama-server` umstellen und die Abnahme
wiederholen. In dieser Cloud wurde kein Mac und kein echtes Modell verwendet; der frühere
multimodale Crash bleibt ungeprüft.
