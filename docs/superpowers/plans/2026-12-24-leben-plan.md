> Historical design. Use the current [A–Z scope](../../VISION_I_Z.md) for implementation decisions. [Current documentation](../../README.md) · [Open work](../../TODO.md)

# BlenderMind v2 „Leben" Implementation Plan

> **For agentic workers:** REQUIRED SUB-SKILL: Use superpowers:executing-plans. Steps use checkbox (`- [ ]`) syntax.

**Goal:** Das Wesen lebt ohne Aufgaben im Hof (Langeweile, Selbst, Gedächtnis, Chat, Endlosbetrieb, Neustart-Wiederherstellung); der Beobachter sieht die Welt in einem SceneKit-Game-Fenster der App, Blender läuft headless.

**Architecture:** Blender headless (`agent/live.py`): wall-clock-Schleife ~30 Hz, `Playback` spielt Aktionen in Echtzeit, Worker-Thread für `Brain.decide`, schreibt `live.json` (10 Hz), liest `CONTROL`/`chat_in.jsonl`; `mind.py` hält `self.json`, `memory.jsonl`, `world.json`, `chat.jsonl`. App (SwiftUI): SCNView-Szene aus `world/layout.json` (Export aus `agent/layout.py`), HUD (Selbst, Langeweile, Chat, Denk-Zeile), Pause/Stopp über `CONTROL`, Server-Watchdog.

**Tech Stack:** Blender 5.3.1 (bpy), Python 3.13 stdlib, llama.cpp 1.2.0, Qwen3-VL GGUF, SwiftUI + SceneKit, XcodeGen/xcodebuild, hdiutil.

**Spec:** `docs/superpowers/specs/2026-12-24-leben-design.md` (Fassung 2)

## Global Constraints

- Keine externen Python-Pakete; `bpy` nur in Funktionen importieren (pure Module mit System-Python testbar).
- Koordinaten: x ost, y nord, yaw 0 = +y, Richtung (sin yaw, cos yaw). Hof 24×24, Wände bei ±12, Char-Radius 0.3, EYE 1.6, SPEED 1.2, 30 Hz, `REACH` 1.0, `TABLE_TOP`.
- Mind-Pfad: `--mind-dir` (Default `~/Library/Application Support/BlenderMind/mind`); Dateien: `self.json`, `memory.jsonl`, `world.json`, `chat.jsonl`, `chat_in.jsonl`.
- Schema v2: v1-Felder + `merk` (string, required, `""` erlaubt, ≤ 200).
- Langeweile: Start 20; +2/Tick (+1 wenn `warten`); −12 neue Zelle, −15 je neu gesehenes Objekt (`SIGHT_OBJECTS`), −20 Interaktion ok, −25 Chat-Nachricht; clamp 0..100; ≥ 70 Zeile „es wird Zeit für etwas Neues", ≥ 90 zusätzlich Hinweis.
- Reflexion alle 15 Ticks und bei `stop`; Caps: mag/mag_nicht ≤ 6, interessen ≤ 3, vorhaben ≤ 2, eigenschaften ≤ 5 (Saat bleibt), selbstbild ≤ 200, zusammenfassung ≤ 400.
- App-Bundle-ID `com.mrstrxnge.blendermind`, macOS 14+, ad-hoc, SceneKit ohne Zusatzabhängigkeit.
- SceneKit-Abbildung: Blender (x,y,z) → SCN (x, z, −y); Blick `eulerAngles.y = −radians(yaw)`; Tür offen = +90° um y (SceneKit) um Scharnier x = −0.6; getragener Ball = 0.35 m voraus, Höhe 0.95.

## Review Focus

- `control`-Datei mit unbekanntem/kaputtem Inhalt oder halb geschrieben → Schleife überlebt, behandelt es als „nichts".
- `chat_in.jsonl` mit Leerzeilen/kaputter JSON-Zeile → wird übersprungen, andere Zeilen zählen.
- LLM-Fehler (Server weg) mitten im Lauf → Tick als `warten` verbucht, 5 s Pause, kein Absturz, `/health`-Warten bis 20 s.
- `world.json` halb geschrieben (harter Kill) → Neustart fällt auf Saat/letzten gültigen Stand zurück, startet (kein Crash).
- `merge_reflection` mit Müll (Wortlisten, Duplikate, > 200-Zeichen-Selbstbild, `null`) → vernünftig gekappt, Saat-Eigenschaften unangetastet.
- Pause mitten in laufender Aktion → nach `resume` läuft die Aktion um die Pausendauer verschoben weiter (kein Sprung).

---

### Task 1: `agent/mind.py` + `tests/test_mind.py`

**Files:** Create `agent/mind.py`, `tests/test_mind.py`

**Interfaces (pure):**
- `SEED: dict` (`eigenschaften` = `saat` = `["neugierig","vorsichtig","gesellig"]`, `mag`/`mag_nicht`/`interessen`/`vorhaben`/`seen` leer, `selbstbild` Satz).
- `SIGHT_OBJECTS = ("red_ball","blue_ball","table","crate_1","crate_2","tree","door")`.
- `update_boredom(b, waited=False, new_objects=0, new_cell=False, interacted=False, chat=0) -> float` (rundet auf 1 Dezimale, clamp 0..100).
- `boredom_text(b) -> str` („Langeweile: 62/100 — …"), `boredom_hint(b) -> str|None` (ab 90).
- `MindStore(mind_dir)`:
  - Attributes: `self_data: dict`, `memory: list[dict]`, `world: dict|None`, `chat: list[dict]`, `boredom: float`.
  - `load()` (im `__init__`), `save_self()`, `save_world(d: dict)`, `add_memory(art, text, tick, ort=None, wichtig=False)`, `add_chat(von, text)` (→ chat.jsonl + memory bei gespraech, vom Aufrufer), `read_chat_in() -> list[str]` (liest neue Zeilen ab Offset), `note_seen(names) -> list[str]` (neu hinzugefügte), `retrieve(keywords: list[str], k=2) -> list[dict]` (letzte 3 art≠gespraech + k ältere mit Token-Überlappung), `recent_memory(n=3)`, `merge_reflection(res: dict, tick) -> dict` (Rückgabe: was sich geändert hat), `format_self_lines() -> list[str]` (2 Zeilen), `format_memory_line(entry, tick) -> str` (`[vor 3 Ticks] …`), `archive_and_reset()` (`mind/` → `mind_alt_<ts>/`, Saat neu), `keywords(text) -> list[str]` (lowercase Wörter ≥ 4 Zeichen).
- `load_mind(mind_dir)` / seed wenn leer.

- [ ] Step 1: `tests/test_mind.py` schreiben: Boredom-Rechenfälle (`test_boredom_climb_and_drops`, `test_boredom_clamps`, `test_boredom_text_thresholds`), MindStore (`test_memory_and_retrieve`, `test_seen`, `test_merge_reflection_caps`, `test_merge_seed_traits_kept`, `test_merge_ignores_empty`, `test_save_load_roundtrip`, `test_archive_and_reset`, `test_chat_in_offset`, `test_format_lines`).
- [ ] Step 2: `python3 -m unittest tests.test_mind` → FAIL (kein Modul)
- [ ] Step 3: `agent/mind.py` implementieren
- [ ] Step 4: PASS
- [ ] Step 5: Commit

### Task 2: `agent/livecore.py` (Playback + Fälligkeit + Chat-Gate) + `tests/test_live_pure.py`

**Files:** Create `agent/livecore.py`, `tests/test_live_pure.py`

**Interfaces:**
- `class Playback(state: CharState, world: World)`: `start(action: dict, now: float) -> dict` (führt `act.apply_action` aus, merkt Start = vorherige Position/Blick, Ende = neue, Dauer = `dauer_s` bei gehen/drehen sonst 0), `display(now) -> tuple[float,float,float]`, `done(now) -> bool`, `shift(dt)` (für Pause: verschiebt t0/end), `busy` (bool).
- `tick_due(now, playback_done, inflight, last_tick_start, min_tick_s, paused, forced=False) -> bool`.
- `class ChatGate`: `receive(texts: list[str], mind, tick) -> None`, `pending: list[str]`, `force: bool`, `state_lines() -> list[str]` (`Beobachter sagt: „…"` max 3), `answer_with(sagen: str, tick, mind) -> bool` (wenn pending und sagen nicht leer: `mind.add_chat("wesen", sagen)` + `add_memory("gespraech", …)`, leert pending, force False).

- [ ] Step 1: Tests schreiben (`test_playback_interpolates`, `test_playback_done_at_end`, `test_playback_turn_interpolates_yaw`, `test_playback_shift_on_pause`, `test_tick_due_rules`, `test_chat_gate_flow`, `test_chat_gate_no_sagen_keeps_pending`)
- [ ] Step 2: FAIL
- [ ] Step 3: implementieren
- [ ] Step 4: PASS + Commit

### Task 3: `agent/layout.py` als gemeinsame Quelle + Export + build_world-Umbau + Tests

**Files:** Create `agent/layout.py`, `tools/export_layout.py`, `tests/test_layout.py`; Modify `world/build_world.py` (nutzt `layout.primitives()`), `world/world.blend` neu erzeugen, `tests/test_blender.py` (Namen ggf. anpassen)

**Interfaces:**
- `layout.primitives() -> list[dict]`: `{"kind":"box|sphere|cylinder","name":str,"center":[x,y,z],"size":[…]|"radius":r,"color":[r,g,b]}` — Boden, Weg, 4 Wände + Sturz + Kammerwände, Tisch (`table` Platte + `table_leg_1..4`), `crate_1/2`, `tree_trunk/tree_crown/tree_crown2`, `red_ball/blue_ball`, `door`, `door_knob`, Charakter-Teile (`char_body/char_head/char_eye_l/char_eye_r` in **lokalen** Koordinaten relativ `char_root`).
- `layout.dynamic() -> dict`: `{"balls":["red_ball","blue_ball"],"char":{"pos":[-1.5…], "radius":0.26,…}, "door":{"hinge":[-0.6,-12,1.1],"size":[1.2,0.06,2.2],"color":[…]},"camera":{"pos":[0,0,1.6],"pitch_deg":-8,"lens_mm":14,"sensor":36}}`.
- `export_layout.write(path)` → `{"primitives": […], "dynamic": {…}}`.
- `tools/export_layout.py` schreibt `world/layout.json`.
- `world/build_world.py`: baut Szene aus `layout.primitives()` (Objekte mit denselben Namen, Kameras/Licht wie v1 ergänzt), speichert `world/world.blend`.

- [ ] Step 1: `tests/test_layout.py` (blob existiert, JSON == `layout.primitives/dynamic`, enthält alle SIGHT_OBJECTS + Wände + Boden, keine fehlenden Farben) und Blender-Test erweitern (`table`, `door` usw. vorhanden)
- [ ] Step 2: FAIL → implementieren → `python3 tools/export_layout.py` + `blender -b --factory-startup -P world/build_world.py` → alle Tests PASS
- [ ] Step 3: Commit

### Task 4: `brain.py` v2 + `observe.py` Leben-Zustandstext

**Files:** Modify `agent/brain.py`, `agent/observe.py`, `tests/test_brain.py`, `tests/test_pure.py`

**Interfaces:**
- `ACTION_SCHEMA` v2 (+`merk`), `validate_action` (merk default `""`, kürzt 200), `LIFE_SYSTEM_PROMPT` (ersetzt `SYSTEM_PROMPT`), `REFLECTION_SCHEMA`, `Brain.reflect(summary_text: str) -> dict` (Text-only, `temperature 0.3`, `max_tokens 400`, Schema strict), `Brain.decide` unverändert in der Signatur.
- `observe.build_life_state_text(state, world, tick, self_lines, boredom_text, memory_lines, chat_lines, last_result, recent, notebook, hint="") -> str`:
  - Zeile 1: „Du lebst im Hof. Niemand gibt dir Aufgaben — du entscheidest, was du tust."
  - dann self_lines, `Tick … · Position … · Blick …`, Abstände (mit Grad), Achtung-Hindernis, In Greifreichweite, `boredom_text`, pro Erinnerung eine Zeile (`Erinnerung: …`), chat_lines, Letzte Aktion / Davor / Getragen · Notizbuch, hint.
  - entfernt: `build_state_text`, `goal_objects_line`, `TASK_KEYWORDS`.
- Tests: `test_validate_merk_default_and_truncation`, `test_schema_has_merk_required`, `test_life_prompt_mentions_role_objects_chat`, `test_reflection_schema_keys`; `test_pure`: Zustandstext-Tests auf `build_life_state_text` umschreiben (Position, Blick, Selbst, Langeweile, Erinnerung, Beobachter-Zeile, Hint, Greifreichweite, Hindernis-Warnung), goal_objects_line-Test entfernen.

- [ ] Step 1: Tests anpassen/neu schreiben → FAIL
- [ ] Step 2: implementieren → PASS
- [ ] Step 3: Commit

### Task 5: `agent/live.py` + `tests/test_live_blender.py`; Altlasten entfernen

**Files:** Create `agent/live.py`, `tests/test_live_blender.py`; Delete `agent/loop.py`, `tasks.json`, `tests/test_loop_scripted.py`, `tools/benchmark.py`, `tools/run_episode.sh`

**Interfaces:**
- CLI: `blender -b world/world.blend -P agent/live.py -- --server URL --mind-dir DIR --run-dir DIR [--model-label 8b] [--fake-brain FILE] [--test-ticks N] [--min-tick-s 1.0] [--reflect-every 15]`.
- `--fake-brain FILE`: `{"actions":[…], "reflection":{…}}` — Antworten ohne LLM (Index = Tick-1, danach `warten`); Reflection liefert `reflection`-Objekt.
- Schleife: `Playback`-Echtzeit (30 Hz sleep), `live.json` alle 0.1 s (Felder nach Spec §3), CONTROL (pause/resume/stop), chat_in lesen, Tick-Fälligkeit (`tick_due`), Worker-Thread `decide` (Queue), Ergebnis → validate → Playback.start → Log/Memory/Auto-Erlebnisse (`erlebnis`: „… gegriffen.", „… abgelegt.", „Tür geöffnet.", „Neue Ecke bei (x=…, y=…) entdeckt."), `seen` (−15 je neu), Boredom (mind.update_boredom), ChatGate.answer_with, Reflexion (Thread; Ergebnis → merge_reflection + memory `reflexion`), `world.json` bei Tick-Ende + alle 0.25 s, `log.jsonl` je Tick (v1-Felder + `boredom`, `neue_zelle`, `neues_objekt`, `chat_antwort`, `merk`, `warnings`, `render_ms`, `state_text`, `action`, `result`), `live_log.jsonl` (`{"evt":"cadence","hz":…}` 1×/s, `{"evt":"tick","tick":…,"render_ms":…,"decide_s":…,"loop_gap_ms":…}`), `meta.json` am Ende (`ticks`, `dauer_s`, `error`, `gestoppt`).
- LLM-Fehler: Tick als `warten` geloggt (`llm_fehler: …`), 5 s Pause.
- Tests (`tests/test_live_blender.py`, subprocess Blender headless, Fake-Brain): `test_live_4_ticks_writes_mind_and_logs` (Kette: gehen → greifen → merk → warten; prüft Exit 0, 4 Logzeilen, `world.json` tick 4, `memory.jsonl` erlebnis+erkenntnis, Frames 4, `live.json` da, `meta.json`), `test_restart_continues` (zweiter Lauf: Tick 5, gespeicherte Position, `Erinnerung:` im state_text), `test_chat_message_reaches_state_and_answer` (`chat_in.jsonl` vorab: erste `state_text` enthält „Beobachter sagt", Antwort in `chat.jsonl` + `memory.jsonl`), `test_stop_saves_state` (CONTROL `stop` nach 1 Tick; Exit 0, `meta.gestoppt`).

- [ ] Step 1: Tests schreiben → FAIL
- [ ] Step 2: `agent/live.py` implementieren; Altlasten löschen; Tests → PASS
- [ ] Step 3: Echter Lauf mit 8B (`llama-server`), ~12 Ticks, Logs lesen; Prompt/Stellschrauben nur wenn nötig (Ruling notieren); Neustart + `Beobachter sagt` real prüfen
- [ ] Step 4: Commit

### Task 6: App-Umbau (SceneKit-Game-Fenster + HUD + Chat + Pause + Watchdog)

**Files:** Create `app/BlenderMind/Sources/GameScene.swift`; Rewrite `Engine.swift`, `ContentView.swift`; Modify `BlenderMindApp.swift` (Fenster minWidth/Height, Titel); `project.yml` ggf. Framework SceneKit (automatisch)

**Interfaces:**
- `GameScene` (`SceneController`): `load(layoutURL)` → baut `SCNScene` (Nodes per Name in `node(named:)`), `apply(live: LiveState)`, `fps` (via `SCNSceneRendererDelegate` Zähler).
- `Engine`: `start()`, `stop()` (CONTROL `stop` + 8 s + terminate), `setPaused(Bool)` (CONTROL pause/resume), `sendChat(String)` (append `chat_in.jsonl`), `newLife()` (stop + `mind`→`mind_alt_<ts>` + start), `openWorldView` entfällt; pollt `live.json` (10 Hz → `GameScene.apply`), `log.jsonl` (Denk-Zeilen, wie v1), `chat.jsonl` (Chat-Panel, inkrementell), `self.json` + `world.json` (Selbst-Panel, Boredom, 1 Hz), `meta.json` (Ende), `server`-Watchdog (restart bis 3×, 2 s).
- Kommandos an Blender nur per Dateien; App kennt `mind-dir` und `run-dir`.
- `ContentView`: ZStack: `GameView(NSViewRepresentable SCNView, allowsCameraControl=true)` + Overlays: Selbst-Panel (oben links, einklappbar, POV-Bild 120 px, Boredom-Balken, Eigenschaften/Mag/Mag nicht/Interessen/Vorhaben/Selbstbild), letzte Denk-Zeile (unten links), Chat-Panel (rechts, einklappbar: Verlauf + TextField + Senden), Leiste unten: Start/Stopp · Pause/Weiter · Neu beginnen (Alert) · Modell-Picker · Status (Tick, Latenz, fps).

- [ ] Step 1: `GameScene.swift` schreiben, `Engine.swift`/`ContentView.swift` umbauen, `xcodebuild` (DEVELOPER_DIR) → BUILD SUCCEEDED
- [ ] Step 2: Dev-Lauf mit `BM_RESOURCES=~/Desktop/BlenderMind BM_LLAMA_SERVER=/opt/homebrew/bin/llama-server`: App startet, Game-Fenster zeigt Hof (Screenshot prüfen), Charakter bewegt sich, Chat senden → Antwort, Pause/Weiter, Stopp → keine Prozesse übrig
- [ ] Step 3: Commit

### Task 7: Bundling, DMG, Abnahme v2, Doku

**Files:** Modify `packaging/build_app.sh` (layout.json statt tasks.json), `README.md`, `tools/acceptance_app.sh` (Leben-Modus), Create `docs/ACCEPTANCE.md`

**Interfaces:** `build_app.sh 8b --dmg --install`; `tools/acceptance_app.sh` prüft: Start → erster Tick ≤ 60 s, `live.json`-Alter ≤ 0,3 s, quit → Prozesse leer (3×). Abnahme v2 §10 (1–9) in `docs/ACCEPTANCE.md` mit Messwerten.

- [ ] Step 1: Skripte/Doku anpassen; App bauen + installieren; Abnahme fahren (Autonomie 20 Ticks, Chat, Neustart-Wiederherstellung, 60 Ticks, ⌘Q×3, DMG)
- [ ] Step 2: `docs/ACCEPTANCE.md` schreiben; Commit; kurzer Abschlussbericht
