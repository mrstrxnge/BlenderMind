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

## Build erkennen und normal installieren

Der Paketbau liest den Commit vor XcodeGen und schreibt ihn vor der Signatur als
`BMGitRevision` in die Info.plist. Der Launcher zeigt Version und Build aus derselben
Plist, zwölf Git-Stellen und das aus der Bundle-ID bestimmte Profil. Dieselbe Zeile
steht auch ohne F3 im Spiel und im Kopf der 3D-Ansicht beim Bauen. In der Test-App
muss an allen drei Stellen TEST stehen. B wechselt außerhalb des Chats zum Bauen.
Eine alte App ohne Anzeige ist kein Nachweis für diesen Stand.

`-dirty` bezeichnet lokale Änderungen einschließlich Index und nicht ignorierter
neuer Dateien vor dem Build. Bei einem Quellarchiv ohne Git steht dort „Git unbekannt“.
Direktes Xcode-Bauen ohne Paketierung liefert ebenfalls keine Revision. „Override“
kennzeichnet externe Ressourcen oder Server per Umgebung. Der Stempel identifiziert
den Quellstand, keine lokalen Modellgewichte oder externen Bibliotheken.
Die Versionsnummern werden in `app/BlenderMind/project.yml` gepflegt.

Für die normale App im frischen, auf den vereinbarten SHA geprüften Checkout mit
vorhandenen Gewichten in `models/` ausführen. Das Zielverzeichnis muss neu sein.

~~~sh
set -eu
unset BM_TEST_YARD BM_RESOURCES BM_LLAMA_SERVER
test -z "$(git status --porcelain --untracked-files=normal)"
sha="$(git rev-parse HEAD)"
out="$(mktemp -d)/output"
BM_DIST_DIR="$out" BM_TEST_PROFILE=0 bash packaging/build_app.sh 35-4b --dmg
app="$out/BlenderMind.app"
plist="$app/Contents/Info.plist"
test "$(/usr/libexec/PlistBuddy -c 'Print :CFBundleIdentifier' "$plist")" = com.mrstrxnge.blendermind
test "$(/usr/libexec/PlistBuddy -c 'Print :BMGitRevision' "$plist")" = "$sha"
codesign --verify --strict "$app"
hdiutil verify "$out/BlenderMind-35-4b.dmg"
bash tools/acceptance_app.sh "$app"
python3 tools/check_packaging_paths.py "$app/Contents/Resources"
echo "$app"
~~~

Kein `--install` verwenden, es entfernt das alte Bundle ohne Sicherung. Testpakete
mit Kennung `.yardtest` nie als normale App installieren. Vor dem Austausch alle
betroffenen Instanzen nach Sichern der Arbeit schließen. Bestehendes Bundle mit
`ditto` in einen neuen dauerhaften Backup-Ordner kopieren und mit `diff -qr`
vergleichen. Die neue App separat bereitstellen und Signatur sowie Kennung erneut
prüfen. Erst dann am Ziel tauschen. Bei Fehler das gesicherte Bundle wiederherstellen.
Keine Profile verschieben oder löschen. Die normale App explizit über
`open /Applications/BlenderMind.app` starten und auf PRODUKTION und den erwarteten
Kurzcommit prüfen. Ein Start an einem anderen Pfad ersetzt die installierte App nicht.

## Signatur nach Blender-Diagnosen

Auch ein reiner Import kann im signierten Bundle `agent/__pycache__` anlegen.
Der native Einstieg unterbindet Bytecode vor dem ersten Agent-Import, der separate
Worker startet mit `-I -B`. Eigene Blender-Skripte, die den Einstieg umgehen,
müssen **vor** dem ersten Import von `agent` selbst `sys.dont_write_bytecode = True`
setzen oder die folgende Option vor `-P` bzw. vor dem Diagnoseausdruck verwenden.
Das gilt auch für `agent.native_map`. Die Umgebungsvariable allein ist für
eingebettetes Python unzuverlässig. Für separates Python `python3 -B` verwenden.

~~~sh
set -eu
: "${app:?Pfad zum frisch signierten Testpaket}"
res="$app/Contents/Resources"
codesign --verify --strict "$app"
"$res/Blender.app/Contents/MacOS/Blender" -b --factory-startup -Y --python-exit-code 1 \
  --python-expr 'import sys; sys.dont_write_bytecode=True' \
  --python-expr 'import sys; sys.path.insert(0,sys.argv[-1]); from agent import native_map; print(native_map.__file__)' -- "$res"
codesign --verify --strict "$app"
~~~

Nach dem echten Start und Schließen erneut prüfen. Bei beschädigter Signatur eine
frisch geprüfte Kopie aus dem unveränderten Image oder einen neuen Build verwenden.
Keine Caches im signierten Paket nachträglich bearbeiten.
