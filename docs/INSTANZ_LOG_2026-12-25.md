> Historical session record. Observations apply to this run only. [Current documentation](README.md) · [Open work](TODO.md)

# Instanz-Log & Analyse — BlenderMind (laufende Instanz)

Erstellt: 25.12.2026 11:19 · Karte: **Creek_Fixed** · Sitzung: `1798193603-leben`
Zeitraum: 11:13:45 – 11:18:39 (293 s) · Ticks: **31**

## 1. Chronologischer Log

| Tick | Zeit | Quelle | Aktion | Ergebnis | denken / Motiv | lat. | Tokens |
|---|---|---|---|---|---|---|---|
| 1 | 11:13:45 | modell | gehen | gehen 2.0 s → 2.4 m gelaufen, nicht kollidiert | Ich sehe ein Haus und will dorthin gehen. | 4.8s | 1505/114 |
| 2 | 11:13:47 | queue | drehen | gedreht auf 90°. |  | – | – |
| 3 | 11:13:48 | queue | zu_beobachter | 3.6 m Richtung Ziel gelaufen, noch 12.8 m. |  | – | – |
| 4 | 11:13:59 | modell | gehen | gehen 2.0 s → 2.4 m gelaufen, nicht kollidiert | Ich bin neugierig und will weiter schauen. | 3.3s | 1637/110 |
| 5 | 11:14:02 | queue | drehen | gedreht auf -90°. |  | – | – |
| 6 | 11:14:03 | queue | zu_beobachter | 2.4 m Richtung Ziel gelaufen, noch 8.7 m. |  | – | – |
| 7 | 11:14:12 | modell | gehen | gehen 2.0 s → 2.4 m gelaufen, nicht kollidiert | Ich will zur Wasserstelle, da ist es ruhig. | 3.4s | 1661/112 |
| 8 | 11:14:14 | queue | drehen | gedreht auf 0°. |  | – | – |
| 9 | 11:14:15 | queue | zu_beobachter | 3.6 m Richtung Ziel gelaufen, noch 3.9 m. |  | – | – |
| 10 | 11:15:19 | modell | warten | gewartet. | ⚠ LLM-Fehler: BrainError: LLM-Antwort unbrauchbar nach 2 Versuchen: Unterminated | – | – |
| 11 | 11:15:57 | modell | zu_beobachter | Am Ziel angekommen (1.0 m). | Der Beobachter ruft mich, ich muss antworten. | 4.0s | 1759/140 |
| 12 | 11:16:00 | queue | zu_beobachter | Am Ziel angekommen (1.0 m). |  | – | – |
| 13 | 11:16:03 | queue | warten | gewartet. |  | – | – |
| 14 | 11:16:35 | modell | gehen | gehen 2.0 s → 2.4 m gelaufen, nicht kollidiert | Ich bin müde, aber neugierig. Ich will weiter schauen. | 3.3s | 1648/114 |
| 15 | 11:16:37 | queue | drehen | gedreht auf -45°. |  | – | – |
| 16 | 11:16:38 | queue | warten | gewartet. |  | – | – |
| 17 | 11:17:13 | modell | drehen | gedreht auf 45°. | Ich bin neugierig und will mehr sehen. | 3.6s | 1659/120 |
| 18 | 11:17:15 | queue | gehen | gehen 2.0 s → 2.4 m gelaufen, nicht kollidiert |  | – | – |
| 19 | 11:17:17 | queue | warten | gewartet. |  | – | – |
| 20 | 11:17:29 | modell | drehen | gedreht auf 90°. | Ich sehe ein Haus, das muss ich erkunden. | 3.2s | 1708/115 |
| 21 | 11:17:30 | queue | gehen | gehen 2.0 s → 2.4 m gelaufen, nicht kollidiert |  | – | – |
| 22 | 11:17:32 | queue | warten | gewartet. |  | – | – |
| 23 | 11:17:41 | modell | gehen | gehen 2.0 s → 2.4 m gelaufen, nicht kollidiert | Ich bin neugierig und will weiter schauen. | 3.0s | 1696/82 |
| 24 | 11:17:43 | queue | drehen | gedreht auf 180°. |  | – | – |
| 25 | 11:17:44 | queue | zu_beobachter | 3.6 m Richtung Ziel gelaufen, noch 2.2 m. |  | – | – |
| 26 | 11:17:55 | modell | warten | gewartet. | Ich bin müde, aber ich will das Wasserrad genauer ansehen. | 3.9s | 1702/134 |
| 27 | 11:17:55 | queue | drehen | gedreht auf 0°. |  | – | – |
| 28 | 11:17:56 | queue | gehen | gehen 2.0 s → 2.4 m gelaufen, nicht kollidiert |  | – | – |
| 29 | 11:18:36 | modell | gehen | gehen 2.0 s → 2.4 m gelaufen, nicht kollidiert | Ich will weiterlaufen, um mehr zu sehen. | 3.6s | 1736/110 |
| 30 | 11:18:38 | queue | drehen | gedreht auf 90°. |  | – | – |
| 31 | 11:18:39 | queue | zu_beobachter | 3.6 m Richtung Ziel gelaufen, noch 2.8 m. |  | – | – |

## 2. Chat

- `2026-12-25T11:14:42` **beobachter**: hallo
- `2026-12-25T11:15:57` **wesen**: Hallo! Ich bin gerade hier, wo ist dein Ort?
- `2026-12-25T11:19:09` **beobachter**: ich stehe hier auf der grünen wiese

## 3. Kennzahlen

- Modellzüge: **11** (davon 1 mit LLM-Fehler) · Queue-Züge (plan, ohne LLM): **20**
- Aktionen: {'gehen': 9, 'drehen': 9, 'zu_beobachter': 7, 'warten': 6}
- Gelaufen: 42.0 m · Kollisionen: 0 · neue Zellen: 13 · Latenz Modellzüge: 4.8s, 3.3s, 3.4s, 4.0s, 3.3s, 3.6s, 3.2s, 3.0s, 3.9s, 3.6s
- Bedürfnisse am Ende: {"muedigkeit": 0.322, "neugier": 0.438, "gesellschaft": 0.425, "ruhe": 0.416}
- FPS (cadence): Median 17.8 Hz, Minimum 0.0 Hz, Anteil <20 Hz: 50 %
- Erinnerungen: 21 {'erlebnis': 13, 'gespraech': 3, 'erkenntnis': 3, 'reflexion': 2}
- Selbstbild: „Ich bin ein neugieriger kleiner Bewohner, der gern lange Wege macht und neue Orte entdeckt.“ · mag: [] · mag nicht: [] · Interessen: ['neue Ecken erkunden', 'mit dem Beobachter sprechen']

## 4. Analyse

### Was gut ist

1. **Bildbasierte Entscheidungen funktionieren und sind geerdet.** Z. B. Tick 1 „Ich sehe ein Haus“, Tick 7 „Ich will zur Wasserstelle“ — das POV-Bild (Tick 7) zeigt tatsächlich Haus, Bach, Wasserrad und Brücke; die Aussagen passen zum Bild (keine Orts-Halluzination gefunden).
2. **Saubere Bewegung:** 0 Kollisionen bei 31 Zügen (42.0 m gelaufen), alle Wege kamen ans Ziel („Am Ziel angekommen“), Laufen exakt 2,4 m/Zug; `zu_beobachter` traf den Beobachter punktgenau (1,0 m).
3. **Günstige Aufruf-Ökonomie:** 31 Ticks mit nur 11 Modellaufrufen (20 Queue-Ticks aus `plan` waren gratis); ~1.500–1.750 Prompt-Tokens, 80–140 Output-Tokens, Latenz 3,0–4,8 s pro Zug.
4. **Chat kommt an und wird umgesetzt:** Auf „hallo“ antwortete sie und lief auf `zu_beobachter` zielgerichtet zum Beobachter; die Chat-Nachricht stand sichtbar im Zustand („Chatverlauf“).
5. **Gedächtnis/Selbstbild arbeitet:** 21 Erinnerungen ({'erlebnis': 13, 'gespraech': 3, 'erkenntnis': 3, 'reflexion': 2}), Reflexion entstand („Ich bin zum Ziel des Beobachters gelangt …“), Erkenntnis gelernt („Wasserrad ist cool“), Erinnerungen an neue Ecken; Selbstbild/Interessen/Vorhaben konsistent.
6. **POV-Rendering zuverlässig:** Bilder nur bei Modell-Ticks (12 PNGs), low-poly Szene mit blauem Bach, Schatten etc.; ~50 fps im Leerlauf.

### Was noch ausbaufähig ist

1. **Chat-Antwort dauert ~75 s** („hallo“ 11:14:42 → Antwort 11:15:57). Ursachen: Chat wartet auf den nächsten regulären Tick („due“); danach scheiterte der erste Aufruf an abgeschnittenem JSON (Retry nötig).
   - Fix A: offene Chatfrage sofort auslösen (nächster Tick ohne Tank-Pause).
   - Fix B: Qwen3.5-Denkmodus abschalten (`chat_template_kwargs: {"enable_thinking": false}` wie in `foundation_model.py`) oder Chat-`max_tokens` auf ≥220 — genau der Fehler „Unterminated string“ (Tick 10) kommt vom Reasoning, das das JSON-Zeitbudget auffrisst.
2. **Antwortqualität:** „Hallo! Ich bin gerade hier, wo ist dein Ort?“ ist schief (auf „hallo“). Die Reflexion schrieb das später sogar fest („…habe ihm nach seinem Ort gefragt“).
   - Fix: Antwortprompt präzisieren („antworte direkt auf die Nachricht, 1–2 Sätze, keine Gegenfrage nach dem Ort des Beobachters“) + Fewshot (`hallo` → `Hallo! Schön, dass du da bist.`), und die Reflexion aus dem Chat nicht die Gegenfrage nacherzählen lassen.
3. **Pläne hängen fast immer `zu_beobachter` an:** 6 von 7 `zu_beobachter`-Zügen kamen aus Plänen, selbst ohne Chat („Ich sehe ein Haus und will dorthin“ → plan `[drehen 90, zu_beobachter 3]`). Dadurch dreht sich ein großer Teil der Aktionen um den Beobachter; 20 von 31 Ticks waren Queue-Ticks.
   - Fix: `zu_beobachter` nur zulassen, wenn eine Chat-/Gesellschafts-Aufgabe offen ist (serverseitig filtern oder Plan-Beispiele neutral halten `[drehen 45, gehen 0 2]`).
4. **Lange Pausen zwischen Modellzügen (30–40 s, einmal 64 s) ohne Beschäftigung:** In der Lücke passiert nichts (1,8 % CPU); der deterministische Autopilot/Frontier-Lauf ist noch nicht aktiv.
   - Fix: Autopilot (A*-Explore/rest deterministisch) auch tagsüber als Lückenfüller einsetzen; LLM nur bei Ereignis/Neugier/Bedürfnis-Anlass.
5. **FPS-Dips während Modellaufruf:** cadence fällt von ~50 Hz auf 3–16 Hz (z. B. Tick 10, 23, 26), weil `decide`/Render den Frame blockieren.
   - Fix: Modellaufruf asynchron vom Render-/Kamera-Thread entkoppeln; Entscheidung erst im nächsten Free-Frame anwenden.
6. **LLM-Fehlerrate 9 % (1 von 11 Aufrufen unbrauchbar)** — ausgelöst durch abgeschnittene JSON-Antwort; jeder Fehler kostet 2 Aufrufe + Fallback-Tick.
   - Fix s. 1B; zusätzlich `max_tokens` für Chat/Plan 180–240 und Retry mit höherem Budget.
7. **Gedächtnis nicht gepflegt an „mag/mag nicht“:** Trotz Erkenntnis „Wasserrad ist cool“ bleibt `mag: []`; der Zustandstext zeigt „magst: — · Vorhaben: —“, obwohl `self.json` Vorhaben enthält (Text wirkt aus älterem Stand).
   - Fix: Erkenntnisse in `mag`/`mag`-Listen übernehmen und Zustandstext aus demselben `self.json` bauen.
8. **Zustandstext ist lang** (~1.500–1.750 Tokens): Boden-Abstände (5 Werte) + Erinnerungen + Beobachter-Hinweis („plane weitere zu_beobachter-Züge“) wiederholen sich in jedem Prompt. Kürzen (z. B. 3 statt 5 Abstände, Erinnerungen nur neue) senkt Latenz & Token.
9. **Kein sichtbarer Langfrist-Motor:** `beduerfnisse` driftet langsam (Müdigkeit 0.26→0.30 in 4 min), aber Entscheidungen folgen v. a. dem Bild; `scores` (`explore 0.37 / rest 0.40`) werden nur als Fallback genutzt — Bedürfnisse steuern zu wenig.

## 5. Empfehlung (Reihenfolge)

1. Chat sofort auslösen + `enable_thinking: false` (schnelle Antwort, keine abgeschnittenen JSONs).
2. Antwortprompt + `zu_beobachter`-Planfilter (Qualität und Verhalten).
3. Lückenfüller-Autopilot mit A* (mehr Erkundung, weniger Leerlauf).
4. Entscheidung asynchron (FPS stabil), Zustandstext kürzen, `mag`-Pflege.

