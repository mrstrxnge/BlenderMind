# BlenderMind

Ein kleiner Sprachmodell-Roboter (Qwen3-VL, ≤ 9 B) lebt in einer 3D-Welt in Blender: Er **sieht** die Welt durch seine eigene Kamera, **entscheidet** selbstständig per JSON-Aktion (kein Spieler, kein Skript) und **bewegt** sich frei im Hof — er kann Bälle greifen, auf den Tisch legen und Türen öffnen.

Ausgeliefert als **DMG mit macOS-App**: Doppelklick startet alles (Welt, Modell, Schleife) — die App beenden (⌘Q oder Fenster schließen) beendet alles wieder, es bleibt kein Prozess im Hintergrund.

## Benutzen

1. `BlenderMind-8b.dmg` öffnen, `BlenderMind.app` nach *Programme* ziehen.
2. App starten. Sie lädt zuerst das Modell („Modell lädt …", 5–30 s), startet dann die Hof-Welt und zeigt links das **Bild aus den Augen des Charakters**, rechts **was er denkt, sagt und tut** (Tick für Tick).
3. Aufgabe wählen (`Freilauf`, `Beschreiben`, `Roter Ball auf den Tisch`), optional Text ändern, Max-Ticks und Modell (8B/4B, wenn gebündelt) einstellen, **Start**.
4. **Weltansicht** öffnet ein normales Blender-Fenster mit dem Hof, falls du frei umherschauen willst (nur Zuschauen, steuert nichts).
5. Beenden: **⌘Q** oder Fenster schließen — der Modell-Server und Blender werden mit beendet.

Die App legt pro Lauf einen Ordner an:
`~/Library/Application Support/BlenderMind/runs/<zeit>-<aufgabe>/` mit `log.jsonl` (jede Entscheidung), `frames/` (POV-Bilder), `frames_god/` (Übersicht), `meta.json` (Erfolg, Ticks, Latenz).

## Wie es funktioniert

```
App (SwiftUI) ─ startet/überwacht/beendet ── llama-server (Kindprozess, Modell auf 127.0.0.1)
      │                └────────────────────── Blender -b (Kindprozess, agent/loop.py)
      │                                              │
      └── zeigt current.png + log.jsonl  ◄───────────┘  schreibt pro Tick Bild + Log
```

**Ein Tick (2–6 s):** POV rendern (448×336, EEVEE ≈ 0,07 s) → Zustandstext bauen (Position, Blick, 5 Boden-Raycasts, Greifreichweite, Notizbuch) → Bild + Text an llama-server → JSON-Aktion (`gehen`, `drehen`, `greifen`, `ablegen`, `oeffnen`, `warten`, Schema-erzwungen) → Kinematik 30 Hz mit Kollision → Log → Erfolgsprädikat prüfen. Erfolg bewertet immer die Welt, nie die Behauptung des Modells.

Details: `docs/superpowers/specs/2026-12-24-blendermind-design.md` (Spec), `docs/superpowers/plans/2026-12-24-blendermind-plan.md` (Plan), `docs/ACCEPTANCE.md` (Abnahme).

## Entwicklung

Voraussetzungen: Blender 5.3.1 (`/Applications`), llama.cpp (`llama-server`), Xcode + `xcodegen`, Modelle in `models/` (GGUF + mmproj, Qwen3-VL 4B/8B Instruct).

```bash
# Tests (ohne LLM)
python3 -m unittest tests.test_pure tests.test_brain -v          # Geometrie, Aktionen, Validierung
blender -b world/world.blend -P tests/test_blender.py             # Szene, Render
python3 -m unittest tests.test_loop_scripted -v                   # Scripted-Episoden in Blender

# Welt neu bauen (deterministisch)
blender -b --factory-startup -P world/build_world.py

# Einzelne Episode im Terminal
llama-server -m models/qwen3vl-8b-q4.gguf --mmproj models/qwen3vl-8b-mmproj.gguf --port 8099 -ngl 99 -c 8192 --no-warmup &
blender -b --python-exit-code 1 world/world.blend -P agent/loop.py -- --task-id ball_auf_tisch \
    --server http://127.0.0.1:8099 --model-label 8b --run-dir runs/demo --godview
python3 tools/show_episode.py runs/demo

# Benchmark (startet llama-server je Modell selbst)
python3 tools/benchmark.py --models 8b,4b --tasks freilauf,ball_auf_tisch,beschreiben --runs 3 --out runs/bench

# App bauen → .app (+ DMG, optional nach /Applications)
packaging/build_app.sh 8b --dmg --install
```

### App im Entwicklungsmodus (ohne Bundle)

`BM_RESOURCES=~/Desktop/BlenderMind BM_LLAMA_SERVER=/opt/homebrew/bin/llama-server` setzen und die gebaute App aus `xcodebuild` starten — Blender fällt auf `/Applications/Blender.app` zurück, der Rest kommt aus dem Repo.

## Aufbau

| Pfad | Zweck |
|---|---|
| `agent/worlddata.py` | Objekte, Kollider, `World`-Zustand, Erfolgsprädikate (pure) |
| `agent/geometry.py` | Raycast, Kreis-Kollision (pure) |
| `agent/act.py` | Aktionsausführung `gehen/drehen/greifen/ablegen/oeffnen/warten` (pure) |
| `agent/observe.py` | `build_state_text` (pure) + POV-Render (bpy) |
| `agent/brain.py` | JSON-Schema, Systemprompt, Validierung, llama-server-Client |
| `agent/scene.py` | Zustand → Blender-Objekte |
| `agent/loop.py` | Tick-Schleife, Watchdog, Episode |
| `agent/log.py` | Log, Meta, Frames, MP4 |
| `world/build_world.py` | erzeugt `world/world.blend` (Hof) |
| `app/BlenderMind/` | SwiftUI-Hülle (Engine, Start/Stopp, POV + Log) |
| `packaging/build_app.sh` | Xcode-Build, Bundling (Blender, llama-server, Modell), Signatur, DMG |
| `tools/benchmark.py`, `tools/show_episode.py` | Benchmark / Episoden anzeigen |
| `tests/` | pure Tests, Blender-Tests, Scripted-Loop-Tests |
| `runs/`, `dist/`, `models/` | Lauf-Ergebnisse, Builds, Modellgewichte (gitignored) |

## Bekannte Grenzen

- **Kein Echtzeit-Anspruch:** ein Tick dauert 2–6 s (Bild-Encoding + Denken + ~120 Tokens Ausgabe auf dem M4 Pro).
- **Kleine Modelle bleiben unzuverlässig** bei mehrstufigen Aufgaben: Anlaufen und Greifen klappt, das Zielgedächtnis („wo stand der Tisch?") und das Wiederfinden sind die Schwachstellen — genau dafür gibt es Zustandstext (Abstände, Greifreichweite) und Hinweise (Hindernis / Wiederholung).
- **Gatekeeper:** Die App ist nur ad-hoc signiert. Auf diesem Mac (lokal gebaut) startet sie ohne Rückfrage; auf fremden Macs erscheint eine Gatekeeper-Warnung.
- **MP4s** entstehen nur dort, wo `ffmpeg` installiert ist (Entwicklungs-Mac). Die App selbst braucht kein ffmpeg.
- Modell weitergeben: Qwen3-VL Instruct (Apache 2.0), Blender (GPL) — Weitergabe mit Lizenztexten erlaubt.
