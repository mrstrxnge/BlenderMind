> Historical design. Use the current [A–Z scope](../../VISION_I_Z.md) for implementation decisions. [Current documentation](../../README.md) · [Open work](../../TODO.md)

# v5 — Pino-Prinzip (24.12.2026)

Vorbild: **Pino** (pinos.world) — autonome KI-Kiwi in 3D-Browser-Städtchen, Creator @3eyes.iii.
Recherche-Quellen: pinos.world/facts · /brain · /memories · blog.2040.ai/323 · marty.dk („I bought art from an AI bird").

## Was Pino macht (übernommen)
1. **Moves statt Einzelaktion**: Alle paar Minuten wählt das Modell 1–3 Züge aus dem Aktionsset + Begründung in eigenen Worten; restliche Züge kommen automatisch dran. → BlenderMind: `aktion` + `plan` (0–2 Folgezüge als kurze Texte, z. B. `["gehe_nach zelt_1", "drehen 90 0.5"]`; Warteschlange, Ausführung ohne Modellaufruf, `quelle: queue`).
2. **Bedürfnisse ohne Modell**: „The model doesn't decide his needs and feelings" — Druck/Stimmung werden sekündlich von der Welt berechnet. → `agent/pino.py`: Müdigkeit, Neugier, Gesellschaft, Ausdruck, Ruhe (0..1), Drift pro Sekunde + Ereignisse (neue Zelle −Neugier, Chat −Gesellschaft, malen −Ausdruck, warten senkt Müdigkeit/Ruhe); Zeile „Bedürfnisse: … — stärkster Drang: …" im Zustandstext.
3. **Angebot**: Welt nennt 2–3 passende Züge zum stärksten Drang („Angebot: …").
4. **Autopilot**: Wenn nichts Neues passiert (kein Chat, keine neuen Objekte/Zellen, Langeweile < 70) und der letzte Zug `warten`/`malen` war, läuft der Zug weiter — **kein Modellaufruf** (max. 25 Runden ≈ 100 s, dann wieder Modell). → `pino.autopilot_ok`, `quelle: autopilot`, Logfeld `quelle` + `beduerfnisse`.
5. **Hobby + Fähigkeiten**: `malen` (mit `motiv`) erzeugt ein deterministisches abstraktes PNG (`agent/art.py`, reines Python) in `mind/kunst/tick_XXXXX_<motiv>.png`; Fähigkeiten (malen/erkunden/navigation/reden, 0..1) wachsen mit Übung und stehen im Zustandstext; `self.json` speichert `beduerfnisse`, `faehigkeiten`, `kunst`, `kunst_zuletzt`.
6. **Fallback**: Modellfehler → warten (wie bisher); danach greift ggf. Autopilot.
7. **Rolle**: „kleiner Bewohner" statt „kleiner Roboter" (Figur ist Worker_Male).

## Nicht übernommen (bewusst)
- Echte-Geld-Loop (Shop/Prints/Bounties/Stripe/Token) — braucht menschliche Produktion/Versand; später denkbar (Kunst-Dateien sind da).
- Charaktersheet-Umschreiben im Schlaf, Bibliothek, Websites, zweite Agentin, dauerhaftes 24/7-Browser-Deployment (BlenderMind bleibt lokale macOS-App).

## Schema/Prompt
`ACTION_SCHEMA`: + `motiv` (string), + `plan` (array of string); enum +`malen`. Parser `_parse_move_str` („aktion [ziel|motiv] [richtung] [dauer]"); ungültige Einträge → Warnung/übersprungen; `gehe_nach` ohne gültiges ziel → warten.
Prompt: Beispiel mit `plan: [str]`, Regeln für `malen`, „Bedürfnisse"/„Angebot" erklärt.

## Tests
`tests/test_pino.py` (Needs, Angebot, Autopilot-Regel, Fähigkeiten, Schema plan/motiv, PNG-Maler, Mind-Persistenz, Zustandszeilen); `test_live_blender.test_pino_queue_and_autopilot` (4 Ticks: modell → queue → autopilot → autopilot). Pure 90 OK · Live-Blender 7 OK · Scene 6 OK.

## Echter Lauf (Qwen3.5 4B, 10 Ticks)
Tick 1 modell `gehe_nach huette` + plan `["drehen 90 0.5", "warten 2"]` → Tick 2 queue drehen → Tick 3 queue warten → Tick 4–10 autopilot; 9,0 m, 0 Kollisionen, 1 Modellaufruf statt 10, latency 5,02 s, Render p50 179 ms.
