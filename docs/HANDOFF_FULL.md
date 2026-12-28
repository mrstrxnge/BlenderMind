# BlenderMind — Vollständiges Handoff für einen neuen Chat (Stand 26.12.2026, 17:20)

> Historischer Stand. Für die aktuelle App gelten [Native Live](NATIVE_LIVE.md) und die [Mac-Abnahme](MAC_PACKAGING_ACCEPTANCE.md). Alte Kartenpakete nicht neu bauen oder migrieren.

Dieses Dokument beschreibt das gesamte Projekt, den aktuellen Stand, die Arbeitsweise mit Lukas und die
wichtigsten Fallen. Es ergänzt `docs/HANDOFF.md` (historische Etappen) und ersetzt es als Startpunkt.

## 1. Worum es geht

BlenderMind ist Lukas' eigenes Projekt (Vorbild: **Pino**, pinos.world — autonomer KI-Kiwi im 3D-Städtchen).
Ein kleines lokales LLM (Qwen über `llama-server`/llama.cpp, multimodal, per App umschaltbar) lebt als
Figur **Lila** in einer Low-Poly-3D-Welt, sieht über eine eigene POV-Kamera, entscheidet selbst Züge,
hat Bedürfnisse (Pino-Prinzip: Müdigkeit/Neugier/Gesellschaft/Ruhe werden von der Software gerechnet),
Langzeitgedächtnis/Selbstbild, Chat mit dem Beobachter. Es gibt eine fertige macOS-App + DMG.

**Leitphilosophie (wichtig für jede Änderung):**
- Nichts hartcodieren (keine vorgegebenen Aufgaben, Bälle, Ziele, Skripte). Das LLM soll Dinge selbst „sehen".
- So wenig Vorschriften wie möglich: Software gibt Fähigkeiten, Wahrnehmung, Gedächtnis — nicht Denken, Fühlen,
  Antwortlänge oder Absichten. Keine neuen Regeln, wenn es auch ohne geht.
- So simpel wie möglich; nicht alles muss das LLM machen.
- Lilas Daten nicht ohne Freigabe löschen/überschreiben (Profil `mind/` enthält ihre Entwicklung).
- Lukas' Karten 1:1 übernehmen und seine `.blend`-Dateien nicht zerstören; seine Ergänzungen behalten.

**Lukas' Arbeitsweise/Präferenzen:**
- Deutsch antworten; sehr knapp, keine Floskeln, keine langen Zusammenfassungen; Payload wörtlich (caveman-Stil).
- Hintergrundjobs still (kein notify); App-Tests nie in den Vordergrund (`open -g`, `BM_NO_FOREGROUND=1`).
- Nach fertigen Features automatisch Commit + Push (GitHub `mrstrxnge/BlenderMind`, privat, `main`; gh-CLI nicht
  eingeloggt, Push über Keychain-Creds; vorher ggf. `git pull --rebase` weil von außen (andere KI) gepusht wird).
- Bei wiederholten Fehlern/Loop-Gefahr: abbrechen, knapp zusammenfassen, an Lukas übergeben (Token sparen).
- Niemals etwas kaufen; keine Außenkontakte mit Klarnamen/E-Mail.
- Keine Simulator-Sichtprüfungen als Pflicht; Build+Tests grün = fertig (Screenshots nur auf Wunsch).

## 2. Repo, Pfade, Daten

- Repo: `~/Desktop/BlenderMind` (Branch `main`; remote `origin` https://github.com/mrstrxnge/BlenderMind).
  Achtung: liegt auf dem iCloud-synchronisierten Desktop → siehe Abschnitt 8 (dataless-Falle).
- App/DMG: `bash packaging/build_app.sh 35-4b --dmg --install` (baut in `$TMPDIR/blendermind_build`, nicht auf
  Desktop; DMG `dist/BlenderMind-35-4b.dmg`; installiert nach `/Applications/BlenderMind.app`).
  Gebündelt: Qwen3.5 4B (`models/qwen35-4b-q4.gguf` + `-mmproj.gguf`), Blender, llama-server, Agent-Python, Welt.
- Laufzeitdaten: `~/Library/Application Support/BlenderMind/`
  - `mind/` aktuelles Lila-Profil (`memory.jsonl`, `chat.jsonl`, `self.json`, `handoff.json`, `world.json`,
    `memory_mentions.jsonl`, `memory_archiv.jsonl`, `chat_gate_history.jsonl`, `chat_in.jsonl`)
  - Altprofile: `mind_alt_20261225-140849`, `mind_alt_20261225-203047`, `mind_vor_solid_1259`, …
  - `runs/<ts>-leben/` Läufe (`log.jsonl`, `live_log.jsonl`, `server.log`, `blender.log`, `chat_gate.jsonl`,
    `context_audit.jsonl`, `memory_policy.jsonl`, `policy_snapshot.json`, `run_summary.json`, `frames/`)
  - `maps/Map_200x200/` (Pack: `source.blend`, `world.blend`, `live.blend`, `city.usdz`, `city.json`,
    `objekte.json`, `char_robot.usdz`), `maps/Creek_Fixed`, `maps/Katze`
  - `active_map.txt` = `Map_200x200`; `active_model.txt` = `35-4b`
  - `models` → Symlink `~/Desktop/BlenderMind/models` → `~/Library/Application Support/BlenderMind/models_store`
    (Modelle aus iCloud heraus verlagert, 29 Dateien, ~57 GB; 12 nutzbare q4+mmproj-Paare).
- Externe Modelle (Dropdown): Qwen3.5 0.8B/2B/4B, Qwen3-VL 4B/8B, Gemma 4 E2B/E4B, LFM3-VL 2B,
  MiniCPM-V 4.6, Gemma 3 12B, Pixtral 12B, InternVL3 14B. **Qwen3.5 9B** q4 liegt da, mmproj wurde (nach
  Abbruch eines zu langsamen Downloads) gelöscht; Qwen3-VL 2B mmproj ebenfalls → beide aktuell ohne Paar.
- Quell-Assets: `assets/chars/` (worker.fbx, character-knight.glb, `lila.blend/.glb` geparkt + Previews,
  `concepts/` uncommittete Konzeptbilder Lumi/Rollo/Mochi inkl. Derpy-Variante), `models/` (s. o.), `world/`.
- Scratch (Skripte/Logs): `~/.hermes/cache/scratch/`.

## 3. Architektur (Live-Modus, Hauptstrang)

`agent/live.py` läuft in Blender headless: Blender rendert POV-Bild, `agent/observe.py` baut Zustandstext,
`agent/brain.py` ruft llama-server (JSON-Schema-Aktionen), `agent/livecore.py` enthält Playback/Tick/ChatGate,
`agent/act.py`/`geometry.py`/`navgrid.py`/`worlddata.py` Bewegung/A*, `agent/mind.py` Profil/Gedächtnis/Selbst,
`agent/contextmem.py` Kontext/Reflexion/Handoff/Konsolidierung, `agent/pino.py` Bedürfnisse/Fähigkeiten/
Autopilot/Rut-Score, `agent/policy.py` Presets, `agent/provenance.py` Herkunft, `agent/similarity.py`,
`agent/loopmonitor.py`, `agent/contextaudit.py`, `agent/memorypolicy.py` (Write-Time-Dedupe), `agent/runsummary.py`,
`agent/cognitionreport.py`; `agent/foundation*.py` = neuer Foundation-Strang (s. §6).

Modellaktionen im Live-Modus: `gehen`, `drehen`, `warten`; Felder denken/sagen/aktion/
richtung_grad/dauer_s/motiv/plan/notiz/merk. Chat: `mind/chat_in.jsonl` → ChatGate → Zustand → `sagen` →
`mind/chat.jsonl` (rohes Gespräch nur dort, keine `gespraech`-Memories seit Phase 2D).

**App (SwiftUI, `app/BlenderMind/Sources/`):** `Engine.swift` (Startet llama-server + Blender/live.py,
Modell-Dropdown aus bundled manifest + `Application Support/BlenderMind/models`, Welt-Bibliothek/Map-Start,
Playback/Anzeige, Beobachter-Charakter in Blender), `ContentView.swift` (Welt-Bibliothek, Navigationsleiste,
Inspector), `GameScene.swift`. `app/Foundation/` = separate SwiftUI/SwiftPM-App für den Foundation-Strang.

**Map-Pipeline:** bearbeitbare `.blend` liegt im Karten-Pack als `source.blend`;
`bash tools/rebuild_map.sh "$HOME/Library/Application Support/BlenderMind/maps/Map_200x200"` → baut
`world.blend`/`live.blend`/`city.json`/`city.usdz`/`char_robot.usdz`/`objekte.json` (Logzeilen `CVF …`).
Hinweis: `world/build_flatmap.py` muss lesbar sein (iCloud!); Blender-Aufruf direkt mit
`BM_PACK_DIR=<pack> Blender -b <source.blend> --python-exit-code 1 -P world/build_flatmap.py`.
Karten-Quelle von Lukas: `~/Desktop/Map_200x200.blend` (nicht verändern; Kopie ins Pack).

**Foundation-Strang (`agent/foundation.py`, `foundation_protocol.py`, `foundation_model.py`, `app/Foundation/`):**
eigener Controller mit versioniertem Protokoll, Modell-Worker, direkter `.blend`-Import + Hot-Reload, eigene App.
Von außen kamen am 26.12. viele Commits (PR #1 Place-Revisits, PR #2 Decision-Audit gemergt; Objekt-IDs über
Umbenennungen, Episoden/Erwartungen, Bedürfnis-Befreiung, passive Selbstmodell-/Entscheidungs-Audits,
Performance-Optimierungen, Tools `bench_memory.py`, `decision_report.py`, `self_report.py`, `prepare_object_ids.py`,
guides). `docs/TODO.md` listet offene Punkte (Mac-Abnahme Foundation-UI mit echtem Modell, 10k-Endurance,
800-Tick-Memory-Vergleich, stabile Objekt-IDs prüfen, Qwen3.5 9B vs 4B).

## 4. Was am 25./26.12. passiert ist (letzte Sessions)

1. **Cognitive Homeostasis Phase 1 + 2 komplett** (Commits `4b16c18`, `4acee65`, `a3ca789`, `bdeade1`, `7a323b6`,
   `685e1d5`, `bbb6b13`): Herkunft/Belege, Loop-Monitor + Kalibrierung (`theme_focus`, Entitäten-Hauptbezug,
   `intensity_or_change`-Guard), Write-Time-Dedupe (`memorypolicy.py`, Default aus, `--preset dedupe`),
   Zähler statt `n`, verlustfreie Konsolidierung (`superseded_by`/`"stale"`, Crash-Repair, Zyklen),
   Archiv/Mention-Archiv, Chat vom Gedächtnis entkoppelt, ChatGate-Historie, Run-Summary/Reports.
   Tests damals 220 pure; Offline-Benchmark Altprofil 126→93 Einträge. **Live-Arme (800 Ticks) fehlen.**
   Phase 3 (Habituation/Context Builder/zeitliche Erholung) nicht begonnen.
2. **Qwen3.5 9B** geladen (unsloth `Qwen3.5-9B-GGUF` Q4_K_M 5.68 GB + `mmproj-F16` 918 MB), Vision-Smoke OK
   (Reh erkannt, 1,9 s), Label „Qwen3.5 9B" in Engine.swift (`bbc9519`). Später mmproj beim Aufräumen gelöscht
   (s. §2) — bei Bedarf neu laden (Download war zuletzt sehr langsam).
3. **Design-Experimente:** 6 Charakter-Ideen, Konzeptbilder für Lumi/Rollo/Mochi erzeugt (image_generate,
   Rate-Limit 429 bei den restlichen 3), Lukas wählte **Mochi (Derpy-Frosch)**; Derpy-Variante per PIL-Edit
   erstellt und gezeigt; **3D-Bau von Mochi steht noch aus** (Freigabe abwarten). Altes Lila-Modell geparkt.
4. **App/DMG-Builds:** 25.12. 21:22, 26.12. 13:48 (nach Pull `789b3f3`), jeweils 35-4b; installiert.
5. **Map_200x200 neu gebaut** (26.12. 14:19) aus `~/Desktop/Map_200x200.blend` (14:15): 29 Objekte inkl. neuer
   Deko (Äpfel, Kuchen, Dose, Bücherregal/Bücher, 2 Bäume), 64 Blocker, 511 ALL_SOLID-Zellen, Spawn (-0.25, 0.25),
   z 0.52. **Achtung:** neue Quelle ist nur **97,3 × 97,3 m** (alter Stand 200 × 200 m; alles ~48,7 % skaliert) und
   **`GEO-body_female_realistic` fehlt** (nur Augen `eye.L/R` übrig → freie Augen in der Welt). Lukas gefragt;
   Antwort offen. Backup altes Pack: `/tmp/map200_backup_dec26`.
6. **iCloud-Dataless-Zwischenfall:** macOS lagerte bei vollem Disk viele Dateien aus (Flag `compressed,dataless`),
   Lesen scheiterte mit `OSError [Errno 11] Resource deadlock avoided` — betroffen: Modelle, `world/city.json`,
   `city.usdz`, `world/build_flatmap.py`, `project.yml`, Swift-Quellen. Reparatur: Modelle nach
   `~/Library/Application Support/BlenderMind/models_store` verschoben (Symlinks), Repo-Tracked-Dateien per
   `git checkout-index -f` wiederhergestellt, alte Build-Artefakte gelöscht (8b-DMG, dist/App, dd), `.gitignore`
   um `models` ergänzt (`9a754c1`). **Falle:** Bei rätselhaften `Errno 11`/„failed to read magic" zuerst
   `ls -lO | grep dataless` prüfen; Dateien notfalls aus Git/App-Kopie neu schreiben.
7. **Live-Freiheit (26.12., diese Session, Commit folgt):** Prompt/Kontext von Vorgaben befreit (Details §5).
   Tests: **275 pure OK**, **10 `test_live_blender` OK**; echter Lauf Qwen3.5 4B: Antwort auf „Hi" =
   **„Hallo! Ich bin auch hier. Ich sehe eine Hütte da drüben."** (5,5 s, `chat_antwort=True`).
   **Nebenbefund:** gebündeltes `Resources/llama/bin/llama-server` segfaultet bei multimodalem Request;
   `Engine.swift` sucht `Resources/bin/llama-server` (existiert nicht) → App nutzt tatsächlich
   `/opt/homebrew/bin/llama-server` (funktioniert). Also: App hängt am Homebrew-Binary; Bündelungspfad/Crash
   sind offene Technik-Schuld (nicht angefasst, weil Fallback aktuell trägt).

## 5. Wahrnehmung und Gespräch (27.12.)

- Der Live-Prompt verrät weder die Rolle der Figur noch ihre Position. Sichtkontakt entsteht über das POV-Bild.
  Der interne Name bleibt für Protokolle und Steuerung erhalten. Explizite Kommandos funktionieren weiter.
- Freie Nachrichten erscheinen als „Wahrgenommene Worte“. Die letzte eigene Absicht und spontane Äußerung
  können bei einer Unterbrechung für höchstens drei Schritte den Bezug liefern. Reflexion und Handoff
  unterscheiden empfangene Worte und eigene Aussagen. Ein leerer Gesprächszug bleibt zulässig.
- [Interne Werkzeuge](RESIDENT_AGENCY.md#local-queries) · position, koerper, erinnere, orte, route, notizen, untersuche, erfahrungen. Eine Abfrage pro
  Entscheidung, rein lesend. Über `--no-resident-tools` abschaltbar. Kein Betriebssystemzugriff.
- `orte` und `route` nutzen abgeschlossene Live-Bewegungen in `life.sqlite`. Keine Rekonstruktion aus
  alten Ticks. Wegnummern gelten pro Profil, Welt und Kartenverzeichnis. Ein Rückweg kann heute blockiert sein.
  Tests mit temporären Profilen über `python3 -m unittest tests.test_paths tests.test_resident_tools tests.test_autonomy.LoopTests`.
- `notizen archiv` durchsucht die letzten 32 explizit geschriebenen Fassungen, `notizen @T` liest Tick T.
  `erfahrungen #A #B` vergleicht belegte IDs. `untersuche T:N` gilt nur für Rang N im Entscheidungstick T.
- Für Erstkontakt ein temporäres leeres Profil benutzen. Frühere Erinnerungen bleiben unverändert.
  Sichtkontakt, Sprecherzuordnung und Werkzeugnutzung mit realem Modell auf dem Mac prüfen.
- **Aktueller Live-Stand im Quellcode** · [Architektur und Abnahme](RESIDENT_AGENCY.md).
  Neue Profile starten ohne vorgegebene Charakterzüge. Für Vergleichsläufe in einem leeren Testordner gibt es
  `--legacy-seed`. Bestehende Profile behalten ihr Selbstbild. Explizit leere Saat bleibt leer.
  Reflexion und Handoff erhalten die Herkunft der Schritte aus dem Entscheidungsprotokoll.
  Eine leere Reflexion lässt Vorhaben bestehen. Zum Abschließen aller Vorhaben dient `vorhaben_beendet`.
  Der unten erwähnte Mac-Build von 17:23 enthält diese neueren Änderungen noch nicht.
  Mac-Build, 4B/9B-Vergleich und Langzeittest stehen aus.
  In der Linux-Testumgebung liefen 272 verfügbare Python-Tests sowie 10 Live-Tests mit FakeBrain erfolgreich.
  Separat bestanden 3 von 6 Szenentests. Die kleine lokale Testwelt enthält weder god_camera noch observer_root
  oder char_model. Die Szenentests auf der vollständigen Creek-Village-Datei erneut ausführen.

### Chatdiagnose im aktuellen Quellcode

[Run-Analyse und Debugging](CHAT_DIAGNOSTICS.md) · `python3 tools/chat_report.py RUN --show-text`.
Neue freie Nachrichten warten auf ihren eigenen Zug. Der Verlauf verknüpft Antworten mit Nachrichten-IDs.
Modellversuche, Fehler und Wechsel stehen in `diagnostics.jsonl`. Der Live-Server erhält die Modell-ID als
Alias. Ausstehend sind der neue Mac-Build und die inhaltliche Prüfung mit realen Modellen.

## 6. Wichtige Befehle

- Pure Tests (ohne Blender):
  `cd ~/Desktop/BlenderMind && CFG=$(ls tests/test_*.py | grep -v -E 'test_(live_)?blender|test_foundation_blender' | sed 's#/#.#; s#\.py$##' | tr '\n' ' '); python3 -m unittest $CFG`
- Blender-Tests: `python3 -m unittest tests.test_live_blender` (10 Tests, ~170 s, FakeBrain, headless);
  `tests.test_blender` (6 Tests, Welt).
- Karte neu bauen: Quelle nach `<pack>/source.blend` kopieren, dann
  `cd ~/Desktop/BlenderMind && bash tools/rebuild_map.sh "$HOME/Library/Application Support/BlenderMind/maps/Map_200x200"`
  (oder direkter Blender-Aufruf wie §3; Log auf `CVF`/Fehler prüfen; Exit 0 allein heißt nicht, dass gebaut wurde,
  wenn das Skript dataless war!).
- App/DMG: `bash packaging/build_app.sh 35-4b --dmg --install`; App still öffnen: `open -g /Applications/BlenderMind.app`.
- Berichte: `python3 tools/cognition_report.py --all`, `python3 tools/benchmark_memory_policy.py --mind <profil>`.
- llama-Smoke: System-Binary `/opt/homebrew/bin/llama-server` benutzen (nicht das gebündelte), z. B.
  `-m <q4> --mmproj <mmproj> --port 8197 -ngl 99 -c 8192 --no-warmup --host 127.0.0.1 -np 2 --cache-reuse 256 --reasoning off`.
- Terminal-Tool: kein `&` im Vordergrund („Foreground command uses '&'") → Skriptdatei schreiben und `bash skript.sh`
  oder `background=true`; heredoc/`python3 -c` können in unattended Turns blockiert sein → `write_file` + Skript.

## 7. Offene Punkte / nächste Schritte

1. **Live-Freiheit verifizieren:** echte Läufe mit Qwen3.5 4B **und** 9B (9B-mmproj fehlt) auf „Hi"/Smalltalk,
   neutrale und frühere Saat getrennt vergleichen. Nur temporäre Testprofile verwenden.
2. **Map_200x200:** Klärung mit Lukas: gewollt auf ~97 m verkleinert? Frauen-Körper absichtlich entfernt
   (Augen übrig)? Bei Bedarf Skalierung 2,055× + Neu-Bau oder Augen entfernen.
3. **llama-server-Bündelung:** gebündeltes Binary crasht multimodal; App nutzt Homebrew-Fallback. Pfad in
   `Engine.swift` (`bin/llama-server` vs `llama/bin/llama-server`) + Build-Skript/Crash klären, damit die App
   ohne Homebrew läuft (dann DMG neu).
4. **Qwen3.5 9B:** mmproj neu laden (unsloth `Qwen3.5-9B-GGUF` `mmproj-F16.gguf`, 918 MB; Download war sehr
   langsam) oder ohne 9B weitermachen; 9B vs 4B Vergleich (docs/MODELS.md).
5. **Phase 2 Live-Experiment** (800 Ticks baseline vs dedupe, Protokoll in `docs/COGNITIVE_HOMEOSTASIS_PHASE2.md`)
   und Phase 3 (Habituation/Context Builder) — Freigabe abwarten.
6. **Foundation:** Mac-Abnahme der neuen UI mit echtem Modell, 10k-Endurance, Objekt-IDs/PRs #1+#2 verifizieren
   (siehe `docs/TODO.md`; viel davon kam von außen auf `main`).
7. **Mochi (Derpy-Frosch)** als 3D bauen, wenn Lukas die Derpy-Variante freigibt (Konzept in
   `assets/chars/concepts/3_mochi_derpy.png` / `3_mochi_variants.png`).
8. App/DMG nach Live-Freiheit gebaut (26.12. 17:23, 35-4b, 3,5 GB) und installiert; neuer Prompt ist im Bundle.

## 8. Fallen & Erfahrungswerte

- **iCloud-Desktop:** Dateien können jederzeit `dataless` werden (Lesefehler `Errno 11`, `head`/`grep`/Blender
  brechen seltsam ab, Build-Skript „läuft durch" ohne Output). Prüfen mit `ls -lO <datei> | grep dataless`;
  tracked Dateien per `git checkout-index -f -- <pfad>` (vorher `rm -f`) wiederherstellen; neue große Daten
  außerhalb von Desktop/ iCloud ablegen (Modelle jetzt in Application Support). `df -h` im Blick behalten.
- **Build-Skript-Pipe:** `tools/rebuild_map.sh` filtert Blender-Output (`grep -E "^CVF|Error|Traceback" || true`);
  wenn Blender das Skript nicht lesen kann, kommt Exit 0 ohne Dateien → immer Timestamps/Log prüfen.
- **ChatGate/Phase-1-Tests:** Erwartungen an alte Filter-Semantik wurden am 26.12. auf „kein Filter" umgestellt;
  `run_summary.chat_gate` zählt weiter `published`, `kinds` (`greeting`/`exact_repeat`), `discarded_attempts` (jetzt 0).
- **Zwei Welten:** Repo `world/world.blend` + `world/city.json` (Creek, für Tests/Karten) vs. Application-Support-
  Kartenpacks (aktive Map `Map_200x200`); `live.py`/App nutzen das Pack (`BM_WORLD_DIR`, `--world-dir` im Engine).
  Der Map-Builder schreibt `world.blend`/`live.blend` im Pack; `char_robot.usdz` wird mitgebaut.
- **App-Fallback:** Engine nutzt `resourceURL("bin/llama-server")`; existiert nicht → `/opt/homebrew/bin/llama-server`.
  Homebrew llama.cpp 1.2.0 (build 13368, commit 7b923e60a) ist die funktionierende Runtime.
- **Doppelte Chat-Speicherung:** gibt es nicht mehr; `gespraech`-Memories aus Altprofilen werden ignoriert/bleiben.
- **`models`-Symlink:** `.gitignore` hat jetzt `models/` und `models`; `~/Desktop/BlenderMind/models` ist ein
  Symlink auf models_store; Build-Skript findet die Modelle darüber.
