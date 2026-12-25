# BlenderMind Foundation — eigenständiges Grundprogramm

**Ziel:** ein einziges kontrolliertes Wesen. Native macOS-UI, echte Blender-Kamera und lokales multimodales LLM kommunizieren über klar abgegrenzte Schnittstellen. Erst diesen Kern abnehmen, dann A–Z schrittweise anschließen. Kein zweiter KI-Bewohner, keine Träume und keine zweite Physik.

Die bisherige BlenderMind-App und agent/live.py bleiben erhalten. Foundation ist ein separater Entwicklungsmodus, **nicht** der bereits vollständige Lebensmodus. Nicht beide Modi gleichzeitig gegen dieselben Daten starten. Foundation benutzt absichtlich keinen bestehenden Mind-Ordner.

## Bewohner und Oberfläche

Die SwiftPM-App in app/Foundation startet jetzt mit `--resident`. Zum Testen im Repo `bash tools/run_foundation_mac.sh --fixture --mock` ausführen. Für eine eigene .blend einfach `--fixture` weglassen und die Datei ins Fenster ziehen. Für ein reales Modell `--llama` mit den unten aufgeführten Pfaden oder einen vorhandenen lokalen Server verwenden.

- **Welt** zeigt die echte POV-Kamera. Verfolgen, Übersicht und Orbit rendern zusätzliche Beobachterbilder mit einer einfachen Markierung der Figur. Nur das POV geht ans Modell. Navigation zeigt das abstrahierte Kollisionsraster, das Ziel und die Animation der tatsächlich zurückgelegten Wegsegmente. Mit der Maus die SceneKit-Kamera bewegen. Das ist keine vollständige 3D-Kopie der Blender-Szene.
- **Bewohner** zeigt Energie, Neugier, Tatendrang, Kontaktbedarf, Freude, Belastung und weitere Werte. Hoher Hunger oder Durst bedeutet hohen Bedarf. Diese beiden Werte erscheinen nur in Szenen mit entsprechend markierten Ressourcen. Die Zahlen sind Simulationsparameter. Beharrlichkeit und Offenheit ändern sich langsam aufgrund von Erfahrungen. Die übrigen Persönlichkeitswerte bilden das Ausgangsprofil.
- **Erinnerungen** zeigt die 30 jüngsten von bis zu 100 gespeicherten Beobachtungen und Ergebnissen. **Entwicklung** zeigt bis zu 60 Messpunkte und 64 Objektpräferenzen. Ein Name bezeichnet ein Objekt, Umbenennen kann ein neues Interesse erzeugen.
- **System** zeigt Controller-Ergebnis, Fehler, Renderzeit, Anfragen, vom Server gemeldete Tokens und Kollisionen. GPU- und RAM-Messungen fehlen.
- Der Chat sendet eine POV-Aufnahme mit kurzem Kontext an den lokalen Server. Die Antwort ist reiner Text. Bei laufender Automatik bewegt sich der Bewohner währenddessen unabhängig weiter. Im pausierten Zustand verändert eine Antwort weder Pose noch Tick. Eine seltene eigenständige Meldung ist nach einer bestätigten Ressourceninteraktion möglich.
- Einzelschritt und Automatik laufen mit lokalen Regeln, Sichtstrahlen und dem bestehenden A*-Controller. Auch ohne erreichbaren Modellserver ist die lokale Automatik nutzbar. Es gibt keine Modellanfrage pro Bewegung. Simulationszeit entspricht der Aktionsdauer, die Blender-Renderzeit wird nicht berechnet. Pausieren und Chat treiben die Simulationszeit nicht voran.
- Profile liegen getrennt nach absolutem Kartenpfad unter `~/Library/Application Support/BlenderMind/Foundation/profiles`. Gespeichert werden Werte, Interessen, Erlebnisse, Zeit und bekannte Orte. Pose, mitgetragene Objekte und Chat werden nicht als Profil fortgesetzt. Chats können in Sitzungsprotokollen stehen. Die bisherige SQLite-Historie bleibt separat. Ein zweiter Schreiber desselben Profils wird abgewiesen.

### Blender-Objekte einrichten

Am Mesh unter Benutzerdefinierte Eigenschaften die gewünschten booleschen Werte aktivieren. Dann die Datei speichern. Die Reichweite für Kontakt beträgt 1,65 m vom Kamerastandpunkt zum sichtbaren Treffer. Für den ersten Versuch ein kleines Objekt auf Augenhöhe etwa einen Meter vor der Figur aufstellen.

| Eigenschaft | Verhalten |
|---|---|
| bm_drinkable | Trinken bei Bedarf, bm_hydration 0–1, Standard 0,35 |
| bm_edible | Essen bei Bedarf, bm_nutrition 0–1, Standard 0,35. Objekt wird in dieser Laufzeit ausgeblendet |
| bm_pickable | Im pausierten Zustand aufnehmen und ablegen. Freies lokales Mesh ohne Eltern oder Kinder, höchstens 0,6 m je Achse |
| bm_touchable | Kontakt erhöht die Eigenschaft bm_touches |
| bm_usable | Kontakt schaltet die Eigenschaft bm_active um |

Interaktionen betreffen ausschließlich die laufende Blender-Kopie. Ein Kartenwechsel oder Neuladen setzt Objektänderungen zurück. Tragen wird durch Ausblenden und einen Inventarplatz dargestellt. Das statische Kollisionsraster bleibt nach Essen und Tragen unverändert. Keine Greifanimation oder allgemeine Objektphysik. Bei mehreren Eigenschaften haben Trinken und Essen bei Bedarf Vorrang.

### Abnahme

```bash
python3 -m unittest tests.test_resident tests.test_foundation tests.test_foundation_blender
blender -b --factory-startup --python-exit-code 1 -P tests/resident_objects_blender.py
```

Der folgende frühere Vertrag für Modellaktionen, die alte Klickfolge und die Mac-Abnahme beschreiben den Kompatibilitätsmodus ohne `--resident` oder frühere Versionen. Die Modell- und Kartenpfade bleiben gültig. Für den neuen Modus die Anweisungen oben verwenden.

## Eigene .blend direkt öffnen und bearbeiten

1. Im Repository `bash tools/run_foundation_mac.sh --mock` starten. Für das echte Modell wie unten beschrieben `--llama` verwenden oder den vorhandenen lokalen Server benutzen.
2. Vor dem Start die .blend ins Fenster ziehen oder „.blend wählen“. Optional Start X,Y in Metern mit Dezimalpunkt angeben, etwa `2.5,4`. Der Export wählt einen nahen begehbaren Rasterpunkt. Alternativ BM_FOUNDATION_WORLD auf die Datei setzen.
3. „Starten“ drücken. „In Blender bearbeiten“ öffnet die Quelle über macOS. Nach dem Bearbeiten in Blender mit Cmd+S speichern.
4. Nach ca. 0,8 s ohne weitere Dateiänderung berechnet ein zweiter Blender-Prozess die Karte. Export und Render brauchen zusätzliche Zeit. Die laufende Simulation nutzt bis zum Wechsel die bisherige Karte. Beim Wechsel verfallen ausstehende Aktionen und Chat-Anfragen. Bei Bedarf die Nachricht erneut senden.
5. Die Position und Blickrichtung bleiben erhalten, wenn möglich. Bei einer Blockade sucht der Controller einen freien Punkt in der Nähe, sonst nutzt er den neuen Spawn. Der Tick bleibt beim Wechsel gleich. Neue POV-Dateien erhalten eine Revisionsnummer.

Der direkte Modus erzeugt pro Export eine eigene Kopie unter imports im Sitzungsordner. Die Originaldatei wird durch BlenderMind nicht gespeichert. Fehlerhafte Exporte lassen die bisherige Karte aktiv. Nach Korrektur erneut speichern. Sitzungsordner inklusive Kopien bei Bedarf nach dem Beenden manuell aufräumen. Nur Änderungen an der gespeicherten Hauptdatei lösen einen Import aus. Ungespeicherte Änderungen oder allein geänderte externe Texturen lösen keinen Import aus.

Geeignet für statische Szenen mit einem zusammenhängenden Bodenmesh, vorzugsweise Ground, Terrain, Map oder Floor. Der v6.17-Exporter projiziert Hindernisse ins Bodenraster und wählt die größte begehbare Fläche. Stockwerke und Überhänge können dadurch falsch blockieren. Für die direkte Sicht erzeugt Foundation eine Kamera, kein sichtbares Figuren-Rig. Vorbereitete Kartenordner funktionieren weiterhin wie bisher.

## 1. Start auf dem Mac

Voraussetzungen: macOS 14+, Swift/Xcode-Command-Line-Tools, Blender, Python 3 (für Testserver und Launcher). Im Repository-Stamm:

```bash
bash tools/run_foundation_mac.sh --fixture --mock
```

Dieser Befehl erzeugt eine **neue kleine Original-Testwelt** im temporären Ordner, startet einen ausdrücklich geskripteten HTTP-Testserver ohne LLM-Gewichte und öffnet die native SwiftUI-App. Er überschreibt keine Karte. Die App startet Blender erst über **Starten**. Dann:

1. Status Blender: paused; LLM: ready; ein POV-Bild wird angezeigt.
2. **Einzelschritt:** Das Wesen läuft im Testmodus 0,30 m nach vorne, sofern der Weg frei ist. Tick und POV wechseln.
3. **Senden:** Eine Nachricht erhält die eindeutige Testantwort. Der Testserver erzeugt dabei keine echte KI-Antwort.
4. **Automatik**, anschließend **Pause:** Nach bestätigter Pause wird keine ausstehende Modellantwort mehr ausgeführt.
5. **Stop:** Der Blender-Prozess endet. Logs bleiben im Sitzungsordner. Beim Beenden des Launchers endet ausschließlich der von ihm gestartete Testserver.

Mit bereits laufendem lokalem, multimodalem llama-server:

```bash
BM_FOUNDATION_SERVER=http://127.0.0.1:8080 \
BM_FOUNDATION_WORLD="/Pfad/zum/Kartenpaket" \
bash tools/run_foundation_mac.sh
```

Oder den passenden lokalen llama-server vom Launcher starten lassen:

```bash
BM_FOUNDATION_MODEL="/Pfad/modell.gguf" \
BM_FOUNDATION_MMPROJ="/Pfad/mmproj.gguf" \
BM_FOUNDATION_WORLD="/Pfad/zum/Kartenpaket" \
bash tools/run_foundation_mac.sh --llama
```

Optional BM_FOUNDATION_LLAMA und BM_FOUNDATION_BLENDER auf die jeweiligen ausführbaren Dateien setzen. Standard: /opt/homebrew/bin/llama-server und /Applications/Blender.app/Contents/MacOS/Blender. Beide Dateien des gewählten Modells müssen vorhanden und zusammen kompatibel sein. Der Launcher lädt keine Modelle herunter. Der eigene Server wird nur bei --mock oder --llama gestartet; ein externer Server wird niemals beendet.

Für eine isolierte echte Modellprobe --fixture ergänzen. Das Kartenpaket muss world.blend, city.json und eine gültige Spawn-Pose besitzen. char_camera muss ein Kameraobjekt unter char_root sein. Die native UI rendert nur das POV; die ältere SceneKit-First-Person-Ansicht wird noch nicht eingebunden. Die Foundation-App ist ein SwiftPM-Entwicklungsprogramm, noch kein signiertes App-Bundle oder DMG.

## 2. Wer darf was?

```text
SwiftUI Host (App/Foundation)
   | commands/<seq>.json + host.json
   v
Controller (agent/foundation.py, ein Thread, ein Besitzer)
   |                   |
   |                   +-- lokaler HTTP-Adapter (ein Worker)
   |                         POV + letztes Ergebnis + Chat ->
   |                         <- validierter Aktionsvorschlag
   |
   +-- BlenderScene: bestehende Kamera + act/worlddata-Kollision
   |
   +-- state.json, frames/*.png, acks/*.json, events.jsonl
   v
SwiftUI zeigt Ist-Zustand, POV und letzte Antwort
```

BlenderScene führt die bestehenden Aktionsfunktionen aus; nur der Controller ruft diese Schnittstelle auf. Das Modell hat keinen Zugriff auf bpy, Weltdateien oder UI-Steuerung. Der Host hat keinen direkten Schreibzugriff auf Pose/Welt. Nur der Controller verändert Pose und Tick. Der Modell-Worker ist asynchron; Blender-API wird ausschließlich im Blender-Hauptthread benutzt.

## 3. Protokoll v1 (Dateien, keine zusätzlichen Abhängigkeiten)

Ein **neuer UUID-Sitzungsordner** für jeden Start. runtime.lock ist absichtlich dauerhaft: niemals denselben Ordner erneut mit einem lebenden Controller benutzen. Die Host-UI schreibt atomar, der Controller schreibt atomare Snapshots. Die Originalszene wird nicht gespeichert oder verändert.

| Datei | Writer | Inhalt |
|---|---|---|
| host.json | Host | version=1, session, heartbeat (Unix-Sekunden). Alle ca. 2 s erneuern. |
| commands/000000000001.json | Host | version=1, session, sequence=1, kind, text. Fortlaufende Nummern, keine Lücken. |
| acks/000000000001.json | Controller | version, session, sequence, accepted, reason. Bestätigt **Annahme**, nicht Ausführung. |
| state.json | Controller | version, session, revision, last_sequence, phase, auto, tick, world, pose, frame, frame_tick, model, last_result, last_reply, error, active_request, heartbeat. |
| frames/frame_000000.png | Blender-Hauptthread | Fertiges Kamerabild zum Tick im Namen; erst nach Renderende im Snapshot referenziert. |
| events.jsonl | Controller | Unveränderliche, fortlaufend nummerierte Ereignisse. Aktionsergebnis enthält request_id, sequence, input_frame, before, after, proposal, result. |

pose=[x,y,yaw] in Metern und Grad (0 = +Y). Tick zählt **ausgeführte** physische Aktionen, nicht Renderbilder oder Modellaufrufe. Der Snapshot ist eine Ansicht, keine zusätzliche Wahrheit. frame_tick kann vorübergehend kleiner als tick sein: nie das alte Bild mit der aktuellen Pose verwechseln.

Befehle: run (Automatik an), pause (Automatik aus, ausstehende Vorschläge ungültig), step (ein Vorschlag im pausierten Zustand), chat (Menschentext, ersetzt alte Vorschläge), stop (höchste Priorität, beendet Sitzung). Maximal 500 Zeichen Chat. UI bestätigt Annahme separat von Ausführung. Keine Aktionsdateien aus dem LLM direkt ausführen.

Modell: /health und /v1/chat/completions am ausgewählten lokalen HTTP-Endpunkt. Bild als PNG-Data-URL; kein Proxy und keine Redirects. Keine Cloud-Verbindung. JSON-Schema:

```json
{"action":"walk","direction_deg":0,"duration_s":0.5,"reply":""}
```

action = walk/turn/wait; direction_deg [-180,180]; duration_s [0.25,3]; reply ist Text. Chat verlangt eine nichtleere Antwort. Keine Koordinaten, kein Code, kein Plan. Ungültige Antwort oder Timeout: **keine Aktion**, Automatik aus, Fehler sichtbar; nächster Einzelschritt kann erneut versuchen. Nach Pause/Chat/Stop wird eine alte Antwort per Generation verworfen. Ein HTTP-Aufruf kann noch auslaufen; kein zweiter läuft gleichzeitig.

## 4. Grenzen und Fehlerverhalten

- Der Controller startet pausiert. In Automatik ist die Bewegung eine atomare Simulationsaktion; noch kein interpoliertes Playback. Die Aktionsdauer wird als Mindestabstand für automatische Modellentscheidungen genutzt, nicht als vollständiger Echtzeitvertrag. Erst in dieser Basis nutzt die Automatik einen Modellaufruf pro Aktion. Der spätere deterministische Autopilot muss diese Auswahl ersetzen, damit normale Wegpunkte keine LLM-Aufrufe erfordern.
- Blender rendert synchron im Hauptthread. Befehle während eines Renders werden danach, vor einer weiteren Modellentscheidung, verarbeitet. Native UI fordert Stop an und terminiert Blender nach 10 s ohne Exit, danach SIGKILL ab 13 s. Laufende HTTP-Anfragen halten den Stop nicht auf; Blend-Dateien werden nicht gespeichert.
- Native Host-Lease: mehr als 20 s ohne gültigen Herzschlag → Controller stoppt an der nächsten sicheren Grenze. Nach einem langen Mac-Ruhezustand kann der Controller bewusst stoppen. Ein blockierter Blender-Render kann nicht in Python unterbrochen werden.
- Es gibt keine automatische Wiederaufnahme aus einer alten Sitzung. Vorhandene Pose/Events sind diagnostische Daten. Persistente Identität und Replay-Wiederanlauf kommen erst nach der Basisabnahme.
- Die alte App, das SQLite-Mind, A–Z-Module und Kartenexporter bleiben unberührt. Keine Gegenstelle außer dem menschlichen Chat.

## 5. Abnahme und nächster Schritt

```bash
python3 -m unittest tests.test_foundation -v
python3 -m unittest tests.test_foundation_blender -v
```

Erster Test: Protokoll, Sitzungstrennung, Modell-HTTP, falsche Antworten, Pause/Chat/Stop, Lease. Zweiter Test: eigene Blender-Testkarte wirklich erzeugen, echte PNGs rendern, diese per HTTP an den Testserver schicken, physische Aktion prüfen, Chat, sauberes Ende. Testserver ist **kein echtes LLM**. Stand dieser Implementierung: 144 reine Python-Regressionstests bestanden (davon 8 Foundation-Tests), zusätzlicher echter Blender-4.3.2-Test bestanden, inklusive Stop während eines dritten verzögerten HTTP-Aufrufs ohne weitere Aktion (46,987 s Gesamtlaufzeit). Shell-Syntax geprüft. Für den Mac fehlt hier ein Swift-Toolchain-/AppKit-Build; die erste echte Abnahme muss dort erfolgen. Reales Modell, aktuelle Originalkarte, Original-Rig und DMG sind noch nicht abgenommen.

**Nächste KI:**
1. Auf dem Mac --fixture --mock starten. Swift-Buildfehler zuerst lösen; UI- und Stop-Abnahme protokollieren.
2. --fixture --llama mit den vorhandenen multimodalen GGUF-Dateien. Prüfen, ob das Modell das Bild wirklich interpretiert und Chat antwortet. Keine Behauptung ohne Beleg.
3. Originalkarte separat öffnen und testen; kein automatisches Umstellen des bestehenden Lebensmodus.
4. Erst danach agent/journal.py über einen Adapter anschließen: jedes bestätigte action_result wird genau einmal als Erlebnis gespeichert. One writer; kein paralleles legacy live.py.
5. Perception, Needs, Motivation, episodic, Autopilot und Playback aus der bestehenden Vision einzeln hinter Ports anschließen. Jede Erweiterung mit Regressionstest. UI bleibt Beobachter. Y bleibt ausgeschlossen.

### Konkrete Anschlussregeln (nicht implementiert)

- Journal-Adapter erhält nur action_result mit zugehöriger request_id und input_frame, die gültige Vorher-/Nachher-Pose und bestätigtes result. idempotenter Schlüssel: (session, event_id). Vorher die Zeiteinheiten und Welt-ID festlegen. Ein Modellvorschlag, discarded oder eine Vorschau ist kein Erlebnis.
- Controller liest später bedarfsweise ein persistentes, versioniertes Resident-Snapshot. Bestehende Nutzerdaten niemals still migrieren; erst separate Kopie/Tests.
- Perception läuft nach bestätigter Aktion am tatsächlichen Ort. Subjektives Wissen darf nicht aus der kompletten Karte kommen.
- Motivation liefert mögliche Ziele. Der bestehende Pfadcontroller prüft sie. Kein LLM-Wegpunktloop. Chat und Stop bleiben über der freien Autonomie.
- Playback bekommt nur bereits geprüfte Wege und zeigt diese an. Soll physische Unterbrechung möglich sein, muss der Controller vom atomaren Aktionsmodell auf bestätigte Teilschritte umgestellt werden. Nicht den bereits veröffentlichten Endpunkt rückwirkend umdeuten.
- SceneKit und Blender-Live-Ansicht konsumieren später die gleiche getypte Pose; kein zweites Simulationsmodell in Swift.

## 6. Mac-Abnahme (25.12.2026, dieser Rechner)

- SwiftPM-Build mit vollem Xcode (`DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer swift build --package-path app/Foundation`) grün.
- `tools/run_foundation_mac.sh --fixture --mock` mit Blender 5.3.1 und Mock-Server: UI gestartet, **Starten** (paused/ready, POV-Bild), **Einzelschritt** (Tick 1, Pose 0.00, 0.30 · 0°, neues Bild), **Senden** („Testantwort: …“), **Automatik** (Tick 22, Pose 0.00, 2.03, Kollision stoppt), **Pause** (paused, Tick 27), **Stop** („Sauber beendet. Sitzung gespeichert.“) — alles bestätigt.
- Echtes 4B-Modell (qwen35-4b Q4 + mmproj, llama-server, Fixture-Welt, Controller per CLI): **zwei Befunde, in `foundation_model.py` behoben** —
  1. ohne `chat_template_kwargs: {"enable_thinking": false}` schrieb Qwen3.5 erst `reasoning_content`; bei `max_tokens 220` war das JSON abgeschnitten (JSONDecodeError) → Flag gesetzt;
  2. das Modell lieferte `duration_s: 0` (bei `wait`), was die strenge Validierung (min 0.25) ablehnte → Zahlenwerte werden jetzt in den erlaubten Bereich gezogen, Validierung bleibt sonst streng.
- Danach: Start paused/ready/Frame, Einzelschritt → `wait` → `{"moved_m": 0.0, "message": "gewartet."}`, Chat → Antwort in 2,2 s („Ich sehe nur graue Flächen und einen kleinen dunklen Eckstein. Nichts Besonderes.“), Stop sauber.
- Offen: Abnahme auf der Originalkarte (Creek/Katze) über die Foundation-App, UI-Feinheiten, Anschluss von Journal/Perception/Motivation.
