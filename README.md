# BlenderMind

Ein kleines Sprachmodell (**Qwen3.5 4B**, ≤ 9 B, Apache 2.0) **lebt** als kleine Roboterfigur in einem fertig gestalteten Low-Poly-Städtchen (40 × 40 m, ummauerte Marktstadt, CC0-Map aus dem Netz). Es sieht die Welt durch seine eigene Kamera, entscheidet in Echtzeit selbst, was es tut (kein Spieler, kein Skript, keine Aufgaben), lernt Vorlieben, Abneigungen und kleine Vorhaben, erinnert sich für immer und redet über Chat mit dir. Du bist der **Beobachter** — eine zweite kleine Figur (Ritter, orange), mit der du in **First Person** (WASD + Maus) durch die Stadt läufst.

Ausgeliefert als **DMG mit macOS-App**: Doppelklick startet alles (Welt, Modell, Schleife) — die App beenden (⌘Q oder Fenster schließen) beendet alles wieder, es bleibt kein Prozess im Hintergrund.

## Benutzen

1. `BlenderMind-35-4b.dmg` öffnen, `BlenderMind.app` nach *Programme* ziehen.
2. App starten. Sie lädt das Modell (~5–30 s), startet die Welt und legt los — das Wesen lebt sofort weiter (wo es zuletzt war, mit seinen Erinnerungen und seinem Selbst).
3. **Du bist der Beobachter (First Person):**
   - `W A S D` — laufen (relativ zur Blickrichtung, Kollision mit Häusern, Mauer, Ständen, Brunnen),
   - **Maus bewegen** — umschauen (Cursor ist versteckt und vom Zeiger entkoppelt),
   - `Esc` — Maus frei für Buttons/Chat; **Klick ins 3D-Bild** holt den Maus-Blick zurück.
4. **Overlays** (ein-/ausklappbar über die Leiste unten):
   - **Bewusstsein** (links oben): POV-Bild des Wesens, Langeweile-Balken, Selbstbild, Eigenschaften, „Mag / Mag nicht", Interessen, Vorhaben, Tick;
   - **Chat** (rechts): mit dem Wesen reden — es antwortet bei seiner nächsten Entscheidung (2–6 s) und erinnert sich daran;
   - **Gedanken** (unten): was es dachte, sagte, sich merkte, getan hat;
   - **Leiste unten:** Start/Stopp · Pause/Weiter · Neu beginnen (archiviert das bisherige Leben als `mind_alt_<ts>/` und startet ein frisches Selbst) · Modell-Picker (wenn mehrere Modelle gebündelt sind) · Status, fps, s/Entscheidung.
5. Beenden: **⌘Q** oder Fenster schließen — das Wesen speichert noch (Zustand + letzte Reflexion + Handoff, typisch 12–20 s), dann werden Modell-Server und Blender mit beendet.

Alles, was das Wesen ist, liegt in `~/Library/Application Support/BlenderMind/`:
`mind/` (`self.json` Persönlichkeit, `memory.jsonl` Erinnerungen, `chat.jsonl` Gespräche, `world.json` Position/Bälle/Langeweile, `chat_in.jsonl` deine Chat-Eingänge) und `runs/<zeit>-leben/` (`log.jsonl`, `live.json`, `frames/tick_XXXX.png`, `current.png`, `observer.json`, `meta.json`, `server.log`, `blender.log`).

## Wie es funktioniert

```
App (SwiftUI + SceneKit) ── startet / überwacht / beendet ──┬─ llama-server (Kindprozess, Modell auf 127.0.0.1)
   │   First Person: WASD + Maus (SceneKit: city.usdz + char_robot.usdz)   └─ Blender -b (Kindprozess, agent/live.py)
   │                                                                    │  Echtzeit-Schleife, POV-Render (EEVEE),
   ├── liest 10 Hz live.json  ◄─────────────────────────────────────────┤  Entscheidung im Worker-Thread, Playback
   ├── liest log.jsonl / chat.jsonl / self.json / current.png           │
   └── schreibt observer.json (deine Position) + chat_in.jsonl + CONTROL┘  schreibt mind/* + live.json + log.jsonl
```

**Ein Tick (alle ~2–4 s, die Bewegung läuft dazwischen flüssig in Echtzeit):** POV-Bild rendern → **Context Manager** baut den Zustandstext (Selbst, **Handoff-Block „Dein Stand"**, **Unverlierbar-Erinnerungen**, Position/Blick, 5 Boden-Raycasts, **Im Blickfeld: Objekt (links/Mitte/rechts, Meter)**, Beobachter-Zeile, Langeweile, Erinnerungen, **Chatverlauf**, offene Chat-Nachricht, letzte Aktion, Notizbuch, Hinweis) → an llama-server → JSON-Aktion (`gehen`, `drehen`, `warten`, **`gehe_nach`** + `denken`, `sagen`, `merk`, `notiz`; Schema-erzwungen) → Aktion läuft als Echtzeit-Playback mit Kollision → Ergebnis + Erlebnis in `memory.jsonl` → alle 15 Ticks **Reflexion** (Selbstbild/Vorlieben/Vorhaben → `self.json`).

**Gedächtnis (v3):** **Context Handoff** alle 100 Ticks (+ beim Beenden): ein Text-Aufruf an das Modell fasst zusammen, was seit dem letzten Handoff passiert ist — `stand`, `ereignisse`, `entwicklungen`, `entscheidungen`, `aufgaben`, `fakten` → `handoff.json` + `handoffs/`; der neueste Handoff steht als „Dein Stand (Handoff von Tick N)" in jedem Zustandstext. **Remarkable Memory:** außergewöhnliche Erinnerungen (`remarkable_neu` je Handoff → `remarkable.jsonl`, max. 12, dedupliziert) werden passend zum Kontext als „Unverlierbar: …" geladen. **Memory Consolidation:** deterministisch alle 50 Ticks (Duplikate verschmelzen mit Zähler/`zuletzt`, alte unintuitive Erinnerungen ins `memory_archiv.jsonl`) plus LLM-Vorschläge im Handoff-Aufruf (`zusammenfassen` → `konsolidiert`, `veraltet` → entfernt, `beziehungen` → `beziehung`); Zuordnung über stabile Memory-IDs. **Kein Greifen/Ablegen** mehr — Bälle sind Beobachtungs-Objekte.

**Welt & Figuren (v4):** Die Umwelt ist das **fertige CC0-Städtchen** „Medieval MMO Starter Realm" (3dassets.dev, Starter-Scene): ummauerte Marktstadt mit 21 Häusern (Rathaus, Kirche, Taverne, Schmiede, Laden, Bank, Küche, Kaserne, Häuser, Hütte, Wachturm, Pfeilmacher), Stadttor, Mauer mit Türmen, Marktplatz mit Brunnen, 3 Marktständen, Tisch, Bänken, Laternen, Kisten, Fässern und Karren. Das Wesen ist die Kenney-Figur `character-robot` (1,25 m), der Beobachter `character-knight` (orange). `world/build_city.py` schneidet die Stadt aus der Szene, importiert die Figuren und exportiert `world/world.blend`, `world/city.usdz` (SceneKit), `world/char_robot.usdz` und `world/city.json` (Objekte, Blocker, Spawn, Bälle). Regeln: nur Bauteile ≥ 2,6 m blockieren (Kanten 0,35 m eingerückt), kleine Requisiten sind Durchlauf-Deko.

**Navigation:** Kleine Modelle können mehrstufige Wege nicht planen (sie drehen sich im Kreis). Deshalb gibt es die High-Level-Aktion **`gehe_nach`** mit `ziel` aus der Objektliste (`brunnen, taverne, rathaus, laden, bank, kirche, schmiede, kueche, kaserne, haus_gross, haus_mittel, haus_klein_1, haus_klein_2, huette, wachturm, pfeilmacher, tor, markt_1, markt_2, markt_3, tisch, sitzbank, kiste, fass, karre, amboss, red_ball, blue_ball`): der Loop berechnet einen **A\*-Pfad** auf dem 0,5-m-Raster (Kollision mit `blockers` aus city.json), läuft bis 9 m pro Schritt, dreht zum Ziel und das Playback folgt dem Pfad. Ankunftspunkte: 0,6 m vor der Objekt-Box (16 Richtungen, Blick zum Objekt) bzw. 0,55 m um einen Ball. Dazu deterministische Hinweise bei Dreh-Schleifen und Hindernis voraus.

**Langeweile** ist deterministisch (steigt pro Tick/Warten, sinkt bei neuer Zelle, neuem Objekt, Interaktion, Chat) und steht als Antriebs-Zeile im Zustandstext. Das Wesen „sieht" nur sein POV-Bild plus die Text-Sensoren (wie ein Körpergefühl) — Entfernungen stehen im Text, nicht im Bild.

Details: `docs/superpowers/specs/2026-12-24-v4-staedtchen-design.md` (v4: Figur & Map), `docs/superpowers/specs/2026-12-24-v3-kontext-design.md` (v3: Kontext/Gedächtnis), `docs/superpowers/specs/2026-12-24-leben-design.md` (v2-Spec inkl. Beobachter §9a), `docs/superpowers/specs/2026-12-24-blendermind-design.md` (v1-Spec), `docs/ACCEPTANCE.md` (Abnahme mit Messwerten).

## Modell & Tempo

Standard ist **Qwen3.5 4B** (Q4_K_M, 2,7 GB) — die stärkste 4B-Klasse Ende 2026 (MMMU/MMMU-Pro deutlich über Qwen3-VL bei gleicher Größe, starkes Deutsch). Gemessen mit echtem Prompt/Bild/Schema (`tools/speed_bench.py`, M4 Pro 24 GB, llama-server, 4-bit):

| Modell | p50 sauber (Basis-Prompt) | p50 sauber (schneller Prompt + Flags) | p50 im Lebens-Loop | Qualität (10-Tick-Probe) |
|---|---|---|---|---|
| Qwen3-VL 8B (alt) | 2,47 s | 1,70 s | 4,49 s | gut, langsam |
| **Qwen3.5 4B (Standard)** | 2,43 s | 1,35 s | **2,34 s** | gut: abwechslungsreich, sinnvolle Gedanken |
| Qwen3-VL 4B | 1,66 s | 1,23 s | 2,07 s | ok, etwas wiederholend |
| Qwen3.5 2B | 0,95 s | 0,60 s | 1,19 s | schwach: „greifen"-Schleifen |
| LFM3-VL 2B (Liquid AI) | 0,83 s | 0,67 s | 1,17 s | schwach: „greifen"-Schleifen |
| Gemma 4 E2B / E4B | 1,09 / 1,76 s | – | – | – |

Tempo-Hebel (alle eingebaut; im Städtchen-Lauf `runs/v4test`: p50 2,16 s, 17,8 m in 10 Ticks, 0 Kollisionen):
1. **Kurzer Output** — Systemprompt: „denken ≤ 10 Wörter, sagen/notiz/merk meist leer"; `max_tokens 140` (vorher 300); Output 95–150 → 65–75 Tokens.
2. **Kompakter Systemprompt** — 3000 → 2000 Zeichen (~750 → ~450 Tokens), Prompt gesamt 1550 → 1200 Tokens.
3. **llama-server-Flags** — `--reasoning off` (Qwen3.5/LFM3 denken sonst erst lange englisch), `-np 2` (Slot-Wechsel vermeiden → Prompt-Cache-Treffer), `--cache-reuse 256`.
4. **Kleineres Modell** — 4B statt 8B (~1,6×), 2B als „Turbo"-Build (`packaging/build_app.sh 35-2b`).

Weitere Option für später: MLX als Engine (Berichte: ~2–2,5× schneller als llama.cpp auf Apple Silicon bei Qwen3-VL-4B) — verlangt einen Python-MLX-Stack im Bundle. MTP-Speculative-Decoding für Qwen3.5-4B wurde getestet: kein Gewinn (2,33 s vs 2,43 s).

## Entwicklung

Voraussetzungen: Blender 5.3.1 (`/Applications`), llama.cpp (`llama-server`), Xcode + `xcodegen`, Modelle in `models/` (GGUF + mmproj, Qwen3-VL 4B/8B Instruct).

```bash
# Tests (ohne LLM)
python3 -m unittest tests.test_pure tests.test_brain tests.test_mind tests.test_live_pure tests.test_nav tests.test_context -v
python3 -m unittest tests.test_live_blender -v                    # Blender headless, Fake-Brain, 6 Tests
blender -b world/world.blend -P tests/test_blender.py             # Szene, Render, Kamera (6 Tests)

# Welt neu bauen (deterministisch, aus assets/city + assets/chars)
blender -b --python-exit-code 1 -P world/build_city.py            # → world.blend, city.usdz, char_robot.usdz, city.json

# Lauf im Terminal (headless, echter Server)
llama-server -m models/qwen35-4b-q4.gguf --mmproj models/qwen35-4b-mmproj.gguf --port 8099 -ngl 99 -c 8192 --no-warmup &
blender -b --python-exit-code 1 world/world.blend -P agent/live.py -- \
    --server http://127.0.0.1:8099 --mind-dir runs/mind_demo --run-dir runs/demo --model-label 35-4b --test-ticks 12

# Modell-Latenz messen (echter Prompt/Bild/Zustandstext, startet Server selbst)
python3 tools/speed_bench.py --state-from runs/life_t1/log.jsonl --tick 3 --runs 5 \
    --cand "qwen35-4b|models/qwen35-4b-q4.gguf|models/qwen35-4b-mmproj.gguf|--cache-reuse 256"
python3 tools/life_stats.py runs/<run-dir>                       # Kennzahlen + Autonomie-Fenster

# App bauen → BlenderMind.app (+ DMG, optional nach /Applications)
packaging/build_app.sh 35-4b --dmg --install      # weitere Modelle: 35-2b, lfm3-2b, 8b, 4b

# Abnahme der installierten App: 3× starten → erster Tick → quit → Prozess-Check
tools/acceptance_app.sh 75
```

### App im Entwicklungsmodus (ohne Bundle)

`BM_RESOURCES=~/Desktop/BlenderMind BM_LLAMA_SERVER=/opt/homebrew/bin/llama-server` setzen und die gebaute App aus `xcodebuild` starten — Blender fällt auf `/Applications/Blender.app` zurück, der Rest kommt aus dem Repo. `BM_SNAPSHOT=/tmp/shot.png` schreibt 12 s nach Start einen Snapshot der 3D-Ansicht (+ `.ui.png` des Fensters). `BM_NO_AUTOSTART=1` verhindert den Auto-Start.

## Aufbau

| Pfad | Zweck |
|---|---|
| `agent/worlddata.py` | lädt `world/city.json`: Objekte, Blocker, `World`-Zustand, `target_points`/`find_path`, `freilauf`, `describe_objects` (pure) |
| `agent/geometry.py` | Raycast, Kreis-Kollision, `five_rays` (pure) |
| `agent/act.py` | Aktionsausführung `gehen/drehen/gehe_nach/warten` (pure) + `CharState` |
| `agent/contextmem.py` | Kontext- & Gedächtnissystem: Handoff, Remarkable Memory, Konsolidierung, Chatverlauf, `build_memory_input` (pure) |
| `agent/mind.py` | Leben-Store: `self.json`, `memory.jsonl`, `world.json`, `chat.jsonl`, Langeweile, Retrieval, Reflektions-Merge |
| `agent/livecore.py` | `Playback` (Echtzeit-Bewegung), `tick_due`, `ChatGate` (pure) |
| `agent/observe.py` | `build_life_state_text` (pure), `visible_objects`, POV-Render (bpy) |
| `agent/brain.py` | JSON-Schema, Leben-Prompt, Reflektions-Prompt, Handoff-/Memory-Prompt (`memory_update`), Validierung, llama-server-Client |
| `agent/scene.py` | Zustand → Blender-Objekte (Roboter-Figur, Bälle, Beobachter-Figur an/aus) |
| `agent/live.py` | Lebens-Schleife (headless, wall clock): Playback, Worker-Thread, Chat, Reflexion, `live.json`, CONTROL, `observer.json` |
| `agent/log.py` | `log.jsonl`, `meta.json`, `frames/`, `current.png` |
| `world/build_city.py`, `world/world.blend`, `world/city.usdz`, `world/char_robot.usdz`, `world/city.json` | Städtchen bauen + Szene/Assets/Daten |
| `assets/city/`, `assets/chars/` | CC0-Map (3dassets.dev Starter-Scene) + Kenney-Mini-Charaktere (siehe `assets/README.md`) |
| `app/BlenderMind/Sources/` | `GameScene.swift` (Szene + Beobachter-First-Person), `Engine.swift` (Prozesse/Dateien), `ContentView.swift` (HUD), `BlenderMindApp.swift` |
| `packaging/build_app.sh` | Xcode-Build, Bundling (Blender, llama-server, Modell, agent/, world/), Signatur, DMG |
| `tools/` | `speed_bench.py` (Modell-Latenz), `life_stats.py` (Kennzahlen/Autonomie), `show_episode.py`, `inspect_tick.py`, `acceptance_app.sh` |
| `tests/` | pure Tests, `test_live_pure`, `test_nav`, `test_context`, `test_live_blender`, `test_blender` |
| `runs/`, `dist/`, `models/` | Lauf-Ergebnisse, Builds, Modellgewichte (gitignored) |

## Bekannte Grenzen

- **Entscheidungs-Tempo:** mit Qwen3.5 4B dauert eine Entscheidung ~1,5–3,5 s (Bild-Encoding + ~70 Output-Tokens, teils parallel zu Blender-Render ~180 ms und SceneKit); dazwischen läuft die Bewegung flüssig als Playback. 2B-Modelle sind ~2× schneller, folgen aber Text-Feedback schlechter.
- **Kleine Modelle sind begrenzt eigeninitiativ** (pendeln, wiederholen, laufen gegen Hindernisse): Hebel sind Langeweile-Zeile, Selbst/Vorhaben, Erinnerungen, `merk` und die Hinweis-Zeilen; die Abnahme prüft nur, dass das Verhalten vielfältig genug ist und Langeweile wirksam wird.
- **Beobachter:** kollidiert nur mit den Blockern der Stadt (Häuser, Mauer, Stände, Brunnen), nicht mit dem Wesen oder den Bällen. Das Wesen „sieht" ihn als kleine orange Figur und als Zeile im Zustandstext.
- **Maus-Blick** braucht ein fokussiertes App-Fenster; `Esc` gibt die Maus frei.
- **Gatekeeper:** Die App ist nur ad-hoc signiert. Auf diesem Mac (lokal gebaut) startet sie ohne Rückfrage; auf fremden Macs erscheint eine Gatekeeper-Warnung.
- **Kontext:** POV-Bild ~400 Tok + Zustand/Selbst/Erinnerungen ~450 Tok → passt in `-c 8192`; `merk` und Chat wachsen nur im Store, nicht im Kontext (Retrieval kappt auf 3 Erinnerungen + 2 Stichwort-Treffer).
- Modell weitergeben: Qwen3-VL Instruct (Apache 2.0), Blender (GPL) — Weitergabe mit Lizenztexten erlaubt.
