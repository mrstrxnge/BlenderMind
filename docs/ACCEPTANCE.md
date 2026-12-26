# Acceptance checks

Run from the repository root. Record the commit, OS, Blender version, model, scene and outcome. Separate mock results from real inference.

## Short checks

```bash
python3 -m unittest tests.test_resident tests.test_foundation tests.test_resident_places tests.test_decisionaudit
python3 -m unittest tests.test_experience tests.test_autobiography tests.test_selfmodel tests.test_selfquery
python3 -m unittest tests.test_core_performance tests.test_memory_performance
python3 -m unittest tests.test_phase1 tests.test_phase2a tests.test_memorypolicy tests.test_phase2d
python3 -m unittest tests.test_foundation_blender
blender -b --factory-startup --python-exit-code 1 -P tests/resident_objects_blender.py
```

The Blender integration tests require Blender. Check for skipped tests. The HTTP fixture uses scripted responses. For the model-free Live check, follow [Live](LIFE.md).

## Mac smoke test

| Check | Expected observation |
| --- | --- |
| Foundation fixture | Start paused, render a POV frame and take a single step |
| Chat while paused | A reply arrives without advancing time, pose or tick |
| Self-questions | With a real model, compare a new profile and an experienced copy. Ask about habits, preferences and changes. Check each answer against the profile and note unsupported claims |
| Automatic movement | Pause stops further steps. Stop exits cleanly |
| Edit a working copy | A successful reload replaces the frame. A broken export leaves the previous map active |
| Real model | Verify a visible scene detail against the actual frame and check an unrelated follow-up |
| Live model switch | Check the selected label and server readiness. Verify Blender continues and the same profile remains active |
| Restart | Check saved memory against the previous session. Foundation does not restore pose or carried items |

## Navigation and decision checks

Use the [decision audit](AUTONOMY_AUDIT.md) to distinguish a fallback wait from a voluntary rest. In Foundation, verify that an interrupted route supplies no preference evidence. Check that renaming a tagged object preserves its history and duplicating its ID suppresses ambiguous learning.

For Live chat and telemetry, run `python3 -m unittest tests.test_live_blender.LiveBlenderTests.test_phase1_telemetry_chat_gate_loop_audit_summary tests.test_live_blender.LiveBlenderTests.test_chat_message_reaches_state_and_answer` with Blender and a compatible world. For performance changes, compare event payloads across revisions and rerun the [benchmarks](CORE_PERFORMANCE.md).

[Long tests are deferred](TODO.md#deferred-long-tests). A passing short test is not evidence of endurance.

<details>
<summary>Historical acceptance records by build, in German</summary>

# Abnahme — BlenderMind v2 („Leben") + v2.2 (Beobachter, Tempo, Navigation)

Protokoll vom 24.12.2026, MacBook Pro **M4 Pro, 24 GB**, macOS 27.0, Blender 5.3.1, llama.cpp 1.2.0.
Bundle: `dist/BlenderMind-35-4b.dmg` (3,4 GB), installiert unter `/Applications/BlenderMind.app`, ad-hoc signiert (`codesign --verify --strict` OK), Manifest: Qwen3.5 4B (`qwen35-4b-q4.gguf` + `qwen35-4b-mmproj.gguf`).

## Automatisierte Tests

| Suite | Ergebnis |
|---|---|
| `tests.test_pure tests.test_brain tests.test_mind tests.test_live_pure tests.test_layout tests.test_nav` | **80 Tests OK** |
| `tests.test_live_blender` (Blender headless, Fake-Brain: 4 Ticks, Restart, Chat, Beobachter, Stop) | **5/5 OK** |
| `tests.test_blender` (Szene/Render/Kamera/Tür, `blender -b world/world.blend -P tests/test_blender.py`) | **7/7 OK** |
| `tools/acceptance_app.sh 75` (installierte App 3×: Start → erster Tick → quit → Prozess-Check) | **FAILS=0**, erster Tick 40 s (kalt) / 12 s / 12 s (8B-Build); 7 s mit 4B-Build |

## Abnahmepunkte (Spec §10)

1. **Start:** Doppelklick → ein App-Fenster (SceneKit, kein Blender-Fenster), Modell lädt, das Wesen lebt sofort weiter; erster Tick ≤ 60 s (kalt 40 s, warm 7–12 s). 3D-Snapshots (`BM_SNAPSHOT`) geprüft: Hof mit Tisch, Kisten, Bällen, Baum, Kammer/Tür.
2. **Flüssigkeit:** SceneKit-Zähler 118 fps (HUD-Snapshot); POV-Render p50 100–195 ms/Tick (`live_log.jsonl`, Ausreißer bis 0,55 s beim ersten Render); Loop-Takt 17–49 Hz; `live.json` 10 Hz + `observer.json`-Herzschlag ≤ 2 s.
3. **Autonomie (20-Tick-Fenster ohne Chat, App-Lauf 1798123417-leben, Ticks 11–30):** `max_repeat` 2, 7 verschiedene (Aktion, Richtung) über 4 Aktionsarten, 4× `merk`, Langeweile 0→10→… (steigt und sinkt), 2 Kollisionen, `ok=true` (`tools/life_stats.py`).
4. **Chat:** `runs/life_t2`: „Beobachter sagt: „Hallo! Ich bin dein Beobachter…"` im Zustandstext des nächsten Ticks; Antwort im selben Tick (`chat_antwort=true`, „Hallo! Ich suche weiter…"), `chat.jsonl` hat beide Seiten, 2× `gespraech` in `memory.jsonl`. In der App: Chat-Nachricht während Lauf 1798121460 → 2 `chat_antwort`.
5. **Neustart:** `runs/life_t2` setzte bei Tick 13 an gespeicherter Position fort, „Getragen: blauer Ball", `Erinnerung: …`, `Selbstbild: …`, `magst: roter Ball` im Zustandstext; App-Läufe setzten fort (Tick 55, 76, 11→40, 41→…), ohne Datenverlust.
6. **Persönlichkeit:** nach 1 Reflexion: `self.json` = Eigenschaften [neugierig, vorsichtig, gesellig, beständig], mag [roter Ball], Interessen, Vorhaben, Selbstbild („…beständiger kleiner Roboter…"); neuer Stand im nächsten Zustandstext; Reflexion als Zeile in `memory.jsonl`.
7. **Endlos:** 61 Ticks in EINEM Lauf (App-Lauf 1798124659-leben, Ticks 88–148, 3,7 min, 73,9 m gelaufen, 0 Kollisionen, p50 2,74 s); Autonomie-Fenster Ticks 91–110: `max_repeat` 2, 10 verschiedene Aktionen (5 Arten), 12 `merk`, Langeweile 0→68→0 (`ok=true`); Chat mitten im Lauf (Tick 106) beantwortet; nach quit keine Restprozesse.
8. **Beenden:** `acceptance_app.sh` 3× → nach ⌘Q/quit keine Prozesse (`BlenderMind`, `llama-server`, `live.py`) mehr; `meta.json` mit `gestoppt: true`, Tick, Dauer, Endposition; Blender reflektiert + speichert vor dem Ende (Stop-Weg max. 8 s).
9. **DMG:** `dist/BlenderMind-35-4b.dmg` 3,4 GB, `hdiutil verify` VALID, App in `/Applications` startet, `codesign --verify --strict` OK. „Neu beginnen" archiviert `mind/` → `mind_alt_<ts>/` (Unit-Test `test_mind` + `Engine.newLife`).
10. **Beobachter (First Person):** Snapshots: Blick aus Augenhöhe (1,6 m), Horizont gerade (Yaw-/Pitch-Rig), keine eigene Figur; Maus-Bewegung schaut um (Cursor entkoppelt/versteckt, Center-Warp), `Esc` gibt die Maus frei, Klick ins 3D-Bild aktiviert wieder; WASD mit Kollision gegen `layout.json`-Objekte. `observer.json` im Run-Ordner; Zustandszeile z. B. `Beobachter (zweiter Charakter, orange): 11.6 m schräg links.` in jedem Tick (Herzschlag-Fix); orange Kapsel im POV-Frame gesehen (Vision-Check `bm_obs_check`).
11. **Tempo (v2.2):** in-App p50 **2,61 s** über 30 Ticks (Qwen3.5 4B) vs. 4,3–5,4 s mit Qwen3-VL 8B → ~1,8–2× schneller; sauber (ohne Blender/SceneKit-Last) 1,35 s p50; 10-Tick-Loops 2,34 s (4B) / 2,07 s (Qwen3-VL 4B) / 1,19 s (2B) / 1,17 s (LFM3-VL 2B, aber Greif-Schleifen). Details: README „Modell & Tempo".
12. **Navigation (v2.2):** `gehe_nach` mit A*-Pfad: `tests/test_nav.py` (8 Tests: Annäherungspunkte frei, Tisch→ablegen, Ball→greifen, 9-m-Schritte + Tür öffnen, Pfad kollisionsfrei, Validierung, Playback folgt Pfad). Echter 12-Tick-Loop mit Kopie des App-Mind-Stands (Ball in der Hand, an der Wand): T89 `gehe_nach table` 9,0 m → T93 `gehe_nach table` „Bei Tisch angekommen" → T94 `ablegen table` „roter Ball auf dem Tisch abgelegt." → T95 `greifen red_ball` → T97 `ablegen table` ✓. Zustandstext hat jetzt `Im Blickfeld: Tisch (links, 12.0 m) · …` und Affordanz-Zeilen (`Ablegen: JETZT möglich …`, `Greifen: JETZT möglich …`); Hinweise bei Dreh-/Ablege-Schleifen nennen `gehe_nach`.

## Bekannte Schwächen (offen)

- Das 4B-Modell „zentriert" den Tisch gern, bevor es ihn erreicht (dreht 2–4 Ticks, bis der Hinweis/gehe_nach greift) — kosmetisch, blockiert aber nicht mehr.
- 2B-Modelle sind schnell, folgen Text-Feedback aber schlecht (Greif-Schleifen) → nur Turbo-Option.
- MLX-Engine (~2–2,5× schneller laut Berichten) nicht eingebaut.

## v3 — Kontext- & Gedächtnissystem (24.12.2026)

- **Greifen/Ablegen entfernt:** Aktionen jetzt `gehen, drehen, gehe_nach, oeffnen, warten`; keine Bälle tragen, keine Greif-Zeilen/Affordanzen; Bälle bleiben Beobachtungs-Objekte.
- **Context Handoff:** alle 100 Ticks + beim Beenden (`Brain.memory_update`, Text-only, Schema `HANDOFF_SCHEMA`) → `handoff.json` + `handoffs/handoff_<tick>.json`; Block „Dein Stand (Handoff von Tick N)" + Ereignisse/Entwicklungen/Entscheidungen/Aufgaben/Fakten in jedem Zustandstext. Echter Lauf (`--handoff-every 4`, 8 Ticks): Handoff Tick 5 + 8, Zustandstext enthält alle Blöcke, p50 2,77 s.
- **Remarkable Memory:** `remarkable.jsonl` (Dedupe, max. 12); Quellen `remarkable_neu`; Laden nach Relevanz (Chat/Notizbuch/Blickfeld-Stichwörter) + neueste als „Unverlierbar: …" (max. 4).
- **Memory Consolidation:** deterministisch alle 50 Ticks (Duplikate → `n`/`zuletzt`; alte unintuitive → `memory_archiv.jsonl`) + LLM-Vorschläge je Handoff (`zusammenfassen`→`konsolidiert`, `veraltet`, `beziehungen`→`beziehung`), Zuordnung über stabile Memory-IDs. Echter Lauf: `merged 1, relations 1` je Handoff.
- **Context Manager:** Selbst → Handoff → Unverlierbar → Lage/Blickfeld → Erinnerungen (letzte 3 + 2 relevante) → Chatverlauf (letzte 4) → offene Chat-Nachricht → Aktion/Notizbuch → Hinweis.
- **Tests:** `test_context.py` 8, `test_live_blender.py` 6 (+ Handoff-Zyklus, Restart mit Handoff/Unverlierbar), pure/live_pure/nav/brain/blender angepasst — alle grün (Details: Spec `docs/superpowers/specs/2026-12-24-v3-kontext-design.md`).

## v4 — Figur & fertige Map (24.12.2026)

- **Assets:** `assets/city/medieval_mmo_starter_realm_scene.glb` (CC0, 3dassets.dev Starter-Scene), `assets/chars/character-robot.glb` + `character-knight.glb` (Kenney Mini Characters, CC0) — Lizenzen in `assets/README.md`.
- **Welt:** `blender -b --python-exit-code 1 -P world/build_city.py` → 216 Bauteile, 118 k Dreiecke, `city.usdz` 4,8 MB, `city.json` (28 Objekte, 70 Blocker, 656 erreichbare 1-m-Zellen, BFS: alle 28 Objekte erreichbar).
- **Tests:** pure 75 OK; `test_blender` 6 OK; `test_live_blender` 6 OK.
- **Echter Lauf `runs/v4test` (Qwen3.5 4B, 10 Ticks):** gehe_nach brunnen → tisch → taverne → markt_1; 17,8 m, 0 Kollisionen, p50 2,16 s, Render p50 184 ms.
- **App:** `xcodebuild BUILD SUCCEEDED`; SceneKit-Snapshot zeigt Städtchen + Roboter + Bälle (USDZ-Pfad verifiziert); Bundle neu gebaut/installiert, Abnahme 3× PASS.


## v4.1 — Waldlager + Worker-Figur (24.12.2026)

- Assets: Kenney Mini Forest + Mini Dungeon (CC0, Auszug), Quaternius Worker_Male (CC0). Map 16,8 × 16,8 m, 16 Objekte, 16 Blocker, 141 erreichbare Zellen, alle Ziele erreichbar.
- `world/build_camp.py` → world.blend (917 KB), city.usdz (380 KB, Y-up: x ±8.9, y −0.7..5.8, z ±8.4), char_robot.usdz (175 KB, 1.8 m), city.json (16 Objekte).
- Tests: pure 75 OK · test_blender 6 OK · test_live_blender 6 OK.
- Echter Lauf runs/v4test (Qwen3.5 4B, 10 Ticks): 17,9 m, 0 Kollisionen, p50 2,46 s, Render p50 126 ms.
- App: `xcodebuild BUILD SUCCEEDED`; Snapshot: Lichtung mit Hütte, Zelten, Tisch, Bäumen, Worker-Figur.

## v5 — Pino-Prinzip (24.12.2026)

- Neu: `agent/pino.py` (Bedürfnisse/Angebot/Autopilot/Fähigkeiten), `agent/art.py` (PNG-Maler), `tests/test_pino.py`; Schema +`motiv`/`plan` (Strings) +`malen`.
- Tests: pure 90 OK · test_live_blender 7 OK (inkl. queue→autopilot) · test_blender 6 OK.
- Echter 4B-Lauf (10 Ticks): Tick 1 modell gehe_nach huette + plan, T2 queue, T3 queue, T4–10 autopilot; 9,0 m, 0 Kollisionen, latency 5,02 s, Render p50 179 ms.

## v6 — Creek Village, keine Objektlisten, Pino komplett (24.12.2026)

- Map: `assets/creek/Creek_Village_V5.blend` (Lukas' Download, unverändert genutzt) → `world/build_creek.py` → world.blend 97 MB, city.usdz 51 MB (31 `cv_*`-Meshes, ~1,5 M Tris), heightmap 52×50, 494 Blocker, 6504 begehbare 0,5-m-Zellen. `city.json` nur name/bounds/ground_z/heightmap/spawn/blockers.
- Spawn (24,25; 2,25) z 5,37 (Wiese südlich, Blick Norden zum Dorf); POV-Render geprüft (Häuser, Wiese, Hügel, Himmel).
- Aktionen: gehen/drehen/warten/malen; kein gehe_nach, keine Objekte/Bälle/`seen` mehr (worlddata/act/observe/brain/mind/scene + GameScene.swift umgebaut).
- Pino-Rest: DELTA (Kontextblöcke nur bei Änderung), CLASSIFY (`stufe` fast/quality/skip), EXPLORE (`rut_score`), ADAPT (`heartbeat_factor` im Takt).
- Tests: pure 88 OK · Blender-Szene 6 OK · Live-Blender 7 OK (inkl. queue→autopilot, malen-PNG, DELTA).
- Echter 4B-Lauf (10 Ticks): Tick 1 modell/quality `gehen 2.0 s` (motiv Neugier) + plan [drehen, warten] → T2/T3 queue → T4–10 autopilot; 2,4 m, 0 Kollisionen, latency 4,11 s, Render p50 434 ms.

## v6.1 — Map 1:1 (Korrektur, 24.12.2026)

- `world/build_creek.py`: Quell-Blend unverändert (19 844 Objekte, Gras, Licht, Kameras, Animation bleiben), nur Figur/Beobachter/POV-Kamera ergänzt → world.blend 69,7 MB.
- `world/convert_glb.py`: gelieferte GLB → city.usdz 42,8 MB (Y-up, BBox x ±55, y −4..25,65, z ±52).
- Physik ganze Map: 108×100 Raster, 2 571 begehbare Zellen, 259 Blocker, Spawn (24,5; 2,5) z 5,4.
- Tests: pure 88 OK · Szene 6 OK · Live-Blender 7 OK (43 s). Echter 4B-Lauf: 10 Ticks, 7,2 m, 0 Kollisionen, latency p50 3,64 s, Render p50 1 275 ms.
- App startet bei Abnahme still (`open -g`, `BM_NO_FOREGROUND=1`).

## Chat-Fix (24.12.2026)
- Problem: Wesen antwortete auf Beobachter-Fragen immer „Hallo, wie geht es dir?“ (4B-Modell grüßte nur; Floskel wiederholt).
- Fix: `ChatGate.state_lines` hängt „AUFGABE JETZT …“-Zeile an, Floskel-/Wiederholungsfilter (bis 3 Versuche, `_norm`), Prompt-Regel geschärft; Tests `test_chat_gate_rejects_generic_and_repeat`. Echter 4B-Lauf: Antwort „Ich erkunde neue Ecken und male gerne.“

## v6.2 — Hobby „malen" entfernt (24.12.2026)
- Kein hartcodiertes Hobby mehr: Aktionen nur `gehen|drehen|warten` (Schema/Prompt/Validierung/Playback), `agent/art.py` gelöscht, `kunst/`-Ordner + Zähler + Fähigkeit „malen" weg, Bedürfnis „Ausdruck" weg (4 Bedürfnisse: Müdigkeit, Neugier, Gesellschaft, Ruhe), Angebot ohne malen, Autopilot nur noch bei `warten`.
- Tests: 88 pure OK (inkl. `test_malen_is_rejected`/`test_malen_is_rejected` in Nav/Pino, `malen` in removed_actions) · Live-Blender 7 OK. Echter 4B-Lauf (4 Ticks): gültige Aktionen, Chat-Antwort „Ich erkunde neue Ecken und beobachte die Natur."

## v6.3 — Weniger Trittfallen + Anzeige-Farben (24.12.2026)
- Physik neu über die ganze Map mit 0,5-m-Raster (216×200): 32 852 begehbare Halbmeter-Zellen (8 213 m², vorher 2 571 m²). Überhang-Regel: Baumkronen/Dachtraufen über 1,35 m blockieren nicht mehr (zweiter Ray knapp über dem Boden prüft nur echte Hindernisse: Wände, Zäune, Kisten, Felsen, Stämme, Wasser) → 5 690 Überhang-Zellen geöffnet; 1 166 Blocker.
- Kollisionsradius 0,22 m (statt 0,3) → 1-m-Gassen bleiben für KI und WASD-Charakter begehbar (vorher blieben Halbmeter-Ränder/Zellen hängen).
- Anzeige-Farben: Gelieferte GLB hat 0 Texturen; Terrain/Gras/Laub/Borke nutzen nur Vertexfarben (COLOR_0) → SceneKit/USD rendert schwarz. `world/convert_glb.py` setzt für diese 10 Materialien die mittlere Vertexfarbe als Base-Color (Anzeige-Kopie) → Hügel/Wiese grün, Bäume grün/braun (Snapshot geprüft).
- Tests: 88 pure OK, Live-Blender 7 OK.

## v6.4 — Flacher, einfacher, Bach als Fläche (24.12.2026)
- Hochachse × 0,6 (map_scale): Terrain-Hügel 21,6 → 13,0 m, Häuser/Bäume entsprechend niedriger; Figuren/Kameras bleiben echte Größe (Worker 1,75 m, Augen 1,6 m).
- Gras + kleine Details entfernt: 14 749 Objekte gelöscht (V5_* Grasbüschel/Flecken, Kräuter, Pilze, Brennholz, Nägel, Riemen, Moos, Ufersteine, Gemüse, Beet-Deko …) → 4 881 Meshes (vorher 19 630), world.blend 34 MB (vorher 70); SceneKit-Kopie: 7 021 Detail-Nodes entfernt (11 124 Meshes).
- Bach: Material „V4_Directional_flow_animated" ersetzt durch einfache statische Fläche `m_wasser` (blau 0.16/0.34/0.46, rau 0.4), keine Animation (frame_set(1), animation_data_clear; USDZ ohne Animation).
- Physik neu: 839 Blocker (vorher 1 166), 33 077 begehbare 0,5-m-Zellen (8 269 m²), 5 184 Überhang-Zellen offen, Spawn (24,25; 2,25) z 3,22; Kollisionsradius 0,22. Bach/Steine blockieren nicht mehr als Trittfallen (Ufersteine weg, flachere Hänge).
- Tests: 88 pure OK · Szene 6 OK (2,7 s) · Live-Blender 7 OK (31 s statt 60). Snapshot + POV geprüft: flach, sauber, Bach flach blau, hell.

## v6.5 — Karten-Startmenü (24.12.2026)
- App zeigt beim Start ein Menü „Karte wählen" (Overlay): builtin `Creek Village` + alle Ordner in `~/Library/Application Support/BlenderMind/maps/<Name>/` (benötigt `city.json`, `city.usdz`, `world.blend`; `char_robot.usdz` optional). Gewählte Karte wird in `active_map.txt` gemerkt; Klick auf andere Karte = App startet neu (BM_SKIP_MENU=1).
- Engine nutzt `worldDir` (builtin = Resources/world, sonst maps/<id>) für city.json/city.usdz/char_robot.usdz/world.blend; Python bekommt `BM_WORLD_DIR` (worlddata.py liest city.json von dort).
- Tests: Menü-Snapshot geprüft (2 Karten gelistet, Layout ok); `BM_WORLD_DIR` Python-Test OK; Abnahme FAILS=0 (3 Läufe, mit BM_SKIP_MENU=1). Testkarte danach entfernt.

## v6.6 — Map 200×200 als zweite Karte (24.12.2026)
- `world/build_flatmap.py`: baut aus der flachen 200×200-Ebene ein Karten-Paket (world.blend 758 KB, city.json 157 KB, city.usdz 3,6 KB, char_robot.usdz 175 KB) → `maps/Map_200x200/`, `active_map.txt` gesetzt, Startmenü zeigt sie mit Haken; Creek-Mind nach `mind_creek_v64` archiviert.
- Geprüft: Python-Gegenprobe (Name „Map 200×200“, Bounds ±99, 39 204 Zellen, Spawn frei), SceneKit-Snapshot grün/Himmel, App-Testlauf 55 Ticks ohne Fehler.

## v6.7 — Karte in Blender editieren, Auto-Neubau (24.12.2026)
- source.blend im Kartenpaket; App baut bei neuerem source.blend automatisch neu (world.blend, city.json, city.usdz, char_robot.usdz). Getestet: touch source.blend 21:07:24 → App-Start → world.blend/city.json 21:07:41 neu.
- build_flatmap.py generalisiert (Boden-Erkennung, 0,5-m-Raycast-Physik mit LOW_STEP/HEADROOM, Merge-Fix, alle Meshes in city.usdz); tools/rebuild_map.sh; Menü-Stift öffnet source.blend.
- Bundle enthält world/*.py + assets/chars. Menü-Snapshot geprüft (Stift bei Map_200x200, Haken auf Map_200x200).

## v6.8 — Hot-Reload + Live-Ansicht in Blender (24.12.2026)
- source.blend speichern → App baut in ~3 s neu und lädt Szene + KI-Blender neu (Watcher 1 s, Log-Haken BM_RELOAD_LOG). Getestet: touch → reload, mtime world/live/city neu, Blender-PID neu, App läuft.
- live.blend: KI + Beobachter sichtbar in Originalgröße (1,77 inkl. Hut / 1,65 m), live_camera folgt; Script `blender_live_view.py` liest `live_view.json` (10 Hz von der App) und bewegt Figuren/Kamera. Script-Test: char auf (-1.5; 21.64), Kamera (1.7; 17.14; 2.4) ✓. Menü: ▶-Button neben Stift (Snapshot geprüft).

## v6.9 — „Komm zu mir" (zu_beobachter, 24.12.2026)
- Ursache: keine Navigation zum Beobachter möglich (nur relative Züge). Neu: Aktion `zu_beobachter` (≤3 s, ~3,6 m, stoppt 1,2 m vor ihm, dreht sich selbst) + Relativwinkel/Hinweis in der Beobachter-Zeile + ChatGate-/Prompt-Hinweis + Angebot + plan-Strings.
- Tests: 89 pure OK. Echter 4B-Lauf: 2 Züge → angekommen (1,2 m), Antwort inhaltlich.

## v6.10 — Navigation + Chat-Kommandos (24.12.2026)
- A*-Navigationsraster 0,5 m (`navgrid.py`), `geh_zu` in `act.py`, deterministischer Chat-Parser (`kommando.py`), ein Aufgaben-Slot in `live.py`, Statuszeilen im Chat (system), `objekte.json` für „geh zu <Name>“.
- Tests: 96 pure OK · 8 Live-Blender OK (inkl. „komm zu mir“-Kommando). Flat-Map-Probe: 6 m in 2 Schritten angekommen, keine LLM-Aufrufe für den Befehl.

## v6.12 — Creek Village zurückgesetzt + Low-Poly (24.12.2026)
- Originalhöhe (Z 1.0), Gras/Details/Fluss-Material zurück, kein Zuschnitt; Low-Poly: flache Flächen + Planar-Dissolve 6° + Decimate 0,15 (USDZ 7,7 MB).
- Tests: 115 pure OK · 6 Szene OK · 9 Live-Blender OK.

</details>
