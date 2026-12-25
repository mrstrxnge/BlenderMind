> Historical engineering report. Results apply to the stated test conditions. [Current documentation](README.md) · [Open work](TODO.md)

# Phase 2A — Inferenzstabilität: Diagnose & Befund

**Datum:** 25.12.2026 · **Auftrag:** Fehler `LLM-Antwort unbrauchbar (Unterminated string)` untersuchen, Fehlerklassen einführen, defekte Antworten von Gedächtnis/Persönlichkeit entkoppeln, nur nachweisbare technische Fehler beheben, keine pauschalen Sampling-Änderungen.

## 1. Datenlage (vor Phase 2A)

- Run `1798203550-leben` (Map_200x200, Modell **user:qwen3vl-8b-q4.gguf**): **12 von 49 Ticks** mit `llm_fehler` (24,5 %), alle **aufeinanderfolgend Tick 286–297**; Tick 298 antwortete wieder normal.
- 11× `BrainError: LLM-Antwort unbrauchbar nach 2 Versuchen: Unterminated string starting at: line 1 column 12 (char 11)` (= JSON beginnt mit `{"denken": "` und bricht mitten im String ab).
- 1× `HTTP Error 503: Service Unavailable` (Tick 297).
- Zusätzlich im selben Zeitfenster: **2× `reflexion_fehler`** (`JSONDecodeError: Unterminated string starting at: line 2 column 22 (char 23)`) bei t≈219 s und 239 s — also **auch Text-only-Anfragen** (ohne Bild) brachen ab.
- Logs der alten Fehlschläge: `out_tokens=0`, `prompt_tokens=0`, `latency_s=0.0` (Statistik wurde erst nach erfolgreichem Parsen gelesen); `finish_reason`, `usage`, tatsächlicher Antworttext wurden **nicht** gespeichert. Eine exakte Attribution ist aus Altlogs daher nicht möglich.

## 2. Server-Log & Reproduktion

- `runs/1798203550-leben/server.log`: Task-Nummern/Timeline zeigen **zwei Server-Instanzen**: die Aufgaben 0…4159 laufen bis 4:21 min; nach dem 503 um Tick 297 wurde der Server neu gestartet (die Datei wird bei jedem Serverstart überschrieben). Die Fehlschläge 286–296 tauchen im erhaltenen Log **nicht** auf → sie gehören zur alten Instanz, deren Log überschrieben wurde.
- Einordnung der Fehler (verfügbare Daten):
  - 11× `invalid_json` (Teilstring `{"denken": "`, 2 Versuche je Tick; wahrscheinlich abgeschnittene Completion — `finish_reason` nicht überliefert, daher **nicht** als `output_truncated` gesichert).
  - 1× `transport_error` (HTTP 503).
  - 2× `invalid_json` bei Reflexion (Text-only).
- **Reproduktion mit frischem Server** (gleiche llama-server-Argumente wie die App: `-ngl 99 -c 8192 --no-warmup -np 2 --cache-reuse 256 --reasoning off`, Qwen3-VL 8B Q4 + mmproj): dieselben Zustandstexte + Bilder der Ticks 286, 290, 298 → alle drei Antworten **gültiges JSON**, `finish_reason=stop`, 436/345/503 Completion-Tokens, 13–19 s. Kein Hinweis auf Kontextüberlauf (Prompt 2 752–2 910 Tokens bei 4 096 Tokens pro Slot), kein Tokenlimit-Effekt (max_tokens 1000), kein Bilder-Parsingfehler.
- **Schlussfolgerung:** Die Fehler stammen sehr wahrscheinlich aus einem **degenerierten llama-server-Prozess** (lange laufende Instanz, 2 parallele Slots, Multimodal), der ~3 Minuten lang abgeschnittene Completionen lieferte (erst Bild-, dann auch Textanfragen), anschließend 503 und durch Neustart behoben wurde. Der exakte Server-Bug ist mit Altlogs nicht beweisbar; die neue Diagnostik erfasst beim nächsten Auftreten `finish_reason`, `usage`, `max_tokens`, Antwortkopf/-fuß, Reasoning-Länge und Versuch.

## 3. Umsetzung

**`agent/brain.py`**
- Fehlerklassen: `output_truncated | invalid_json | schema_violation | empty_response | reasoning_overflow | context_overflow | transport_error | timeout | unknown`.
- `BrainError` trägt `diag` (Fehlerklasse, Fehlertext, Versuch, Modell, `max_tokens`, `temperature`, `finish_reason`, `prompt_tokens`, `completion_tokens`, `tok_per_s`, `elapsed_s`, `content_chars`, `content_head/-tail`, `reasoning_chars`, `message_keys`, `request_has_image`). Auch erfolgreiche `decide`-Antworten liefern `llm_diag`.
- Klassifikation deterministisch aus vorhandenen Daten: leere Antwort + Reasoning → `reasoning_overflow`; `finish_reason=length` → `output_truncated`; JSON-Fehler → `invalid_json`; Validierungsfehler → `schema_violation`; HTTP 400 mit Kontext-Stichwort → `context_overflow`; 5xx/Verbindung → `transport_error`; Timeout → `timeout`.
- `reflect()` / `memory_update()` werfen `BrainError` mit `.diag`.
- **Ein konkreter technischer Fix:** Bei nachweisbarer Abschneidung (`finish_reason=length` → `output_truncated`) erhält der 2. Versuch mehr Ausgabebudget (`min(1600, 1,5×max_tokens+100)`). Keine Änderung an Temperatur, Top-p, Repeat-Penalty oder Prompts; der bestehende Wiederholungshinweis bleibt.
- `classify_error_text()` ordnet alte Fehlertexte (vor 2A) nachträglich grob zu.

**`agent/live.py`**
- `_decide_worker`/`_reflect_worker`/`_memory_worker` geben `diag` mit.
- Log-Einträge erhalten `llm_fehler_art`, `llm_diag` (auch bei Erfolg); `llm_fehler` bleibt.
- Fehlerpfad unverändert nur `warten` + Cooldown: **keine Erinnerung, kein Erlebnis, keine Chat-Antwort, keine Persönlichkeitsänderung** aus defekten Antworten.
- `reflexion_fehler`/`handoff_fehler`-Events enthalten `art` und `finish_reason`.

**`agent/runsummary.py` / `agent/cognitionreport.py`**: `llm_fehler_by_class` in Run-Summary und Report (Altlogs per Textklassifikation).

**Tests:** `tests/test_phase2a.py` (10 Tests, lokaler Mini-HTTP-Server): Erfolgs-Diag, `invalid_json`→Retry-Hinweis, `output_truncated` mit Budgeterhöhung, `reasoning_overflow`, `empty_response`, `schema_violation`, 503/400-Kontext, Reflect-/Memory-Diag, Alttext-Klassifikation, Fehleraggregation. Alle grün.

## 4. Befundbaseline (Run 1798203550, neue Zählung)

`invalid_json` 11 · `transport_error` 1 · `output_truncated` 0 (Altlog ohne finish_reason) · `unknown` 0; `reflexion_fehler` 2 (invalid_json). Übrige Runs: 0 Fehler.

## 5. Offene Punkte / Empfehlung

1. Nächste Läufe mit neuer Diagnostik beobachten: Wenn `invalid_json` mit `finish_reason=stop` und kleinem `content_chars` erneut in Serie auftritt → Server-Instanz-Degradation bestätigt; dann gezielt testen (Lab, nicht parallel zu Memory-Experimenten): `-np 1` statt `-np 2` und/oder `--cache-reuse` entfernen (wird bei Multimodal laut Serverwarnung ohnehin deaktiviert), sowie Watchdog-Idee „Neustart nach N aufeinanderfolgenden Inferenzfehlern".
2. Keine Sampling-Änderungen vorgenommen.
