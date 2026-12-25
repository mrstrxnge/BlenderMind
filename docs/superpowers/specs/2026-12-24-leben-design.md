> Historical design. Use the current [A–Z scope](../../VISION_I_Z.md) for implementation decisions. [Current documentation](../../README.md) · [Open work](../../TODO.md)

# BlenderMind v2 — „Leben" Design-Spec

Datum: 2026-12-24 · Status: zur Prüfung · ersetzt den Aufgaben-Betrieb aus v1
**Fassung 2:** Der Beobachter sieht die Welt in einem eigenen Game-Fenster der App (SceneKit); Blender läuft headless als Simulation und Auge.
Grundlage: `2026-12-24-blendermind-design.md` (v1). **Welt, Geometrie, Aktionen, Kamera,
Schema-Basis, App-Hülle und Bundling aus v1 gelten weiter**, soweit diese Spec nichts anderes sagt.

## 1. Ziel

Das Wesen führt **kein Aufgabenprogramm mehr**: Es lebt im Hof, entscheidet selbst, kann sich
langweilen, mag und interessiert sich für Dinge. Der Beobachter schaut **frei und flüssig** in
die Welt (Blender-Fenster), **chattet** mit ihm, und alles — Erinnerungen, Persönlichkeit,
Weltzustand — überdauert Neustarts. Die Simulation läuft unbegrenzt, bis der Beobachter stoppt.

**Erfolg heißt:** Nach 20 Ticks ohne Chat hat das Wesen sichtbar Eigenes getan (nicht 3×
dieselbe Aktion), seine Langeweile bewegt sich, es schreibt sich etwas merkbares auf, antwortet
im Chat, und nach Quit + Neustart steht alles wieder da: Ort, Tick, Langeweile, Erinnerungen,
Selbstbild, Chatverlauf.

## 2. Was bleibt, was sich ändert, was entfällt

| | |
|---|---|
| **Bleibt** | Hof (`world.blend`, `worlddata`, `geometry`), Aktionsausführung (`act`: gehen/drehen/greifen/ablegen/oeffnen/warten), Auge 448×336 @104° EEVEE, Zustandstext-Bausteine (Raycasts, Greifreichweite, Notizbuch), `Brain` (JSON-Schema, Validierung, llama-server-Client), Hinweise (Hindernis/Wiederholung/Kreis), App-Hülle (Start/Stopp = alles zu), Bundling/DMG, POV-Bild in der App |
| **Ändert** | Schleife: Blender bleibt **headless**, aber eine wall-clock-Schleife (~30 Hz) spielt Aktionen **in Echtzeit** ab; **kein Tick-Limit**; LLM-Aufruf im Worker-Thread; neues Schema-Feld `merk`; App-Fenster wird zum **SceneKit-Game-Fenster** mit HUD (Selbst, Chat, Denk-Zeile); Zustand wird dauerhaft gespeichert und wiederhergestellt; Stop/Pause per Steuerdatei statt Signal |
| **Entfällt** | Aufgabenauswahl in der App, Aufgaben-Prädikate als Betriebsmodus, Benchmark-Abnahme v1. `tasks.json` bleibt nur als Test-Fixture für Scripted-Tests |

## 3. Architektur (Kernmechanik)

**Blender läuft headless als Simulation + Auge. Die Weltansicht ist ein eigenes Game-Fenster in der App (SceneKit) — Blender-UI sieht der Beobachter nie.**

```
App (SwiftUI + SceneKit)                        Blender -b (ein Prozess, kein Fenster)
 ├─ Game-Fenster: SCNView, 60 fps  ◄── live.json (10 Hz)   ├─ live.py: Echtzeit-Schleife (wall clock, ~30 Hz)
 │   freie Maus-Kamera (allowsCameraControl)                │    Aktion über ihre Dauer abspielen
 ├─ HUD: Selbst, Langeweile, Chat, Denk-Zeile               │    Live-Zustand für die App schreiben
 ├─ startet/überwacht/beendet ── llama-server (Kind)        │    CONTROL / chat_in.jsonl lesen
 └─ schreibt chat_in.jsonl / CONTROL            ────────►   ├─ Worker-Thread: Brain.decide (HTTP)
                                                             └─ Main: POV-Render 448×336 (0,07 s) → Tick-Abschluss
```

- **Blender headless** (`blender -b world.blend -P agent/live.py -- --server URL --mind-dir DIR --run-dir DIR`): eine wall-clock-Schleife (~30 Hz). Sie spielt die laufende Aktion aus (Startzeit + Bahn; `act.compute_path` rechnet Endpunkt/Kollision/Zwischenpunkte vor), setzt Charakter/Blick/Bälle/Tür sichtbar (`scene.setup_world_objects` mit Zwischenzustand), schreibt **`live.json`** alle ~0,1 s, liest `CONTROL` und `chat_in.jsonl` (nur bei Änderung) und stößt fällige Ticks an.
- **Game-Fenster (App):** eine SceneKit-Szene, prozedural aus `Resources/world/layout.json` gebaut (Export aus `worlddata.py` — gleiche Maße und Farben wie `world.blend`): Boden, vier Wände + Kammer, Tür, Tisch, zwei Kisten, Baum, Bälle, Charakter (Kapsel + Kopf + zwei Augen). Himmelblau, eine gerichtete Sonne mit Schatten + Ambient. Koordinaten: Blender `(x, y, z)` → SceneKit `(x, z, −y)`; Blick `eulerAngles.y = −yaw`. Der Beobachter schwenkt mit Maus/Trackpad frei (Orbit, Zoom, Pan via `SCNView.allowsCameraControl = true`), Startansicht = Übersicht von Süden auf den Hof. Die App liest `live.json` (Timer 10 Hz) und setzt Charakter/Bälle/Tür mit 0,1-s-Überblendung (`SCNTransaction`) → 60-fps-Bild, kein Hänger.
- **Entscheidungs-Takt:** Ein Tick beginnt, wenn (a) die letzte Aktion abgelaufen ist, (b) ≥ `min_tick_s = 1.0` seit dem letzten Tick-Start vergangen ist, (c) kein Tick in Arbeit/kein Ergebnis offen ist, (d) nicht `pause` gilt. Ablauf: POV rendern (448×336, EEVEE, ~0,07 s) → Zustandstext bauen → Worker-Thread startet `Brain.decide` → die Schleife läuft weiter (Charakter bewegt sich) → Ergebnis via `queue.Queue` → validieren → neue Bahn mit Dauer an die Wiedergabe → Log/Memory/Auto-Erlebnisse → Langeweile → (alle 15 Ticks) Reflexion.
- **Kontrolle per Datei** `<run>/CONTROL` (eine Zeile): `pause`, `resume`, `stop`. `stop` → Reflexion + Speichern + Schleife beendet Blender sauber (Exit 0). Die App schickt bei Stopp/⌘Q `stop`, wartet bis 8 s, danach SIGTERM→SIGKILL wie v1.
- **Warum zwei Renderer:** Der EEVEE-Headless-Render (0,07 s) ist das Auge des Wesens und darf nie im Beobachterbild hängen. Die Beobachteransicht braucht 60 fps und eine freie Kamera — SceneKit ist in macOS eingebaut (keine Abhängigkeit) und dafür ~200 Zeilen Code. Weltwahrheit bleiben die `worlddata`-Konstanten: `world.blend` (Auge), `layout.json` (Game-Fenster) und die Logik entstehen alle daraus; ein Test prüft den Export.
- **`live.json`** (von `live.py` ~10×/s geschrieben): `{"tick":128,"x":…,"y":…,"yaw":…,"balls":{"red_ball":{"x":…,"y":…,"z":…,"support":"ground|table|held"}},"held":null,"door_open":false,"boredom":62,"aktion":"gehen","aktion_ende":1735062000.5}` — alles, was die Szene zum Zeichnen braucht.

## 4. Zustandstext (Leben-Modus)

```
Du lebst im Hof. Niemand gibt dir Aufgaben — du entscheidest, was du tust.          ← statt "Aufgabe:"
Du bist: neugierig, vorsichtig, gesellig · magst: Baum, roter Ball · magst nicht: Enge
Interessen: was hinter der Tür liegt · Vorhaben: die Tür öffnen
Tick 128 · Position: (x=1.20, y=4.30) m · Blick: 45° (NO)
Abstände Boden (0,25 m): … (wie v1)        [Achtung: vorne Hindernis …]
In Greifreichweite: nichts
Langeweile: 62/100 (steigt) — es wird Zeit für etwas Neues.
Erinnerung: [vor 3 Ticks] Ich habe den roten Ball auf den Tisch gelegt.
            [vor 12 Ticks] Neue Ecke bei (x=-4, y=7) entdeckt.
Beobachter sagt: „Gefällt es dir am Baum?"            ← nur wenn eine Nachricht offen ist
Letzte Aktion: … / Davor: … / Getragen: … · Notizbuch: …
[Hinweis: …]
```

- Die v1-Zeile „Im Blickfeld" entfällt (sie hing an Aufgaben-Stichwörtern; hier gibt es keine Aufgabe).
- Selbst-Regeln kommen aus `self.json` (gekürzt: max. 4 Eigenschaften, 4 mag / 4 mag nicht,
  2 Interessen, 1 Vorhaben — in der Datei sind größere Listen erlaubt, im Text die ersten Einträge).
- `Erinnerung`: 3 letzte Gedächtnis-Einträge (art ≠ gespraech) + 2 relevante ältere per
  Stichwort-Treffer zur offenen Chat-Nachricht (Token-Überlappung, ≥ 4 Zeichen).
- Erinnerungstext je Eintrag ≤ 110 Zeichen, mit Alter in Ticks (`vor N Ticks`), ältere als
  200 Ticks nur als Datum (`gestern 18:20`).

## 5. Langeweile (deterministisch, im Loop — nicht Modell-Sache)

- `boredom` 0–100, Start 20 (persistiert in `world.json`).
- **Steigt** +2 pro Tick (≈ +0,5 pro Sekunde), zusätzlich +1 pro Tick, in dem die Aktion `warten` war.
- **Sinkt:** erste Betretung einer 1-m-Zelle −12 · Objekt aus `SICHTBAR` zum ersten Mal im
  Blickfeld (|Blick zur Objektmitte| ≤ 50°, unverdeckt — gleiche Rechnung wie v1 „Im Blickfeld")
  −15 (je Objekt einmal, Menge `seen` in `self.json`) · erfolgreiches `greifen`/`ablegen`/`oeffnen`
  −20 · neue Chat-Nachricht −25. Untergrenze 0, Obergrenze 100.
- Ab 70: Zeile endet mit „— du langweilst dich. Such dir etwas Neues."; ab 90 zusätzlich der
  Zustandstext-Hinweis „Hinweis: Du langweilst dich sehr. Geh in eine Ecke, die du noch nicht
  kennst, oder probiere etwas aus, das du noch nicht getan hast."
- Der Loop zählt `neue_zelle` (Bool/Tick) und `neues_objekt` ins `log.jsonl` → prüfbar.

## 6. Selbst & Gedächtnis — der Mind-Store

Pfad: `~/Library/Application Support/BlenderMind/mind/` (Dev/Test: `--mind-dir`). Alles JSON/JSONL,
fortlaufend geschrieben (append + flush; `self.json`/`world.json` atomar über `.tmp` + `os.replace`).

**`self.json`**
```json
{
  "eigenschaften": ["neugierig", "vorsichtig", "gesellig"],
  "mag": ["Baum"],
  "mag_nicht": [],
  "interessen": ["was hinter der Tür liegt"],
  "vorhaben": ["die Tür öffnen"],
  "selbstbild": "Ich bin ein neugieriger kleiner Roboter, der gern neue Ecken erkundet.",
  "seen": ["red_ball", "table"],
  "saat": ["neugierig", "vorsichtig", "gesellig"]
}
```
Saat-Profil beim ersten Start: genau die obigen Werte (Eigenschaften = saat, mag leer,
Selbstbild = Satz oben). `saat` hält die Start-Eigenschaften unveränderlich fest.

**`memory.jsonl`** — eine Zeile pro Eintrag:
`{"t":"2026-12-24T15:12:03","tick":128,"art":"erlebnis|gespraech|erkenntnis|reflexion","text":"…","ort":[1.2,4.3],"wichtig":false}`
- `erlebnis` (auto, Vorlagentext): `greifen` gelungen → „Ich habe den roten Ball gegriffen.";
  `ablegen` gelungen → „Ich habe den roten Ball auf dem Tisch abgelegt." / „… auf dem Boden.";
  `oeffnen` gelungen → „Ich habe die Tür geöffnet."; erste Betretung einer 1-m-Zelle → „Neue Ecke
  bei (x=…, y=…) entdeckt." (höchstens 1 Eintrag je Tick).
- `erkenntnis`: Modellfeld `merk` (nicht leer) → Text wörtlich (≤ 200 Zeichen), `wichtig: true`.
- `gespraech`: Chat-Nachricht des Beobachters und Antwort des Wesens (siehe §7).
- `reflexion`: Zusammenfassung des Reflexionsschritts, `wichtig: true`.

**`world.json`** — `{"tick":128,"x":…,"y":…,"yaw":…,"balls":{…},"held":null,"door_open":false,"boredom":62}`;
geschrieben alle ~0,25 s und am Tick-Ende.

**`chat.jsonl`** — `{"t":"…","von":"beobachter"|"wesen","text":"…"}` (beide Seiten; Quelle fürs
App-Chatpanel). Eingang vom Beobachter: `<mind>/chat_in.jsonl` mit `{"t":"…","text":"…"}`.

**Reflexion** (alle 15 Ticks und bei `stop`): Text-Only-Aufruf an llama-server (kein Bild),
Eingabe: Selbstbild-Listen + die Zeilen der letzten 15 Ticks (`aktion: ergebnis | sagen | merk`),
Antwort per JSON-Schema:
`{"zusammenfassung": str, "mag_neu": [str], "mag_nicht_neu": [str], "eigenschaft": str|null, "interessen": [str] | null, "vorhaben": [str], "selbstbild": str}`
Mergen (deterministisch, `mind.merge_reflection`): Listen klein schreiben, deduplizieren;
`mag`/`mag_nicht` um je max. 2 Einträge wachsen, Obergrenze 6 (älteste fallen raus);
`interessen` ≤ 3 (ersetzt, wenn nicht leer); `vorhaben` wird ersetzt (≤ 2, gekürzt auf 80 Zeichen);
`eigenschaft` wird angehängt, wenn neu — Gesamt-Obergrenze 5, dabei fallen Nicht-Saat-Eigenschaften
zuerst (die 3 Saat-Eigenschaften bleiben immer); `selbstbild` wird ersetzt, wenn nicht leer
(≤ 200 Zeichen); `zusammenfassung` → `memory.jsonl` (art reflexion, ≤ 400 Zeichen).
Kommt die Reflexion nicht durch (Fehler/ungültig): Log-Eintrag `reflexion_fehler`, Liste der
Ticks für den nächsten Versuch bleibt erhalten (kein Verlust).

**Retrieval beim Zustandstext:** letzte 3 Einträge (art ≠ gespraech) + bis zu 2 ältere mit
Token-Überlappung zur offenen Chat-Nachricht; sonst keine Suche.

**Neustart:** `live.py` lädt `self.json`, `world.json`, `memory.jsonl` (und zählt Ticks weiter).
Sichtbare Szene wird aus `world.json` gesetzt (`scene.setup_world_objects`), Langeweile und `seen`
übernommen. **„Neu beginnen"** (App): `mind/` wird nach `mind_alt_<zeitstempel>/` verschoben,
ein frisches Saat-Profil entsteht.

## 7. Chat

- App: Chatfeld + Senden → Zeile in `chat_in.jsonl` (`von` gibt es hier nicht). App zeigt den
  Verlauf aus `chat.jsonl` (lädt bestehende Zeilen beim Start, pollt beim Laufen).
- `live.py` liest neue `chat_in`-Zeilen im Timer; sie werden `pending_chat` (Liste). Ist
  `pending_chat` nicht leer: der Text steht als `Beobachter sagt: „…"` im Zustandstext (alle
  offenen, jeweils eine Zeile, max. 3), ein Tick wird sofort angestoßen (auch wenn die letzte
  Aktion noch läuft: die neue Aktion beginnt, sobald die laufende endet — Fälligkeitsregel §3 bleibt).
- Die nächste Modell-Antwort gilt als Chat-Antwort, wenn das Feld `sagen` nicht leer ist:
  `chat.jsonl` (von wesen) + `memory.jsonl` (art gespraech) + `log.jsonl` (`chat_antwort: true`);
  `pending_chat` wird geleert. Die Beobachter-Nachricht wird beim Einlesen sofort als
  `gespraech` (von beobachter) in `chat.jsonl` + `memory.jsonl` geschrieben.
- Systemprompt-Zusatz: „Ein Mensch (dein Beobachter) kann dir über den Chat schreiben; du siehst
  seine Nachricht im Zustand als ‚Beobachter sagt: …'. Antworte kurz und ehrlich in deiner
  Stimme im Feld ‚sagen'. Du darfst auch von dir aus etwas sagen."
- Antwort an den Beobachter wird nie erzwungen: äußert sich das Modell in `sagen` nicht zur
  Nachricht, wird `sagen` trotzdem als Antwort genommen (die Nachricht bleibt bis dahin offen).

## 8. Aktionsschema v2

Wie v1 (`denken`, `sagen`, `aktion`, `richtung_grad`, `dauer_s`, `ziel`, `notiz`) **plus**

- `merk` (string, required, darf leer sein): „Was willst du dir dauerhaft merken?" — nicht leer
  ⇒ `memory.jsonl` (art erkenntnis, ≤ 200 Zeichen; Validierung kürzt). `notiz` bleibt das
  kurzfristige Notizbuch (nächste Ticks), `merk` ist die dauerhafte Erinnerung.
- `ziel` bleibt optional (Objektname), für `greifen`/`ablegen`/`oeffnen` sinnvoll, sonst `null`.
- Enum unverändert: `gehen`, `drehen`, `greifen`, `ablegen`, `oeffnen`, `warten`.
- `validate_action` ergänzt: fehlendes `merk` → `""`, `merk[:200]`.

**Systemprompt v2 (Leben):** Rolle „Du lebst im Hof, keine Aufgaben — was du tust, entscheidest
du"; Antriebe: Neugier, Langeweile-Zeile befolgen; Selbstbild/Erinnerungen nutzen („wenn du etwas
magst, such es auf; wenn du dich langweilst, such Neues"); Chat-Regeln; alle v1-Regeln zu Sehen,
Entfernung, Reichweite, `greifen`/`ablegen`, Hindernis- und Wiederholungs-Hinweise bleiben.
Kein `Aufgabe:`-Feld mehr; der Spruch „Arbeite an der Aufgabe…" entfällt.

## 9. App (SwiftUI + SceneKit) — ein Fenster, Game-Look

- **Ein Fenster** „BlenderMind" ist die 3D-Ansicht (`SCNView`) in der **First-Person-Perspektive des Beobachters** (Kamera = Augen des Beobachter-Charakters, Augenhöhe 1,6 m) — der Hof, das Wesen, die Bälle. Kein Blender-Fenster, kein Blender-UI. (Details: §9a.)
- **Schlanke Overlays** über der Szene (ein-/ausklappbar, klein gehalten):
  - oben links **Selbst-Panel**: Langeweile-Balken (0–100), Eigenschaften, mag / mag nicht, Interessen, Vorhaben, Selbstbild, kleines POV-Bild (120 px, das, was der Charakter gerade sieht);
  - unten links die **letzte Denk-Zeile** (`💭 …`) und die letzte Aktion;
  - rechts das **Chat-Panel**: Verlauf (lädt aus `chat.jsonl`), Eingabefeld, Senden;
  - unten eine schmale Leiste: **Start/Stopp · Pause/Weiter · Neu beginnen (mit Rückfrage) · Modell-Picker (8b/4b, soweit gebündelt) · Status** (Modell, Tick, Latenz, fps).
- **Start:** wie v1, aber Blender **headless** (`-b … -P agent/live.py -- --server … --mind-dir … --run-dir …`); `mind-dir` = `~/Library/Application Support/BlenderMind/mind`, `run-dir` = `runs/<ts>-leben`. Die Szene wird beim Start aus `layout.json` gebaut (einmal).
- **Szene ↔ Zustand:** 10-Hz-Timer liest `live.json`; Charakter (Position + Blick), Bälle (Boden/Tisch/in der Hand 0,35 m voraus, z = 0,95 wie in Blender), Tür (offen = −90° um das Scharnier bei x = −0,6, y = −12; Blender-Rotation +90° ⇒ SceneKit-Winkel −90°) werden per `SCNTransaction` (0,1 s) gesetzt.
- **Pause/Weiter** schreiben `CONTROL` (`pause`/`resume`). **Stopp/⌘Q:** `stop` schreiben, bis 8 s auf Blender-Ende warten (er reflektiert + speichert), danach SIGTERM→SIGKILL; llama-server beenden wie v1.
- **Server-Watchdog:** stirbt `llama-server` unerwartet, startet die App ihn neu (max. 3× in Folge, 2 s Abstand) und vermerkt es in `server.log`/Statuszeile; `live.py` wartet bei HTTP-Fehlern bis 20 s auf `/health` und macht dann mit dem nächsten Tick weiter (Episode läuft nicht ab).
- **Chat senden:** Zeile an `chat_in.jsonl`; die eigene Nachricht erscheint sofort im Verlauf (grau), die Antwort, sobald `chat.jsonl` sie enthält (Timer 0,5 s).
- Kein Aufgaben-Picker, kein „Weltansicht"-Knopf, keine Max-Ticks mehr.

### 9a. Beobachter-Charakter (First Person, WASD)

- Der Beobachter ist ein **zweiter Charakter** im Hof (orangene Figur, Kapsel 1,7 m); in der App ist er die **First-Person-Kamera**: Position `playerPos` (Blender-Koordinaten, Start (2, −7)), Blick `camYaw` (0 = N), `camPitch` (−5°), Sichtfeld 75° horizontal.
- **Kamera-Rig (kein Roll):** `camYawNode` (Position = Augenhöhe, Rotation nur um Y) → `camPitchNode` (Rotation nur um X) → Kamera. Yaw/Pitch niemals per `look(at:)` — so bleibt der Horizont immer gerade.
- **Steuerung:** `W/A/S/D` laufen (2,8 m/s) relativ zur Blickrichtung; Kreis-Kollision (r = 0,3 m) gegen Wände, Kammer, Tisch, Kisten, Baumstamm und die geschlossene Tür (Tür offen = durchgehbar); Achsen-Slide bei blockierter Diagonalen. Gemeinsame Kollisionsobjekte kommen aus `layout.json` (`primitives` + `dynamic.door`).
- **Maus-Blick (Apple-Referenz Game-Porting-Toolkit `mouse-and-cursor.md`, „Cursor Confinement"):** `mouseMoved`-Events liefern `deltaX/deltaY` → Yaw/Pitch (`lookSensitivity` 0,15°/pt), Pitch geklemmt auf ±75°. Beim Eintritt in den Maus-Blick: Cursorposition merken, `CGAssociateMouseAndMouseCursorPosition(0)`, `CGDisplayHideCursor(kCGDirectMainDisplay)`, Cursor in die Fenstermitte warpen. Beim Verlassen: `CGAssociateMouseAndMouseCursorPosition(1)`, Cursor zurückwarpen, `CGDisplayShowCursor`.
- **Maus-Blick an/aus:** automatisch an, wenn die App aktiv wird (Fenster key, kein Textfeld); Klick ins 3D-Bild aktiviert ihn wieder; **Esc** gibt die Maus frei (für Buttons/Chat); Fokusverlust (App inaktiv, Fenster nicht key, Chat-Textfeld) beendet ihn und räumt auf. `NSEvent`-lokaler Monitor fängt WASD + Esc ab; `window.acceptsMouseMovedEvents = true`.
- **Das Wesen sieht den Beobachter:** Die App schreibt `observer.json` (`x`, `y`, `yaw`, `t`; Herzschlag ≤ 2 s, bei Bewegung sofort) in den Run-Ordner. `live.py` liest sie (frisch ≤ 10 s), setzt die orange Kapsel (`scene.set_observer`, im POV-Render sichtbar) und schreibt eine deterministische Zustandszeile: `Beobachter (zweiter Charakter, orange): 2.4 m schräg rechts.` (Sektoren vor dir / schräg rechts|links / rechts|links / schräg hinter dir rechts|links / hinter dir). Der Systemprompt erklärt dem Wesen, wer der Beobachter ist. Keine Kollision zwischen Wesen und Beobachter (sie laufen durcheinander hindurch).
- **Hinweiszeile in der Leiste:** „WASD laufen · Maus umschauen · Esc Maus frei".

## 10. Tests (headless, ohne echtes LLM)

- **Pure (`tests/test_mind.py`):** Langeweile steigt (+2/Tick), sinkt bei neuer Zelle/`seen`-Objekt/
  Interaktion/Chat, klemmt 0–100, Warten +1 · `MindStore` add/retrieve (letzte 3 + Stichwort-Treffer),
  `merge_reflection` (Dedupe, Caps, Saat-Eigenschaften bleiben, leere Antworten ändern nichts),
  save/load-Roundtrip für `self/world/memory`, `neu_beginnen` archiviert · `validate_action` mit
  `merk` (fehlt → "", > 200 gekürzt).
- **Echtzeit-Wiedergabe (`tests/test_live_pure.py`):** `Playback` (Bahn + Startzeit → Position/Blick
  bei t = 0, Mitte, Ende; Ende exakt Endpunkt; Kollision stoppt die Bahn) · Tick-Fälligkeitsregel
  (min_tick_s, aktion läuft, pause, tick in Arbeit) · Chat-Flow als Zustandsmaschine
  (chat_in → pending → Zustandstext enthält Beobachter-Zeile → Antwort mit sagen → chat.jsonl +
  memory + pending leer) · Reflexions-Trigger (jeder 15. Tick, bei stop, Fehler → merkbar).
- **Blender headless (`tests/test_live_blender.py`, `--headless --fake-brain <script>`):** 4 Ticks
  mit Fake-Antworten (gehen, greifen, merk, warten) → `world.json` hat fortgeschrittenen Tick und
  Position, `memory.jsonl` enthält erlebnis + erkenntnis, `log.jsonl` 4 Zeilen, POV-Frames da;
  Prozess beendet sich nach `--test-ticks 4`. **Restart-Test:** zweiter Lauf mit demselben
  `--mind-dir` setzt bei Tick 5 fort und an der gespeicherten Position; Chat-Nachricht in
  `chat_in.jsonl` vor Start → Zustandstext des ersten Ticks enthält „Beobachter sagt".
- **Beobachter (`tests/test_pure.py`, `tests/test_live_blender.py`):** `build_life_state_text(observer_line=…)` hängt die Zeile zwischen Greifreichweite und Langeweile ein (und nur dann); `--fake-brain`-Lauf mit `observer.json` (Position 1,5 m voraus) → Zustandstext Tick 1 enthält „Beobachter (zweiter Charakter, orange): 1.5 m vor dir.", keine Blender-Fehler beim Anlegen der Figur.
- **Layout-Export (`tests/test_layout.py`):** `layout.json` (aus `worlddata.py` erzeugt) enthält genau Boden, 4 Wände + Kammer, Tür, Tisch, 2 Kisten, Baum, 2 Bälle, Charakter mit den Werten aus `worlddata` (Namen, Positionen, Maße) — das Game-Fenster baut dieselbe Welt wie `world.blend`.
- **Abnahme v2 (alle Punkte):**
  1. Doppelklick auf `/Applications/BlenderMind.app`: **ein** App-Fenster mit der 3D-Ansicht des Hofs (kein Blender-Fenster), erster Tick ≤ 60 s, Charakter sichtbar in Bewegung; Maus-Orbit/Zoom/Pan funktioniert (Stichprobe).
  2. Flüssigkeit: SCNView-Zähler (`showsStatistics`) ≥ 50 fps in der Stichprobe; Alter von `live.json` ≤ 0,3 s über 30 s; POV-Render ≤ 0,3 s/Tick (`live_log.jsonl`).
  3. Autonomie, 20 Ticks ohne Chat: keine 3× dieselbe (aktion, richtung) hintereinander;
     Langeweile im Log steigt und sinkt mindestens einmal; ≥ 1 `erkenntnis` aus `merk`;
     ≥ 5 verschiedene Aktionen über die 20 Ticks.
  4. Chat: Nachricht erscheint ≤ 1 Tick später im Zustandstext (Log), Antwort ≤ 2 Ticks später in
     `chat.jsonl`, beide als `gespraech` in `memory.jsonl`.
  5. Neustart: nach Quit + Start stehen Tick/Position/Blick/Langeweile aus `world.json` wieder im
     Zustandstext; frühere Erinnerungen erscheinen unter `Erinnerung:`; Chatverlauf ist im
     App-Chat; Selbstbild/Eigenschaften aus `self.json` im Zustandstext.
  6. Persönlichkeit: nach ≥ 1 Reflexion ist `self.json` aktualisiert (Listen/Selbstbild) und der
     neue Stand steht im nächsten Zustandstext; Reflexion steht als Zeile in `memory.jsonl`.
  7. Endlos: ≥ 60 Ticks in einem Lauf ohne Absturz; harter Kill (SIGKILL) → Neustart verliert
     höchstens den laufenden Tick.
  8. Beenden: ⌘Q → `stop` → Zustand gespeichert → `pgrep -fl "BlenderMind|llama-server|Blender.app"`
     leer, 3× reproduziert (Blender läuft headless, es gibt kein Blender-Fenster).
  9. DMG: `BlenderMind-8b.dmg` gebaut, App in `/Applications` ad-hoc signiert und startet;
     „Neu beginnen" archiviert `mind/`.
  10. Beobachter: First-Person-Sicht (Augenhöhe, gerader Horizont); WASD bewegt frei mit Kollision;
      Maus-Bewegung schaut um ohne Klicken (Cursor versteckt, keine Schräglage); Esc gibt die Maus
      frei; `observer.json` im Run-Ordner; das Wesen bekommt die Zeile „Beobachter (zweiter
      Charakter, orange): …" in den Zustandstext und sieht die orange Figur im POV-Frame.

## 11. Meilensteine

| M | Inhalt |
|---|---|
| M1 | `mind.py` (Store, merge, retrieve, Langeweile) + Tests |
| M2 | `live.py` (headless: wall-clock-Schleife, `Playback`, Worker-Thread, POV, `live.json`, CONTROL, `--fake-brain`, `--test-ticks`) + `layout.json`-Export + Tests |
| M3 | Chat-Flow, Reflexion, Schema/Prompt/Zustandstext v2 |
| M4 | App-Umbau: SceneKit-Game-Fenster + HUD (Selbst, Chat, Denk-Zeile, Leiste), Pause, Neu beginnen, CONTROL, Server-Watchdog |
| M5 | Bundling/DMG, Abnahme v2, README |

## 12. Risiken

- **Eigeninitiative eines 8B-Modells** ist begrenzt (pendeln, wiederholen): Hebel sind Langeweile-Zeile, Selbst-Vorhaben, Erinnerungen, `merk`, v1-Hinweise; keine Garantie auf „Entdeckergeist". Abnahme prüft nur, dass Verhalten vielfältig genug und Langeweile wirksam sichtbar ist.
- **llama-server-Absturz** (im v1-Benchmark einmal passiert): App-Watchdog startet neu; `live.py` wartet bis 20 s auf `/health` und überspringt den Tick, statt abzubrechen.
- **Zwei Renderer** (Blender-EEVEE fürs Auge, SceneKit für den Beobachter) sehen leicht unterschiedlich aus (Licht, Farben): beide bauen auf denselben `worlddata`-Werten auf, müssen aber nicht pixelgleich sein. `world.blend` wird fürs Auge weiterverwendet; `layout.json` wird per Skript aus `worlddata` erzeugt (Test prüft die Objektliste).
- **Beobachter-Charakter:** läuft nur in der App-Seite (SceneKit, Kollision aus `layout.json`); das Wesen kollidiert nicht mit ihm, und er kann keine Bälle greifen/Türen öffnen. Sein Bild in Blender ist ein einfacher Ersatz-Körper (Kapsel). Maus-Blick braucht ein fokussiertes App-Fenster; ohne Maus (Trackpad) funktioniert er genauso über `deltaX/deltaY`.
- **Kontext:** Bild ~400 Tok + Zustand/Selbst/Erinnerungen ~450 Tok → ~900–1200 Prompt-Tok, passt in `-c 8192`. `merk` + Chat wachsen nur im Store, nicht im Kontext (Retrieval kappt).
- **„Bewusstsein":** wird hier als persistenter Selbst- und Gedächtniszustand verstanden, der das Verhalten prägt — mehr behauptet die Spec nicht.

## 13. Modell & Tempo (Stand 24.12.2026)

- **Standardmodell: Qwen3.5-4B** (Q4_K_M + mmproj-F16, Apache 2.0) statt Qwen3-VL-8B: schneller (p50 im Loop 2,34 s vs 4,49 s), bei gleicher Größe stärker als Qwen3-VL. 2B-Kandidaten (LFM3-VL-2B, Qwen3.5-2B, Qwen3-VL-2B) sind ~1,2 s im Loop, folgen dem Zustandstext aber schlechter (Greif-Schleifen) → nur als Turbo-Build (`35-2b`).
- **Tempo-Hebel:** Systemprompt kompakt (2000 statt 3000 Zeichen) + „denken ≤ 10 Wörter, sagen/notiz/merk meist leer"; `max_tokens` 140 (vorher 300); llama-server `--reasoning off`, `-np 2`, `--cache-reuse 256` (sonst Slot-Wechsel → Prompt-Cache-Miss; Qwen3.5/LFM3 denken sonst englisch).
- **Messung:** `tools/speed_bench.py` (echter Prompt, echtes Bild, echtes Schema, 4–5 Läufe, sauberer Server) + `tools/life_stats.py` (echter Loop); Tabellen in README „Modell & Tempo".
- **Verworfen:** MTP-Speculative-Decoding für Qwen3.5-4B (kein Gewinn), Gemma 4 E4B/E2B (langsamer/ähnlich, schwächeres Deutsch). **Offen:** MLX-Engine (~2–2,5× schneller laut Berichten, braucht Python-MLX-Stack im Bundle).

## 14. Navigation & Affordanzen (v2.3, 24.12.2026)

- **Problem:** Mit „gehen/drehen" müssen kleine Modelle jeden Schritt selbst planen; 4B drehte sich im Kreis („Tisch zentrieren"), statt zum Tisch zu laufen, und der Zustandstext sagte nicht, wo Objekte sind.
- **Fix 1 — `gehe_nach`:** neue Aktion mit `ziel`; `worlddata.find_path` (A* auf 0,5-m-Raster, 8 Nachbarn, kein Ecken-Schneiden, Sichtlinien-Glättung), `act._navigate` läuft bis 9 m/Schritt, `target_points` liefert freie Annäherungspunkte (Tisch 0,58 m vor der Kante, Blick auf die Platte; Bälle 0,55 m; Tür 0,9 m davor), `Playback` folgt dem Pfad in Echtzeit.
- **Fix 2 — `Im Blickfeld`-Zeile:** visible_objects mit Seite (links/Mitte/rechts) und Entfernung; frühere v1-Zeile war beim v2-Umbau entfallen.
- **Fix 3 — Affordanzen:** „Ablegen: JETZT möglich — ablegen ziel=table" (wenn 0,6 m voraus auf der Platte) und „Greifen: JETZT möglich — greifen ziel=…".
- **Fix 4 — Hinweise:** bei 3× drehen in Folge → Hinweis auf gehe_nach; bei „Nicht abgelegt" → Hinweis auf gehe_nach ziel=table + ablegen; bei „Du hältst bereits" → Tisch-Hinweis.
- **Wirkung (12-Tick-Loop mit Kopie des App-Minds, Ball in der Hand, an der Wand):** gehe_nach table 9,0 m → gehe_nach table angekommen → ablegen table „auf dem Tisch abgelegt" → greifen → ablegen ✓. 61-Tick-Endloslauf: 73,9 m, 0 Kollisionen, p50 2,74 s.
