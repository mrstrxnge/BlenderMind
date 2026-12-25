# BlenderMind

**Neuer Entwicklungsmodus:** [Foundation](docs/FOUNDATION.md) verbindet eine kleine native macOS-App mit Blender und einem lokalen Vision-LLM. Start zum Testen: `bash tools/run_foundation_mac.sh --fixture --mock`. Der umfangreichere bestehende Lebensmodus unten bleibt verfügbar.

Ein kleines Sprachmodell (**Qwen3.5 4B**, multimodal, lokal über llama.cpp) **lebt** als 1,75-m-Figur in einer 3D-Welt und entscheidet selbst: es sieht nur sein eigenes Kamerabild (POV), läuft mit relativen Zügen (`gehen`, `drehen`, `warten`), hat Bedürfnisse (Müdigkeit, Neugier, Gesellschaft, Ruhe), ein Langzeitgedächtnis mit Context-Handoffs und redet per Chat mit dir. **Nichts ist hartcodiert** — keine Objektlisten, keine Ziele, keine Hobbys, keine Bälle. Du bist der **Beobachter**: eine zweite Figur in First Person (WASD + Maus).

Ausgeliefert als **macOS-App + DMG** (SwiftUI + SceneKit; Blender 5.3 + llama-server laufen als Kindprozesse und werden beim Beenden sauber mitgestoppt).

## Features

- **Startmenü „Karte wählen"**: mitgeliefert ist **Creek Village** (Dorf am Bach aus einem Asset-Pack, Z-Höhe ×0,6, ohne Gras/Kleinkram, Bach als einfache Fläche); eigene Karten liegen als Ordner in `~/Library/Application Support/BlenderMind/maps/<Name>/`.
- **Live-Bearbeitung**: `source.blend` der Karte in Blender ändern und speichern → die App baut Physik + Anzeige automatisch neu und lädt die Szene **sofort** neu (Hot-Reload, ~3 s). Kein manuelles Konvertieren.
- **Blender-Live-Ansicht**: `live.blend` zeigt KI und Beobachter in Originalgröße; ein Script (`world/blender_live_view.py`, Timer in der GUI) bewegt beide live mit (10 Hz über `live_view.json`) und eine Kamera folgt der KI.
- **Pino-Prinzip**: Bedürfnisse/Angebote ohne Modell, 1–3 Züge pro Aufruf (`plan`), Autopilot ohne Modellaufruf, DELTA-Kontext (nur Geändertes wird gesendet), CLASSIFY (fast/quality), EXPLORE (Repetitions-Wächter), ADAPT (Herzschlag).
- **Gedächtnis**: Context-Handoff alle 100 Ticks, Remarkable Memory, Memory Consolidation, Chat-Verlauf; alles in `mind/` (JSON/JSONL).
- **Chat**: das Wesen antwortet inhaltlich auf deine Nachrichten (Floskel-/Wiederholungsfilter, „AUFGABE JETZT"-Hinweis im Zustand).
- **Physik**: aus der Map per Raycast berechnet (0,5-m-Raster, Höhenkarte, Blocker). Überhänge (Baumkronen, Dachtraufen) blockieren nicht; Objekte 0,45–1,35 m blockieren, flache (≤0,45 m) sind steigbar.
- **Render on Demand**: SceneKit zeichnet nur bei Bewegung → GPU bleibt frei fürs Modell (~120 fps, gemessen).

## Schnellstart (App)

1. `dist/BlenderMind-35-4b.dmg` öffnen, App nach *Programme* ziehen.
2. App starten → **Karte wählen** (Creek Village oder eigene Karte).
3. Bewegen: `W A S D`, Maus = umschauen (`Esc` gibt den Cursor frei, Klick ins Bild holt den Maus-Blick zurück). Overlays: Bewusstsein/POV links, Chat rechts, Gedanken unten.
4. Beenden: ⌘Q — das Wesen speichert Zustand/Reflexion/Handoff, dann enden llama-server und Blender mit.

Daten: `~/Library/Application Support/BlenderMind/` — `mind/` (Persönlichkeit, Erinnerungen, Chat), `runs/<ts>-leben/` (Ticks, POV-Bilder, Logs), `maps/<Name>/` (Kartenpakete), `active_map.txt`, `live_view.json`.

## Eigene Karte / Karte bearbeiten

Paketordner `maps/<Name>/` braucht:

| Datei | Zweck |
|---|---|
| `source.blend` | **bearbeitbare Map** (in Blender öffnen, ändern, speichern) |
| `world.blend` | Welt für die KI (Blender headless, POV) — wird automatisch gebaut |
| `city.json` | Physik: `name`, `bounds`, `ground_z`, `heightmap`, `spawn`, `blockers` |
| `city.usdz` | Spiel-Ansicht (SceneKit, Y-up) |
| `char_robot.usdz` | KI-Figur (1,75 m) |
| `live.blend` | Live-Ansicht in Blender (beide Figuren, `live_camera`) |

Neu bauen (nach `source.blend`-Änderung): automatisch beim App-Start bzw. beim Speichern während die App läuft, oder manuell:

```bash
tools/rebuild_map.sh "$HOME/Library/Application Support/BlenderMind/maps/Map_200x200"
```

Quell-Formate: Blender `.blend` (Z-up, Meter; Boden = größtes Mesh, Name darf `ground/terrain/map/floor` enthalten) und optional `.glb` (glTF 2.0, Y-up) für die Anzeige — siehe `world/convert_glb.py`. Für Creek: `world/build_creek.py` (Terrain-/Whitelist-Namen, Spawn, Z-Skalierung 0,6, Gras/Details entfernt, Bach als einfache Fläche).

## Architektur

```
App (SwiftUI + SceneKit) ── startet / überwacht / beendet ──┬─ llama-server (Kindprozess, 127.0.0.1)
   │  First Person WASD+Maus, Hot-Reload, Kartenmenü         └─ Blender -b (agent/live.py, EEVEE-POV 448×336)
   ├── liest 10 Hz live.json / 0,5 Hz UI-Dateien  ◄────────────── schreibt mind/*, live.json, log.jsonl
   ├── schreibt observer.json, chat_in.jsonl, CONTROL, live_view.json
   └── SceneKit rendert worldDir/city.usdz + char_robot.usdz
```

Ein Tick: POV rendern → Zustandstext bauen (Selbst, Handoff, Unverlierbar, Bedürfnisse/Angebot, Physik-Abstände, Chat, Hinweise) → JSON-Aktion vom Modell (Schema-erzwungen) → Playback in Echtzeit → Erlebnis ins Gedächtnis.

```
agent/       KI-Schleife & Logik (live.py, brain.py, act.py, pino.py, mind.py, contextmem.py, observe.py, worlddata.py, livecore.py, scene.py, log.py)
app/         SwiftUI-App (Engine.swift, GameScene.swift, ContentView.swift, BlenderMindApp.swift, project.yml)
world/       Map-Builder & Daten: build_creek.py, build_flatmap.py, convert_glb.py, blender_live_view.py, world.blend, city.json, city.usdz
packaging/   build_app.sh (Xcode-Build, Signierung, DMG, /Applications)
tools/       acceptance_app.sh, rebuild_map.sh, life_stats.py, speed_bench.py
tests/       pure, nav, brain, mind, context, pino, live_pure, blender, live_blender
docs/        Specs, ACCEPTANCE.md, HANDOFF.md, BESCHREIBUNG.md
assets/      chars/ (Worker, Ritter), forest/, dungeon/, creek/ (Creek Village Quellen + Lizenzen)
```

## Bauen & Testen

```bash
export DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer
(cd app && xcodegen generate)                  # XcodeGen 2.49
bash packaging/build_app.sh 35-4b --dmg --install

python3 -m unittest tests.test_pure tests.test_nav tests.test_brain tests.test_mind \
  tests.test_context tests.test_pino tests.test_live_pure                      # 88 Tests
blender -b world/world.blend -P tests/test_blender.py                          # 6 Szene-Tests
python3 -m unittest tests.test_live_blender                                    # 7 Live-Tests (Fake-Modell)
bash tools/acceptance_app.sh 75                                                # 3× Start/Tick/Quit, FAILS=0
```

Test-Haken der App (Umgebungsvariablen): `BM_SKIP_MENU=1` (ohne Startmenü starten), `BM_NO_FOREGROUND=1` (nicht in den Vordergrund holen), `BM_NO_AUTOSTART=1`, `BM_SNAPSHOT=<pfad>` (3D+UI-Snapshot nach 12 s), `BM_FORCE_PLAY=1`/`BM_FPS_FILE=<pfad>` (fps-Messung), `BM_AA=4x|2x|none`, `BM_SHADOW=1`, `BM_RELOAD_LOG=<pfad>` (Hot-Reload-Log).

## Abhängigkeiten & Lizenzen

- **Modelle**: Qwen3.5 4B (Q4_K_M + mmproj, Apache 2.0) — nicht im Repo (`models/`), siehe `models/manifest.json`.
- **Blender** 5.3 (GPL, in der App gebündelt), **llama.cpp** `llama-server` (MIT).
- **Assets**: Kenney Mini Characters, Quaternius Worker (CC0); Creek Village (JadeRealms Commercial-1.0 — Nutzung im Werk erlaubt, kein Roh-Weiterverkauf, siehe `assets/creek/`). Eine einfache Test-Ebene (`Map_200x200.blend`) liegt nur im Kartenpaket, nicht im Repo.
- **Code**: eigenes Projekt (SwiftUI-App, Python-Agent), keine externen Skripte/Addons.

## Bekannte Grenzen

- Entscheidung mit Qwen3.5 4B dauert ~1,5–3,5 s; dazwischen läuft die Bewegung als Echtzeit-Playback.
- Kleine Modelle sind begrenzt eigeninitiativ (pendeln, wiederholen) — Hebel: Langeweile, Selbst/Vorhaben, Erinnerungen, Hinweise.
- Beobachter kollidiert mit den Blockern der Karte, nicht mit dem Wesen.
- Maus-Blick braucht ein fokussiertes App-Fenster; `Esc` gibt die Maus frei.
- Gatekeeper: App ist nur ad-hoc signiert; auf fremden Macs erscheint eine Warnung.
- Blender hat keine eingebaute Live-Sync-Funktion zu fremden Apps — die Live-Ansicht ist ein kleines Script + JSON-Datei.

## Dokumentation

- `docs/HANDOFF.md` — chronologischer Projektstand (v1 → v6.8) mit Messwerten
- `docs/ACCEPTANCE.md` — Abnahme je Version
- `docs/BESCHREIBUNG.md` — Beschreibung der Entwicklung
- `docs/superpowers/specs/` — Designs (v1 Leben, v3 Kontext/Gedächtnis, v4 Stadt, v5 Pino, v6 Creek)
