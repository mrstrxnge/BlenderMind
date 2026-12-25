> Historical design. Use the current [A–Z scope](../../VISION_I_Z.md) for implementation decisions. [Current documentation](../../README.md) · [Open work](../../TODO.md)

# BlenderMind Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans to implement this plan task-by-task. Steps use checkbox (`- [ ]`) syntax for tracking.

**Goal:** Kleiner LLM-Charakter lebt in einer Blender-Welt, sieht per Kamera, bewegt sich frei, erfüllt Aufgaben — verpackt als macOS-App im DMG, die beim Beenden alles schließt.

**Architecture:** Ein Blender-Hintergrundprozess (`-b`) hält Welt + Schleife (Python), ein gebündelter `llama-server` beantwortet Bild+Text mit JSON-Aktionen (HTTP localhost). Die SwiftUI-App startet/überwacht/beendet beide Kindprozesse und zeigt POV-Bild + Denk-Log.

**Tech Stack:** Blender 5.3.1 (bpy 3.13), Python 3.13 (stdlib), llama.cpp 1.2.0 (`llama-server`), Qwen3-VL GGUF, SwiftUI/AppKit, xcodegen/xcodebuild, hdiutil.

**Spec:** `docs/superpowers/specs/2026-12-24-blendermind-design.md`

## Global Constraints

- Keine externen Python-Pakete (Blender-Python hat nur stdlib) — auch nicht in Tests.
- Agent-Module `worlddata.py`, `geometry.py`, `act.py`, `observe.py`, `brain.py` importieren `bpy` nur in Funktionen (headless mit System-Python testbar).
- Koordinaten: x nach Osten, y nach Norden; yaw (Blick) in Grad, 0° = +y, 90° = +x; Richtung = (sin(yaw), cos(yaw)).
- Hof 24×24 m (Wände bei ±12), Charakterradius 0.3 m, Augenhöhe 1.6 m, Tempo 1.2 m/s, 30 Hz-Untersteps, Tick-Limit Default 40.
- Objektnamen: `red_ball`, `blue_ball`, `table`, `crate_1`, `crate_2`, `tree`, `door`.
- LLM-Output: JSON nach Schema §5 Spec, `temperature 0.2`, `max_tokens 300`, `response_format json_schema strict`.
- App-Bundle-ID `com.mrstrxnge.blendermind`, Deployment-Target macOS 14, ad-hoc signiert.
- Alle Ausgaben/Kommentare dürfen deutsch sein; Code-Bezeichner englisch.

## Review Focus

- Modell liefert `ziel` als Fantasienamen oder `null` für `greifen` → Aktion darf nicht crashen oder falsch greifen; Reichweiten-Raycast entscheidet, `warten` + Hinweis im Zustand.
- `gehen` mit `dauer_s` 3.0 gegen eine Wand → Charakter bleibt an der Wand stehen (nicht durchrutschen), `kollidiert=true`, Position ändert sich über Ticks nicht endlos (Watchdog greift nach 3 Ticks).
- `ablegen` direkt neben Tisch/Wand → Ball darf nicht in einem Kollider landen; bei Platzmangel Fehlschlag mit Meldung, Ball bleibt getragen.
- App beenden während das Modell lädt oder mitten im Blender-Render → beide Kindprozesse binnen 3 s weg, kein Zombie; zweiter Doppelklick startet nichts doppelt.
- Fehlt Modell-/Größenangabe oder liefert der Server Fehler 500/Zeitüberschreitung → Episode endet mit `meta.json` (`error`) statt hängenzubleiben; App zeigt Fehler.

---

### Task 1: Geometrie, Weltzustand, Aktionsausführung (pur, ohne Blender)

**Files:**
- Create: `agent/worlddata.py`, `agent/geometry.py`, `agent/act.py`, `agent/observe.py` (nur `build_state_text`), `tests/test_pure.py`
- Create: `tasks.json`

**Interfaces:**
- `worlddata.py`: `OBJECTS: dict` (Name → dict mit `pos`, `kind`, `radius`|`size`, `color`, `movable`), `TABLE_TOP = {"x":(1.7,3.3), "y":(2.55,3.45), "z":0.79}`, `ARENA_HALF=12.0`, `WALL_INNER=11.85`, `CHAR_RADIUS=0.3`, `EYE_HEIGHT=1.6`, `SPEED=1.2`, `SPAWN=(0.0,-1.5,0.0)`, `OBJECT_NAMES=(...)`, `load_tasks(path) -> list[dict]`.
- `worlddata.World`: `balls: {name: {"x","y","z","support"}}`, `held: str|None`, `door_open: bool`; Methoden `reset(class_name)`, `predicate(name) -> bool` (`ball_auf_tisch`, `freilauf` nur Metrik, `beschreiben` extern), `snapshot() -> dict`, `restore(d)`.
- `worlddata.ball_colliders(world) -> list` und `box_colliders(world) -> list`: Kollider als Tupel `("box", xmin,xmax,ymin,ymax)` bzw. `("circle", cx,cy,r)`; Wände inkl. Türlücke (|x|<0.6 in `wall_s` nur wenn `door_open`), Tisch, Kisten, Baumstamm, Bälle (wenn `support=="ground"`).
- `geometry.py`: `raycast(ox, oy, yaw_deg, colliders, max_dist=30.0) -> float`; `five_rays(x, y, yaw_deg, colliders) -> dict` (Schlüssel `geradeaus`, `schraeg_links`, `links`, `schraeg_rechts`, `rechts`; Winkel 0,-30,-60,+30,+60); `circle_blocked(x, y, r, colliders) -> bool`.
- `act.py`: `CharState(x, y, yaw, held, world)` mit `apply(action: dict) -> dict` Rückgabe `{"moved_m": float, "collided": bool, "message": str}`; `turn_to`, `normalize_yaw`.
- `observe.py`: `build_state_text(state, world, task_text, tick, max_ticks, last_result, recent, notebook, stuck) -> str`.

- [ ] **Step 1: Failing tests schreiben** (`tests/test_pure.py`, stdlib `unittest`; Fälle: `test_walk_straight`, `test_walk_blocked_by_wall`, `test_turn_normalizes`, `test_grab_red_ball_in_reach`, `test_grab_nothing_in_reach`, `test_place_on_table_sets_predicate`, `test_place_on_grass_keeps_predicate_false`, `test_place_no_space_fails`, `test_open_door_allows_passage`, `test_closed_door_blocks`, `test_raycast_box_distance`, `test_raycast_circle_distance`, `test_five_rays_keys`, `test_state_text_contains_fields`)
- [ ] **Step 2: Lauf fehlschlagen lassen** — `python3 -m unittest tests.test_pure -v` → FAIL (Module fehlen)
- [ ] **Step 3: Module implementieren** (Werte exakt nach Spec §4/§5; `gehen`: Schleife `int(dauer*30)` Schritte à `SPEED/30`; Kollision ⇒ Schritt nicht ausführen, Stop; `greifen`: Ball mit Abstand ≤ 1.0 m zum Charakter; `ablegen`: Punkt 0.6 m voraus, auf Tisch wenn in `TABLE_TOP`, sonst Boden; Kollision mit anderem Kollider ⇒ Fehlschlag)
- [ ] **Step 4: Tests laufen lassen** — `python3 -m unittest tests.test_pure -v` → OK (≥ 14 Tests)
- [ ] **Step 5: Commit** — `git add agent tasks.json tests/test_pure.py && git commit -m "feat: Weltgeometrie, Weltzustand, Aktionsausführung + Tests"`

### Task 2: Brain (Schema, Prompt, Validierung, HTTP-Client)

**Files:** Create `agent/brain.py`, `tests/test_brain.py`

**Interfaces:**
- `ACTION_SCHEMA: dict` (Spec §5), `SYSTEM_PROMPT: str` (deutsch; Rolle, Sichtregeln, Objektnamen, Aktionsbedeutung, „nur behaupten was im Bild/Zustand steht")
- `validate_action(obj: dict) -> tuple[dict, list[str]]` — klemmt `richtung_grad` auf −180..180 (int), `dauer_s` auf 0.25..3.0, `notiz[:300]`, `ziel` auf `OBJECT_NAMES` oder `None`; unbekannte `aktion` ⇒ `warten`; fehlende Felder ⇒ Defaults + Warnung.
- `class Brain(server: str, tag: str)` mit `decide(png_path: str, state_text: str, task_text: str) -> dict` → `{"raw": str, "action": dict, "warnings": [...], "latency_s": float, "prompt_tokens": int, "out_tokens": int, "tok_per_s": float}`; HTTP via `urllib.request`; 1 Retry bei Fehler/ungültigem JSON, danach Exception `BrainError`.

- [ ] **Step 1: Tests schreiben** (`test_validate_clamps_ranges`, `test_validate_bad_ziel_becomes_none`, `test_validate_unknown_action_becomes_wait`, `test_validate_missing_fields_get_defaults`, `test_validate_truncates_notiz`)
- [ ] **Step 2: FAIL bestätigen** — `python3 -m unittest tests.test_brain -v`
- [ ] **Step 3: `agent/brain.py` implementieren**
- [ ] **Step 4: PASS** — `python3 -m unittest tests.test_brain -v`
- [ ] **Step 5: Commit** — `git add agent/brain.py tests/test_brain.py && git commit -m "feat: LLM-Client mit JSON-Schema und Aktionsvalidierung"`

### Task 3: Welt bauen + Szenen-Anbindung + Render

**Files:** Create `world/build_world.py`, `agent/scene.py`, `tests/test_blender.py`

**Interfaces:**
- `scene.py`: `setup_world_objects(objs)` — findet `char_root`, `char_camera`, `red_ball`, `blue_ball`, `door` und wendet `CharState`/`World` sichtbar an (Bälle: Boden/Tisch/Getragen 0.5 m voraus, z=1.1; Tür: offen = 90° um Scharnier an x=−0.6, geschlossen = 0°; Charakter: Location + Z-Rotation `-yaw` (Blender zählt CCW von +x!), Kamera lokaler Nickwinkel −8°); `render_pov(out_path, resolution=(448,336)) -> None`.
- `world/build_world.py`: Aufruf `blender -b --factory-startup -P world/build_world.py` erzeugt `world/world.blend` deterministisch: Boden 24×24, 4 Wände (Türlücke in `wall_s` |x|<0.6, 2.2 m hoch) + Kammer hinter der Tür (x ±1.5, y −12.3..−15.3), Tisch (Platte 1.6×0.9 auf z 0.79 + 4 Beine als eigenes Objekt `table`), `crate_1`, `crate_2`, `tree` (Stamm + Krone), `red_ball`, `blue_ball`, `door` (1.2×2.2×0.06, Origin am Scharnier x=−0.6), `char_root` (Empty) mit Kapsel-Körper und 2 Augen, Kamera `char_camera` (18 mm, Sensor 36, Clip 0.05..200), Sonne + Fülllicht, Himmelsblau, View Transform `Standard`, Engine `BLENDER_EEVEE`, 8 Samples, Auflösung 448×336; speichert `world/world.blend`.
- Test: `blender -b world/world.blend -P tests/test_blender.py` → prüft Objekte vorhanden, POV-Render > 20 kB, `setup_world_objects` verschiebt Ball korrekt (Positionscheck), Tür offen/zu Rotation.

- [ ] **Step 1: Test schreiben** (`test_scene_objects_exist`, `test_pov_render_nonempty`, `test_scene_reflects_ball_on_table`, `test_door_rotation_follows_state`) in `tests/test_blender.py`, Runner am Ende: `sys.exit(0 if ok else 1)`
- [ ] **Step 2: FAIL** — `blender -b --factory-startup -P tests/test_blender.py`
- [ ] **Step 3: `world/build_world.py` + `agent/scene.py` implementieren**, `world.blend` erzeugen
- [ ] **Step 4: PASS** — `blender -b world/world.blend -P tests/test_blender.py`; Sichtprüfung POV einmal ansehen
- [ ] **Step 5: Commit** — `git add world agent/scene.py tests/test_blender.py && git commit -m "feat: Hof-Welt, Szenen-Anbindung, POV-Render"` (world.blend mit committen, < 1 MB)

### Task 4: Episode-Logger + Tick-Schleife (scripted + live)

**Files:** Create `agent/log.py`, `agent/loop.py`, `tests/test_loop_scripted.py`

**Interfaces:**
- `log.py`: `class EpisodeLogger(run_dir)` → `log_tick(d: dict)`, `write_meta(d: dict)`, `make_mp4()` (nur wenn `shutil.which("ffmpeg")`), `copy_current(frame_path)`; legt `frames/`, `log.jsonl`, `meta.json`, `current.png` an.
- `loop.py` (in Blender, `blender -b world/world.blend -P agent/loop.py -- --task-id ID [--task-text TEXT] [--max-ticks N] [--run-dir DIR] [--server URL] [--model-label M] [--scripted FILE] [--godview]`): baut Szene→State, führt Ticks aus, schreibt Log, prüft Prädikat, Watchdog (3 Ticks < 0.05 m ⇒ `stuck`), beendet bei Erfolg/max_ticks, schreibt `meta.json` (`success`, `ticks`, `error` optional), Exit-Code 0; bei Fehler `meta.json` mit `error` + Exit 1.
- `--scripted` liest JSON-Liste von Aktionen (ohne LLM) — für Tests/Demo.
- `tasks.json`: `[{"id","titel","text","max_ticks","predicate","success_metric"}]` mit `freilauf`, `beschreiben`, `ball_auf_tisch`.

- [ ] **Step 1: Test schreiben** (`tests/test_loop_scripted.py`: baut Episode-Ordner, ruft loop.py per subprocess `Blender -b world.blend -P agent/loop.py -- --task-id ball_auf_tisch --scripted ... --run-dir <tmp>`; prüft Exit 0, `meta.success == true`, 6 Logzeilen, 6 Frames, `episode.mp4` existiert) — Script-Sequenz: drehen? Nein: gehen auf Ball zu … (Pfad: von (0,−1.5) zu `red_ball` (0.6,1.6): Richtung atan2(0.6, 3.1)=10.9° → gehen 11°, 2.2 s ≈ 2.64 m → Position ≈ (0.50, 1.10); Abstand zu Ball ≈ 0.50 m ✓; greifen; drehen 150°? Um zum Tisch zu kommen: von (0.5,1.1) nach (2.5,2.2) → Richtung atan2(2.0,1.1)=61°; gehen 61°, 1.6 s ≈ 1.92 m → (2.18, 2.03) — Abstand Tisch y-Kante 2.55 − 2.03 = 0.52 ✓; drehen 0; ablegen → Punkt 0.6 m voraus (2.18, 2.63) liegt in TABLE_TOP x[1.7,3.3], y[2.55,3.45] ✓ → success).
- [ ] **Step 2: FAIL** — `python3 -m unittest tests.test_loop_scripted -v`
- [ ] **Step 3: `agent/log.py`, `agent/loop.py`, `tasks.json` implementieren**
- [ ] **Step 4: PASS** — `python3 -m unittest tests.test_loop_scripted -v`
- [ ] **Step 5: Live-Lauf mit 8B** (manuell, llama-server starten): `freilauf` 10 Ticks → Log lesen, Prompt/Verhalten prüfen; `beschreiben` 8 Ticks → Objekt-Trefferquote notieren; ggf. Systemprompt/Zustandstext nachschärfen (Änderungen als Ruling notieren).
- [ ] **Step 6: Commit** — `git add agent tasks.json tests && git commit -m "feat: Tick-Schleife, Episoden-Logger, Aufgaben"`

### Task 5: Benchmark 8B vs 4B

**Files:** Create `tools/benchmark.py`

**Interfaces:** `python3 tools/benchmark.py --models 8b,4b --tasks freilauf,ball_auf_tisch,beschreiben --runs 3 --out runs/bench/` → startet llama-server je Modell selbst (freier Port), fährt Episoden, schreibt `summary.csv` + `summary.md` (Erfolg, Ticks, Latenz p50/p90, Meter, Kollisionsanteil, Abdeckung) und druckt Tabelle.

- [ ] **Step 1: Skript schreiben** (nutzt `subprocess` + `tools`-Helfer)
- [ ] **Step 2: Lauf 8B × 3 Aufgaben × 3 Läufe** (max_ticks aus tasks.json) → summary.md lesen
- [ ] **Step 3: Lauf 4B** → Vergleich; Entscheidung Default-Modell in Spec §7 festhalten (Ruling, falls abweichend von 8B)
- [ ] **Step 4: Commit** — `git add tools docs && git commit -m "feat: Benchmark + Modellentscheidung"`

### Task 6: SwiftUI-App

**Files:** Create `app/BlenderMind/project.yml`, `app/BlenderMind/Sources/BlenderMindApp.swift`, `Engine.swift`, `ContentView.swift`, `Info.plist`

**Interfaces:**
- XcodeGen-Projekt (macOS App, SwiftUI, Bundle-ID `com.mrstrxnge.blendermind`, Deployment 14.0, keine Sandbox-Entitlements, `GENERATE_INFOPLIST_FILE=NO` + eigene `Info.plist`).
- `Engine: ObservableObject` — `start(taskId:taskText:model:maxTicks:)`, `stop()`, `openWorldView()`; Ressourcenpfade relativ `Bundle.main.resourceURL` (`bin/llama-server`, `models/manifest.json`, `Blender.app/Contents/MacOS/Blender`, `world/world.blend`, `agent/loop.py`, `tasks.json`); Entwicklungsmodus per Env `BM_RESOURCES` (Overlay über Bundle-Resources, damit die App vor dem Bundling gegen `~/Desktop/BlenderMind` läuft).
- Lauf-Ordner `~/Library/Application Support/BlenderMind/runs/<ts>-<taskId>/`; Timer 0.5 s liest `current.png` + neue `log.jsonl`-Zeilen + `meta.json`; Picker für Aufgabe/Modell, Textfeld, Stepper Max-Ticks, Start/Stopp, „Weltansicht", Statuszeile; Fenster schließen beendet App (`applicationShouldTerminateAfterLastWindowClosed = true`).
- Beenden: SIGTERM an beide Kinder, 1.5 s warten, SIGKILL; PID-Datei `~/Library/Application Support/BlenderMind/pids`; beim Start verwaiste PIDs (nur wenn Kommandopfad passt) killen.
- `models/manifest.json`: `[{"id":"8b","label":"Qwen3-VL 8B","model":"qwen3vl-8b-q4.gguf","mmproj":"qwen3vl-8b-mmproj.gguf"}, {...4b...}]` — App zeigt nur vorhandene Dateien an.

- [ ] **Step 1: SwiftUI-Dateien + project.yml schreiben**, `xcodegen generate && xcodebuild -project … -configuration Release build` (DEVELOPER_DIR gesetzt)
- [ ] **Step 2: Dev-Lauf** mit `BM_RESOURCES`: App starten (open), `llama-server` + `Blender` tauchen in `pgrep` auf, `current.png`/Log erscheinen, App per `osascript 'tell application "BlenderMind" to quit'` beenden → `pgrep -fl "llama-server|Blender"` leer (3×).
- [ ] **Step 3: Commit** — `git add app && git commit -m "feat: SwiftUI-App (Start/Stopp, POV, Log)"`

### Task 7: Bundling, DMG, Abnahme

**Files:** Create `packaging/build_app.sh`, `packaging/Info.plist`-Anpassung falls nötig, `README.md`

**Interfaces:** `packaging/build_app.sh <8b|4b> [--dmg]`:
1. `xcodebuild` Release-Build der App nach `dist/BlenderMind.app` (Ressourcen-Overlay aus via `BM_RESOURCES` nicht gesetzt).
2. `ditto` Blender.app → `Resources/Blender.app`; `llama-server` + seine dylibs (`otool -L`: `@rpath/libllama-server-impl.dylib`, `libllama-common.1`, `libmtmd.1`, `libllama.1`, `/opt/homebrew/opt/ggml/lib/*`, `/opt/homebrew/opt/openssl@4/lib/*`) → `Resources/llama/` mit `@executable_path/../llama` rpath (`install_name_tool -add_rpath`), damit nichts aus `/opt/homebrew` gebraucht wird.
3. Modell-Dateien + `manifest.json` (nur gewählte Variante) → `Resources/models/`; `world.blend`, `agent/*.py`, `tasks.json`.
4. `codesign --force --deep -s - dist/BlenderMind.app`; `hdiutil create -volname BlenderMind -srcfolder stage -ov -format UDZO dist/BlenderMind-<modell>.dmg`.
5. Test: App nach `/Applications` kopieren, per `open` starten, 60 s bis erster Tick, Aufgabe `freilauf` bis Ende laufen lassen, per `osascript quit` beenden, `pgrep` leer; Ergebnis in `dist/ACCEPTANCE.md`.
- Abnahmepunkte 1–7 aus Spec §11 abhaken; `README.md` (Bedienung, Beenden, Modellvarianten, Grenzen).

- [ ] **Step 1: Skript schreiben**, `otool`-Prüfung der gebündelten Abhängigkeiten (`otool -L` zeigt keine `/opt/homebrew`-Pfade mehr)
- [ ] **Step 2: DMG bauen** (Default-Modell laut Task 5), nach `/Applications` installieren, Abnahmetests fahren
- [ ] **Step 3: Commit** — `git add packaging README.md dist/ACCEPTANCE.md && git commit -m "feat: Bundling, DMG, Abnahmetests"` (dist/ ist gitignored; ACCEPTANCE.md nach docs/)
