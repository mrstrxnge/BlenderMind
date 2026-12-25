> Historical design. Use the current [A–Z scope](../../VISION_I_Z.md) for implementation decisions. [Current documentation](../../README.md) · [Open work](../../TODO.md)

# BlenderMind — Design-Spec

Datum: 2026-12-24 · Status: zur Prüfung · Umfang: Spielwiese (v1)

## 1. Ziel

Ein kleiner Sprachmodell-Roboter (≤ 9 B Parameter) lebt als Charakter in einer kleinen 3D-Welt in Blender. Er **sieht** die Welt über seine eigene Kamera, **entscheidet** selbstständig (kein Spieler, kein Skript) und **bewegt** sich frei im Raum und interagiert mit Objekten.

Ausgeliefert wird das als **DMG mit einer macOS-App**: Doppelklick startet Welt, Modell und Schleife — die App beenden (⌘Q / Fenster schließen) beendet alles, es bleibt nichts im Hintergrund zurück.

**Erfolg heißt:** Der Charakter erfüllt gestellte Aufgaben (herumlaufen, beschreiben, roten Ball auf den Tisch legen) nachweislich durch eigenes Sehen und Entscheiden — bewertet an der echten Welt, nicht an dem, was das Modell behauptet.

## 2. Nicht-Ziele (v1)

- Kein Produkt, kein Vertrieb, keine Developer-ID/Notarization (ad-hoc signiert, läuft lokal auf diesem Mac).
- Kein Echtzeit-Anspruch: ~1 Entscheidung alle 2–6 s, dazwischen bewegt sich der Charakter.
- Kein Fine-Tuning, kein RL, keine Spracheingabe/Sprachausgabe.
- Kein Unreal, kein Godot, keine Physik-Engine — handrollte Kinematik reicht für die kleine Welt.
- Kein Netzwerk zur Laufzeit: Modell liegt lokal bei.

## 3. Architektur

```
┌─────────────────────── BlenderMind.app (SwiftUI) ───────────────────────┐
│  startet, überwacht, beendet beide Kindprozesse · zeigt POV + Gedanken  │
│                                                                          │
│   ┌──────────── llama-server (Kindprozess, 127.0.0.1:<freier Port>) ───┐│
│   │  Qwen3-VL-… GGUF + mmproj  →  /v1/chat/completions (JSON-Schema)   ││
│   └───────────────▲──────────────────────────────────────────────────┘│
│                   │ HTTP: Bild (PNG, base64) + Zustandstext → Aktions-JSON
│   ┌───────────────┴── Blender -b (Kindprozess, ein Python-Prozess) ───┐│
│   │  world.blend (Hof, Charakter)                                       ││
│   │  agent/observe.py  Render POV 448×336 (EEVEE) + Raycast-Zustand    ││
│   │  agent/brain.py    llama-server-Client, Prompt, JSON-Validierung   ││
│   │  agent/act.py      Kinematik 30 Hz, Kollision, Greifen/Ablegen     ││
│   │  agent/loop.py     Tick-Schleife, Watchdog, Episode-Log, MP4       ││
│   └───────────────┬──────────────────────────────────────────────────────┘│
│                   │ schreibt runs/<id>/{frames/*.png, log.jsonl, meta.json}│
│                   ▼                                                       │
│   App pollt den Lauf-Ordner (0,5 s) → POV-Bild + Denk-Log im Fenster     │
└──────────────────────────────────────────────────────────────────────────┘
```

**Prozessmodell:** Die App ist der einzige Elternprozess. `llama-server` und `Blender` sind direkte Kinder (keine launchd-Dienste, kein Ollama-Daemon). Alles läuft in einem eigenen Arbeitsordner
`~/Library/Application Support/BlenderMind/` (`runs/`, `pids`, `settings.json`).

**Kommunikation:** Blender ↔ LLM nur per HTTP auf localhost. Blender → App nur über Dateien im Lauf-Ordner (kein Socket). Die App schickt nur den Aufgabentext als CLI-Argument.

### Verzeichnisstruktur (Entwicklung)

```
~/Desktop/BlenderMind/
  docs/superpowers/specs/2026-12-24-blendermind-design.md   (diese Datei)
  world/build_world.py        # erzeugt world.blend prozedural (deterministisch)
  agent/observe.py  brain.py  act.py  loop.py  log.py
  tasks.json                  # Aufgaben + Erfolgsprädikate
  tools/benchmark.py          # Modell-/Aufgaben-Benchmark
  app/BlenderMind/            # SwiftUI-Projekt (XcodeGen)
  packaging/build_app.sh      # bündelt Blender, llama-server, Modell, Agent → .app → .dmg
  tests/                      # headless-Tests ohne LLM (Skript-Aktionen)
  spike/                      # M0-Wegwerfskripte (nicht Teil des Produkts)
  models/                     # GGUF-Dateien (gitignored)
```

## 4. Welt „Der Hof"

- 24 × 24 m, rundum 3 m hohe Mauern, Boden Rasen (hellgrün), Himmel hellblau, Sonne + Fülllicht. Low-Poly, alles prozedural in `build_world.py` (keine externen Assets).
- Startpunkt des Charakters: (0.0, −1.5), Blick 0° (Norden = +y, Osten = +x).

Feste Objekte (Name → Position, Maße):
  - `table` (Tisch, Ablagefläche) bei (2.5, 3.0), Platte 1.6 × 0.9 m, Höhe 0.79 m
  - `crate_1` (−1.5, 2.2) 0.7³ · `crate_2` (−0.6, 2.6) 0.6³
  - `tree` (5, 6): Stamm (Kollision) + Krone
  - `wall_n` (y=12), `wall_w` (x=−12), `wall_e` (x=12), `wall_s` (y=−12)
  - `door` in `wall_s` bei x=0: geschlossen = Kollision, `öffnen` schwenkt sie auf (Durchgang frei)
- Bewegliche Objekte: `red_ball` (0.6, 1.6, r=0.15), `blue_ball` (−1.2, 4.2, r=0.15) — können gegriffen, getragen, abgelegt werden.
- Farben sind eindeutig und kontrastreich (rot/blau/braun/grün) — das Modell muss sie aus dem Bild erkennen können.

**Aufgaben (`tasks.json`)** — Erfolg prüft immer Blender:

| id | Aufgabentext an den Charakter | Erfolgsprädikat | Max. Ticks |
|---|---|---|---|
| `freilauf` | „Erkunde den Hof. Bewege dich viel und schau dir alles an." | ≥ 25 m gelaufen, < 20 % Kollision-Ticks, ≥ 10 verschiedene 1-m-Zellen besucht, ≥ 8 m Abstand zum Startpunkt erreicht (kalibriert an einem 8B-Lauf: 70 m, 1 Kollision, 13 Zellen, 13 m — das Modell pendelt lieber, als flächig zu erkunden; 40 % Zellen waren unerreichbar) | 40 |
| `beschreiben` | „Schau dich um und beschreibe, was du siehst: welche Objekte, und wo relativ zu dir (links/rechts/vor dir)?" | Freitext: ≥ 4 von 6 Objekten (Tisch, Kisten, roter Ball, blauer Ball, Baum, Tür) genannt, links/rechts bei ≥ 3 von 4 korrekt (Stichprobe + Keyword-Check) | 8 |
| `ball_auf_tisch` | „Finde den roten Ball und lege ihn auf den Tisch." | `red_ball` liegt auf der Tischplatte (innerhalb der Plattenfläche, z = 0.79 ± 0.05) | 40 |

## 5. Charakter & Steuerung

- Körper: Kapsel, Radius 0.3 m, Augenhöhe 1.6 m; Augen als Orientierungsmarker; einfache Hüpf-Animation beim Gehen (nur in der Drittansicht sichtbar).
- Kinematik: 30 Hz-Untersteps, Gehgeschwindigkeit 1.2 m/s. Pro Tick wird die Aktion als Ganzes simuliert (z. B. 3 s = 3.6 m in 90 Schritten), Kollision pro Schritt: Kreis vs. achsenparallele Box/Sphere der Kollider; bei Blockade bleibt der Charakter an der Wand stehen, `kollidiert = true`.
- **Aktions-API (JSON, `response_format: json_schema`, strict):**

```json
{
  "type": "object",
  "properties": {
    "denken":        {"type": "string"},
    "sagen":         {"type": "string"},
    "aktion":        {"enum": ["gehen", "drehen", "greifen", "ablegen", "oeffnen", "warten"]},
    "richtung_grad": {"type": "integer"},   // relativ zur Blickrichtung, −180..180 (0 = geradeaus)
    "dauer_s":       {"type": "number"},    // 0.25..3.0
    "ziel":          {"type": ["string", "null"]}, // nur für greifen/ablegen/oeffnen: Objektname oder null
    "notiz":         {"type": "string"}     // ersetzt das Notizbuch (max. 300 Zeichen)
  },
  "required": ["denken", "sagen", "aktion", "richtung_grad", "dauer_s", "ziel", "notiz"]
}
```

- Regeln: `gehen` bewegt in `richtung_grad` für `dauer_s`; `drehen` dreht um `richtung_grad`; `greifen` nimmt das Objekt in 1.0 m Reichweite vor dem Charakter (zentraler Raycast), `ablegen` legt das Getragene 0.6 m voraus ab (auf den Tisch, wenn der Punkt auf der Platte liegt), `oeffnen` öffnet die Tür in Reichweite. Kein Teleport, keine Koordinaten als Ziel. `ziel` ist optional und muss einer der festen Objektnamen sein (`red_ball`, `blue_ball`, `table`, `crate_1`, `crate_2`, `tree`, `door`); diese Namen stehen im Systemprompt, Positionen nie. Ungültiges `ziel` ⇒ Aktion wird zu `warten` mit Fehlermeldung im Zustand.
- **Gedächtnis:** genau ein Bild pro Tick (kein Bildverlauf). Textgedächtnis: `notizbuch` (vom Modell selbst ersetzt), letzte 2 Aktionsergebnisse, Aufgabe, Tick-Zähler.

## 6. Wahrnehmung

- **Auge:** Kamera am Charakter (x, y, 1.6 m), Nickwinkel −8°, **14-mm-Objektiv (≈ 104° horizontal)** — im Test lag der Tisch bei 61° seitlich und war mit 18 mm (90°) außerhalb des Bildes; 448 × 336, EEVEE, 8 Samples, PNG. Wird pro Tick neu gerendert.
- **Zustandstext** (jeder Tick, kompakt):

```
Aufgabe: Finde den roten Ball und lege ihn auf den Tisch.
Tick 5/40 · Position: (x=0.00, y=-1.50) m · Blick: 12° (Norden = +y, Osten = +x)
Abstände Boden (0,25 m): geradeaus 2.1 m · schräg links 2.3 m · links 1.8 m · schräg rechts 2.7 m · rechts 3.0 m
Letzte Aktion: gehen 1.2 s → 1.4 m gelaufen, nicht kollidiert
Getragen: leer · Notizbuch: roter Ball in der Mitte gesehen
```

- Raycasts: 5 Strahlen in **0,25 m Höhe** (±60°, ±30°, 0°) gegen alle Kollider, Trefferabstand in Metern (max. 30 m ⇒ „frei"). Begründung: Strahlen auf Augenhöhe (1,6 m) treffen Tisch, Kisten und Bälle nicht; 0,25 m liefert genau die gehrelevanten Hindernisse (Balloberkante 0,30 m wird noch getroffen).
- Zusätzlich zwei deterministische Sensor-Zeilen, nur mit direkt erfassbaren Zuständen: **„In Greifreichweite: …"** (Bälle ≤ 1,0 m) und — nur für Objekte, die in der Aufgabe vorkommen — **„Im Blickfeld: … (links/Mitte/rechts)"** bzw. „NICHT im Blickfeld: …" mit Aufforderung umzudrehen. Die Blickfeld-Zeile verrät keine Positionen, nur ob das Aufgabenobjekt im Kamerabild (±50°) und unverdeckt zu sehen ist; bei `beschreiben`/`freilauf` entfällt sie (Aufgabe nennt keine Objekte).
- Es werden **keine Objektkoordinaten** in den Zustand geschrieben; das Bild liefert Semantik („was ist was"), die Raycasts Grobgeometrie („wie weit ist vorne frei").
- Der Systemprompt erklärt Rolle, Schema, Regeln (deutsch), inkl. Hinweis: nur behaupten, was im Bild/Zustand steht; Entfernungen nur aus dem Zustand.

## 7. Entscheidungsmodell

- Inferenz: `llama-server` (llama.cpp 1.2.0, gebündelt), Flags: `-ngl 99 -c 8192 --no-warmup --host 127.0.0.1 --port <frei>`, multimodaler Projektor per `--mmproj`. Parameter: `temperature 0.2`, `max_tokens 300`.
- Modell: **Qwen3-VL-8B-Instruct** (GGUF Q4_K_M 5.03 GB + mmproj Q8 0.75 GB) als Default; **Qwen3-VL-4B-Instruct** (2.50 + 0.45 GB) als schnelle/kleine Variante (Build-Option). Finale Wahl nach M3-Benchmark; Gemma 4 E4B ist gestrichen (größer als die 4B-Variante, Thinking-Overhead, kein Qualitätsvorteil in der Stichprobe).
- Abbruch-/Watchdog-Regeln in der Schleife (deterministisch, nicht Modell-Sache):
  - JSON-Schema wird vom Server erzwungen; zusätzlich Bereichsprüfung, Klemmen auf zulässige Werte, bei ungültigem `ziel` ⇒ `warten` + Hinweis im Zustand.
  - Festgefahren: Verschiebung < 0.05 m in 3 Ticks hintereinander ⇒ Zusatz im Zustand („Du steckst fest: ändere die Richtung.") + Log-Eintrag.
  - Episode endet bei erfülltem Erfolgsprädikat oder bei `max_ticks`.
  - Ein Tick liefert **eine** Aktion. Modellbehauptungen („Ball liegt auf dem Tisch") haben keine Wirkung — Erfolg zählt nur über das Prädikat.

## 8. Ablauf eines Ticks, Logging, Metriken

Tick: Zustand lesen → POV rendern (PNG) → Zustandstext bauen → HTTP an llama-server (Bild + Text) → JSON parsen/validieren → Aktion 30 Hz simulieren → Logzeile schreiben (`runs/<id>/log.jsonl`) → ggf. Erfolgsprädikat prüfen.

- `log.jsonl` pro Tick: tick, position, blick, zustandstext, roh_antwort, aktion, ergebnis (meter, kollidiert, greifen/ablegen), latenz_s, prompt_tok, out_tok.
- `meta.json`: Modell, Aufgabe, Erfolg, Ticks, Gesamtdauer, Modell-/Serverflags.
- `frames/tick_XXXX.png` = POV-Bild; `episode.mp4` = 2 fps Aneinanderreihung (ffmpeg, nur wo installiert — auf dem Entwicklungs-Mac; die App selbst braucht kein ffmpeg, sie zeigt die Live-Frames und behält frames + log).
- Metriken (Benchmark, `tools/benchmark.py`): Erfolgsquote pro Aufgabe/Modell, Ticks bis Erfolg, Latenz p50/p90 pro Entscheidung, gelaufene Meter, Kollisionsanteil, Abdeckung.

## 9. App-Hülle (SwiftUI, macOS 14+)

- Fenster: links POV-Bild (aktueller Frame, Seitenverhältnis 4:3), rechts Log („denken"/„sagen"/Aktionen, neueste unten), unten: Aufgabentext-Feld, Knopf „Start/Neu", Knopf „Weltansicht" (öffnet optional Blender-GUI mit `world.blend` zum freien Umherschauen), Statuszeile (Modell, Tick, Latenz, Tokens/s).
- Beim Start: freien Port wählen → `llama-server` starten, `/health` pollen (max. 120 s, Status „Modell lädt…") → Blender starten (`-b world.blend -P agent/loop.py -- --server … --task … --run-dir …`) → Lauf-Ordner pollen (0,5 s).
- Beenden: `applicationWillTerminate` → SIGTERM an beide Kinder, max. 2 s warten, dann SIGKILL; zusätzlich beim Start verwaiste PIDs aus `pids`-Datei aufräumen; Single-Instance-Lock (zweiter Doppelklick aktiviert das bestehende Fenster).
- Fehlerfälle: Kindprozess stirbt → Fehlerhinweis im Fenster, anderer Prozess sauber beenden; Server startet nicht → Log-Tail anzeigen.
- Einstellungen: Modell (8B/4B), max. Ticks (Default 40), Aufgabe (Dropdown aus `tasks.json` + Freitext).

## 10. Verpackung (DMG)

```
BlenderMind.app/Contents/
  MacOS/BlenderMind                  SwiftUI-App (ad-hoc signiert)
  Resources/Blender.app              Blender 5.3.1 (953 MB, GPL, unverändert weitergegeben)
  Resources/bin/llama-server         ~50–100 MB
  Resources/models/<modell>.gguf, mmproj.gguf
  Resources/world/world.blend
  Resources/agent/*.py  tasks.json
```

- `packaging/build_app.sh`: XcodeGen + `xcodebuild` (DEVELOPER_DIR=/Applications/Xcode.app/Contents/Developer), Ressourcen kopieren, `codesign --force --deep -s -`, `hdiutil create -format UDZO` mit `Applications`-Symlink.
- Größe: 8B-Variante ≈ 6–6,5 GB, 4B-Variante ≈ 3,5–4 GB (Blender.app komprimiert ≈ 0,4 GB).
- FERTIG heißt: App in `/Applications` per Doppelklick startbar, DMG daneben; auf fremden Macs Gatekeeper-Warnung (dokumentiert, nicht gelöst).

## 11. Tests & Abnahme

**Headless-Tests ohne LLM (`tests/`, Blender `-b`)**
- Kinematik: `gehen(0°, 1.0 s)` von (0, −1.5) ⇒ Position (0, −0.3); Wand in 0.5 m ⇒ blockiert, Position bleibt, `kollidiert = true`.
- Interaktion: `greifen` bei Reichweite 0.8 m nimmt `red_ball`; `ablegen` vor `table` setzt ihn auf z. B. 0.79 m; Prädikat `ball_auf_tisch` wird wahr; `ablegen` auf Rasen ⇒ Prädikat falsch.
- Tür: `oeffnen` in Reichweite ⇒ Kollision der Tür weg.
- Zustandstext/POV: eine feste Charakterpose ⇒ deterministischer Text; PNG nicht leer (Größe > 20 kB).
- Scripted-Loop (`--scripted-actions`): spielt eine feste Aktionsliste ab → Episode-Log und MP4 entstehen, Prädikate stimmen.

**Abnahme v1 (alle Punkte erfüllt):**
1. Doppelklick auf die App (in `/Applications`) startet Welt + Modell ohne Terminal; erster Tick binnen 60 s (kalt).
2. Beenden (⌘Q oder Fenster schließen): binnen 3 s sind weder `Blender` noch `llama-server` übrig (`pgrep` leer) — 3× reproduziert.
3. `ball_auf_tisch`: ≥ 1 von 3 Läufen erfolgreich; Log + MP4 vorhanden.
4. `freilauf` (40 Ticks): ≥ 25 m, < 20 % Kollision-Ticks, ≥ 10 Zellen besucht, ≥ 8 m vom Start weg.
5. `beschreiben`: ≥ 4 von 6 Objekten genannt, links/rechts ≥ 3 von 4 korrekt.
6. Entscheidungslatenz p50 ≤ 6 s mit dem gebündelten Modell auf diesem Mac.
7. DMG existiert, App ad-hoc signiert, startet aus `/Applications`.

## 12. Meilensteine (Reihenfolge)

| M | Inhalt | Aufwand |
|---|---|---|
| M0 | **Spike (erledigt, s. §13):** Blender headless, llama-server, 3 Modelle, Latenz | ~45 min |
| M1 | `build_world.py` + Charakter + Kinematik/Kollision + POV-Render; Scripted-Walk im Kreis; Headless-Tests | 1–2 h |
| M2 | `observe/brain/act/loop/log` + Aufgaben `freilauf`/`beschreiben` + MP4; erster echter LLM-Lauf | 2–3 h |
| M3 | `greifen/ablegen/oeffnen` + Notizbuch + Watchdog + `benchmark.py` (8B vs 4B, je 3–5 Läufe/Aufgabe) → Modellwahl | 2–3 h |
| M4 | App-Hülle (SwiftUI): Start/Stopp, POV+Log, Aufgabenwahl, Weltansicht-Knopf, Cleanup | 3–5 h |
| M5 | Bundling, DMG, Abnahmetests, Doku | 1–2 h |

## 13. Spike-Ergebnisse (M4 Pro, 24 GB, macOS 27.0, 2026-12-24)

| Messung | Ergebnis |
|---|---|
| Blender 5.3.1 EEVEE `-b` (448×336, 8 Samples) | erster Frame 3,6 s (Shader-Kompilierung), warm **0,06–0,08 s**; Workbench 0,01 s; Start+Frame ≈ 5 s |
| llama-server 1.2.0 (build 13368) Ladezeit | 4–7 s bis `/health` ok |
| Qwen3-VL-4B-Instruct Q4 (2,95 GB inkl. mmproj) | **2,3–3,3 s**/Entscheidung, 60–67 tok/s, JSON valide, Szene korrekt beschrieben (Tisch als „Stuhl" bezeichnet) |
| Qwen3-VL-8B-Instruct Q4 (5,78 GB inkl. mmproj) | **3,5–5,2 s**, 42 tok/s, JSON valide, präzise Beschreibung (Kisten links, rote Kugel Mitte, Tisch+Baum rechts) |
| Gemma 4 E4B Q4 (5,15 GB inkl. mmproj) | 2,3–3,6 s mit `chat_template_kwargs.enable_thinking=false`, sonst 4,4–5,5 s und **kein** JSON (Thinking frisst `max_tokens`) → gestrichen |
| Promptgröße Testbild | 421–507 Prompt-Tokens (448×336), 122–205 Output-Tokens |
| Disk | 3 Modell-Kandidaten 13 GB; DMG-Bedarf 8B ≈ 6,3 GB · 4B ≈ 3,8 GB |

Damit ist bestätigt: EEVEE-Headless funktioniert auf diesem Mac ohne GUI-Fenster; llama-server liefert unter `json_schema` garantiert valides JSON; 4B und 8B liegen beide im Latenzbudget (≤ 6 s p50).

## 14. Risiken & offene Entscheidungen

- **Räumliche Fehler des Modells** bleiben das Hauptrisiko: Gegenmittel sind der strukturierte Zustandstext und die Aktionsverben mit Dauer (kein Pixel-Steuern). Falls `ball_auf_tisch` nach M3 in < 30 % der Läufe klappt: v2-Maßnahme Tiefenraster (32×24 Distanzen im Text) statt weiterer Prompt-Bastelei.
- **Watchdog zu schwach/zu stark** → Werte (0.05 m / 3 Ticks) sind Startpunkte, im Benchmark justieren.
- **8B vs. 4B** als gebündeltes Modell entscheidet der M3-Benchmark (Qualität vs. 2 s Latenz und 2,5 GB DMG-Größe).
- **Blender-Startup (≈ 5 s)** und Modell-Laden (4–7 s) sind hinnehmbar; kein Fortschritts-Fenster in Blender nötig.
- **Signatur:** nur ad-hoc; auf fremden Macs Gatekeeper-Hinweis. Kein Developer-Account.
