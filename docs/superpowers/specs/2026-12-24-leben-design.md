# BlenderMind v2 — „Leben" Design-Spec

Datum: 2026-12-24 · Status: zur Prüfung · ersetzt den Aufgaben-Betrieb aus v1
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
| **Bleibt** | Hof (`world.blend`, `worlddata`, `geometry`), Aktionsausführung (`act`: gehen/drehen/greifen/ablegen/oeffnen/warten), Auge 448×336 @104° EEVEE, Zustandstext-Bausteine (Raycasts, Greifreichweite, Notizbuch), `Brain` (JSON-Schema, Validierung, llama-server-Client), Hinweise (Hindernis/Wiederholung/Kreis), App-Hülle (Start/Stopp = alles zu), Bundling/DMG |
| **Ändert** | Schleife: Blender **GUI** statt headless; Aktionen laufen **in Echtzeit** ab (Timer, 30 Hz); **kein Tick-Limit**; LLM-Aufruf im Worker-Thread; neues Schema-Feld `merk`; App-UI wird Lebens-Panel + Chat; Zustand wird dauerhaft gespeichert und wiederhergestellt; Stop/Pause per Steuerdatei statt Signal |
| **Entfällt** | Aufgabenauswahl in der App, Aufgaben-Prädikate als Betriebsmodus, Benchmark-Abnahme v1. `tasks.json` bleibt nur als Test-Fixture für Scripted-Tests |

## 3. Architektur (Kernmechanik in einer 6-s-Probe bestätigt)

**Ein Blender-Prozess im GUI-Modus** = Welt + Beobachteransicht.

```
App (SwiftUI)                                   Blender GUI (ein Prozess)
 ─ startet/überwacht/beendet ── llama-server     └─ world.blend sichtbar im EEVEE-Viewport (~60 fps)
 ─ schreibt chat_in.jsonl / CONTROL                 ├─ live.py: bpy.app.timers @30 Hz
 ─ pollt runs/<id>/, mind/  ◄── Dateien ──          │    bewegt Charakter entlang der laufenden Aktion
                                                    │    schreibt world.json (alle ~0,25 s)
                                                    ├─ Worker-Thread: Brain.decide (HTTP, blockiert nur sich)
                                                    └─ Main: POV-Render (bpy.ops.render, ~0,11–0,23 s)
```

- Start: `Blender world.blend -P agent/live.py -- --server URL --mind-dir DIR --run-dir DIR`
  (GUI, mit `--headless` für Tests stattdessen `-b`).
- **Timer (Main-Thread, Intervall 0,016–0,033 s):** Interpoliert die laufende Aktion: Position
  und Blick entlang der Bahn (`act` rechnet die Bahn vor: Endpunkt/Kollision, Zwischenpunkte per
  Fortschritt), setzt Bälle/Tür (`scene.setup_world_objects` mit Zwischenzustand), schreibt
  `world.json` alle ~0,25 s, liest `CONTROL`/`chat_in.jsonl` (nur bei Änderung), startet fällige Ticks.
- **Entscheidungs-Takt:** Ein Tick beginnt, sobald (a) die letzte Aktion abgelaufen ist und
  (b) mindestens `min_tick_s = 1.0` seit dem letzten Tick-Start vergangen ist und (c) kein Tick
  in Arbeit ist und (d) `pause` nicht gesetzt ist. Ablauf eines Ticks: POV rendern → Zustandstext
  bauen → Worker-Thread startet `Brain.decide` (Bild + Text) → Timer läuft weiter (Charakter
  steht/geht) → Ergebnis kommt per `queue.Queue` → validieren (`brain.validate_action`) →
  Aktion als Bahn mit Dauer an die Echtzeit-Wiedergabe übergeben → Log/Memory/Auto-Erlebnisse →
  Langeweile aktualisieren → `world.json` schreiben → (alle 15 Ticks) Reflexion anstoßen.
- **Während das Modell denkt** (2–6 s) bewegt sich der Charakter mit der laufenden Aktion weiter
  oder steht; die Weltansicht friert nie ein.
- **Kontrolle per Datei** `<run>/CONTROL` (eine Zeile): `pause`, `resume`, `stop`. `stop` löst
  Reflexion + Speichern aus, beendet dann Blender sauber (`wm.quit_blender()`). Die App schickt
  bei Stopp/⌘Q `stop`, wartet bis 8 s, danach SIGTERM/SIGKILL (wie v1).
- **Probe (M4 Pro, 24.12.2026):** Timer-Median 46 ms (max 240 ms inkl. Render), POV-Render im
  GUI Median 0,113 s / max 0,229 s, genau 1 Fenster (kein Render-Popup). 30-Hz-Ziel per
  0,016-s-Intervall möglich; die 0,11–0,23 s POV-Pause ist der einzige kurze Hänger, 1× pro Tick.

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

## 9. App (SwiftUI) — Änderungen

- Fenster „BlenderMind": **Links** POV-Bild (so oft wie der Tick es liefert) + Statuszeile
  (Modell, Tick, Latenz) + **Langeweile-Balken** (aus `log.jsonl`/`world.json`) + **Selbst-Panel**
  (Eigenschaften, mag, mag nicht, Interessen, Vorhaben, selbstbild; aus `self.json`). **Rechts**
  oben **Chat** (Verlauf + Eingabefeld + Senden), darunter der **Denk-Log** (wie v1).
  **Unten:** Start/Stopp · Pause/Weiter · „Weltansicht zeigen" (holt das Blender-Fenster nach
  vorn) · „Neu beginnen" (Rückfrage) · Modell-Picker (8b/4b, soweit gebündelt) · Status.
- Start wie v1, aber Blender **ohne `-b`**, mit `-P agent/live.py` und `--mind-dir`; App legt
  `mind/` an, falls nicht vorhanden; `run-dir` = `runs/<ts>-leben` (Logs/Frames je Sitzung).
- Pause/Weiter schreiben `CONTROL` (`pause`/`resume`). Stopp/⌘Q: `stop` schreiben, bis 8 s auf
  Blender-Ende warten (er speichert + reflektiert), danach SIGTERM→SIGKILL wie v1; Serverende wie v1.
- **Server-Watchdog (neu):** stirbt `llama-server` unerwartet, startet die App ihn neu
  (max. 3× in Folge, 2 s Abstand) und vermerkt es in `server.log`/Statuszeile; `live.py` wartet
  bei HTTP-Fehlern bis 20 s auf `/health` und setzt den Tick fort (kein Absturz der Episode).
- Chat senden: Zeile an `chat_in.jsonl`; Chat-Verlauf zeigt sofort die eigene Nachricht (grau),
  die Antwort erscheint, wenn `chat.jsonl` sie enthält.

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
- **GUI-Probe (`tools/probe_gui.py`, manuell):** Timer-Median ≤ 60 ms, POV-Render ≤ 0,3 s — schon
  gelaufen (Werte §3), bleibt als Werkzeug.
- **Abnahme v2 (alle Punkte):**
  1. Doppelklick auf `/Applications/BlenderMind.app`: App + Blender-Fenster mit Hof, erster Tick
     ≤ 60 s, Charakter bewegt sich sichtbar; Maus-Orbit im Viewport funktioniert (Stichprobe).
  2. Flüssigkeit (aus `live_log.jsonl`): Timer-Median ≤ 60 ms in einem 30-s-Fenster; POV-Render
     ≤ 0,3 s, 1× pro Tick.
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
     leer, 3× reproduziert.
  9. DMG: `BlenderMind-8b.dmg` gebaut, App in `/Applications` ad-hoc signiert und startet;
     „Neu beginnen" archiviert `mind/`.

## 11. Meilensteine

| M | Inhalt |
|---|---|
| M1 | `mind.py` (Store,merge,retrieve, Langeweile) + Tests |
| M2 | `live.py` (GUI-Timer, Echtzeit-`Playback`, Worker-Thread, POV, `world.json`, CONTROL, headless + Fake-Brain) + Tests |
| M3 | Chat-Flow, Reflexion, Schema/Prompt/Zustandstext v2 |
| M4 | App-Umbau (Selbst-Panel, Chat, Pause, Neu beginnen, Blender-GUI, CONTROL, Server-Watchdog) |
| M5 | Bundling/DMG, Abnahme v2, README |

## 12. Risiken

- **Eigeninitiative eines 8B-Modells** ist begrenzt (pendeln, wiederholen): Hebel sind Langeweile-Zeile,
  Selbst-Vorhaben, Erinnerungen, `merk`, v1-Hinweise; keine Garantie auf „Entdeckergeist".
  Abnahme prüft nur, dass Verhalten vielfältig genug und Langeweile wirksam sichtbar ist.
- **llama-server-Absturz** (im v1-Benchmark einmal passiert): App-Watchdog startet neu; `live.py`
  wartet bis 20 s auf `/health` und überspringt den Tick, statt abzubrechen.
- **GUI-Hänger durch POV-Render** (0,11–0,23 s, 1×/Tick): nur bei der Wiedergabe des Charakters
  sichtbar; alternative Verkleinerung (336×252) bleibt offen, wenn es stört.
- **Blender-Fenster ist editierbar:** Der Beobachter kann versehentlich Objekte verschieben.
  Kollision/Logik hängen an `worlddata`-Konstanten, nicht an der Szene — die Simulation bleibt
  korrekt; README sagt „nicht speichern".
- **Kontext:** Bild ~400 Tok + Zustand/Selbst/Erinnerungen ~450 Tok → ~900–1200 Prompt-Tok, passt
  in `-c 8192`. `merk` + Chat wachsen nur im Store, nicht im Kontext (Retrieval kappt).
- **„Bewusstsein":** wird hier als persistenter Selbst- und Gedächtniszustand verstanden, der das
  Verhalten prägt — mehr behauptet die Spec nicht.
