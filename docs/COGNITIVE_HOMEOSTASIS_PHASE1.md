> Historical engineering report. Results apply to the stated test conditions. [Current documentation](README.md) · [Open work](TODO.md)

# Cognitive Homeostasis — Phase 1: Technischer Bericht

**Datum:** 25.12.2026 · **Umfang:** nur Phase 1 (Beobachten/Messen) gemäß Architekturentscheidung.
**Keine** Verhaltensänderung: keine Habituation, keine Dedupe-Eingriffe, keine neuen Retries, keine Persönlichkeits- oder Sampling-Änderungen. Keine zusätzlichen LLM-Aufrufe.

---

## 1. Tatsächlich vorgenommene Änderungen

### 1.1 Herkunftsmetadaten (Code-gesetzt, nie LLM)
- Jeder neue Gedächtniseintrag bekommt `origin`, `epistemic_status`, `evidence_refs`, `legacy_inferred` — **getrennt** nach „woher" und „wie bestätigt":
  - `origin`: `world | body | perception | action_result | statement_other | statement_self | reflection | hypothesis | summary | unknown`
  - `epistemic_status`: `confirmed | unconfirmed | hypothesized`
  - `evidence_refs`: Liste konkreter Ereignisse (z. B. `{"kind": "chat_message", "von": "beobachter", "tick": 42}`), leer wo keine.
- Ableitung aus dem Schreibpfad (Default-Mapping, `agent/provenance.py`): `erlebnis→world/confirmed`, `exploration→action_result/confirmed`, `erkenntnis→hypothesis/hypothesized`, `reflexion→reflection/unconfirmed`, `gespraech "Beobachter: …"→statement_other`, `gespraech "Ich: …"→statement_self`, `konsolidiert|beziehung→summary`.
- **`merk` wird NICHT mehr stillschweigend als „Erkenntnis" bestätigt:** `art` bleibt aus Kompatibilitätsgründen `erkenntnis`, aber `origin=hypothesis`, `epistemic_status=hypothesized`, `evidence_refs=[]` — keine automatische Beförderung (v1).
- Konkrete Belege werden nur für echte Ereignisse gesetzt: neue Zelle (`cell_entered`), Chatnachricht (`chat_message` mit Absender), Exploration (`action_result`). Neu geschriebene Einträge: `legacy_inferred=false`.
- **Altprofile:** Beim Laden werden fehlende Metadaten ergänzt (idempotent): abgeleitete Herkunft, `epistemic_status` nie `confirmed` (also `hypothesized` nur bei `hypothesis`, sonst `unconfirmed`), `legacy_inferred=true`, `evidence_refs=[]` (keine erfundenen Belege/Ereignisverknüpfungen). Texte, `art`, `id`, `tick` bleiben unverändert; Datei wird nur bei tatsächlicher Änderung atomar neu geschrieben; zweiter Load ändert nichts (Byte-Vergleich im Test).
- **Einfluss auf Retrieval/Prompt: keiner.** `retrieve()`/`memory_lines()`/Reflexion/Handoff/Konsolidierung ignorieren die neuen Felder (Zusatz dokumentiert in §1.7).

### 1.2 Ähnlichkeitsfunktionen + Bedeutungs-Guards (`agent/similarity.py`, pur)
- Normalisierung (casefold, Umlaute ausgeschrieben, Satzzeichen→Leerzeichen), Content-Tokens/Stopwörter, Token-Jaccard, Zeichen-Trigramm-Kosinus, `opener`, `numbers`, `entities`.
- `compare_claims(a, b)` → Scores + Guards: **Verneinung**, **Zeitbezug** (Vergangenheit/Gegenwart), **Absicht vs. Erlebnis**, **Zahlen**, **Entitäten**. `same_claim` nur wenn ähnlich UND kein Guard – **im Zweifel False** (beide behalten). Kein Modell, keine Embeddings.
- `echo_similarity` (stilistische Wiederholung für den Monitor) und `prompt_similarity` (Anlass-Vergleich).

### 1.3 Passiver Loop-Monitor (`agent/loopmonitor.py`, pur)
- Beobachtet zwei Ströme: veröffentlichte **Chat-Antworten** und **Selbstaussagen** (`merk`, Reflexions-`zusammenfassung`).
- Klassifikation mit fester Priorität: `opening_loop` (gleicher Satzanfang ≥ 3× bei unterschiedlichem Anlass), `echo_loop` (Antwort ≈ früherer Antwort, anderer Anlass), `theme_fixation` (Thema in ≥ 3 der letzten 5 eigenen Aussagen), `legit_repeat` (gleicher/ähnlicher Anlass → **kein** Loop), `normal`.
- **Nur Protokoll** (`loop_events.jsonl` im Run-Ordner + `evt=loop_monitor` in `live_log.jsonl`, nur bei Loop-Typen): enthält `tick`, `stream`, `source`, `text_head`, `opener`, `types`, `classification`, `is_loop`, Scores, `theme_tokens`. Keine Wortverbote, keine Blacklist, kein Eingriff. Seed aus `mind.chat`, damit Neustarts die Vorgeschichte kennen.

### 1.4 Kontextquellen-Audit (`agent/contextaudit.py`, pur)
- Misst **jeden Modellzug**: Zeichen & geschätzte Tokens je Kanal (`self, handoff, remarkable, memory, chat_history, chat_current, needs, observer, task, episodes, simulation, delta, hint, notebook, recent`, plus `core` als Rest) relativ zu `len(state_text)`; Budget-Ampel gegen `budget_tokens_est` (1400); **kanalübergreifende Redundanz** (Textbeobachtungen aus Memory/Handoff/Remarkable/Selbst gegen Chatverlauf/aktuelle Nachricht usw., mit `same_claim`/Guard-Gründen); welche **Memory-IDs** und welche **Remarkable-Einträge** tatsächlich im gesendeten Zustand waren.
- Tokens sind ausdrücklich als **Schätzung** gekennzeichnet: `"token_estimate_method": "chars/4 (Schätzung, kein Tokenizer)"`; nichts wird als exakt gemessen ausgegeben.
- Ablage: volle Datensätze in `context_audit.jsonl`; Kurzform je Tick in `log.jsonl` unter `ctx_audit`.
- **`served_count` wird (noch) nicht in Memories geschrieben** — nur Read-only-Zählung im Audit (`memory_ids_served`, `remarkable_served`). Keine Mutation von Retrieval-Metadaten, keine DELTA-Signatur-Änderung (DELTA exakt wie vorher; Signatur betrifft nur übermittelten Text).

### 1.5 ChatGate: Eingriffe protokollieren (Verhalten unverändert)
- `ChatGate` führt jetzt `events` mit: `tick`, `original` (Originalantwort des Modells), `kind` (`generic | exact_repeat | empty`), `action` (`discard_retry | published | published_after_max_tries | no_answer`), `try`, `retries`, `published`, `pending_prompt`, `tries_state`.
- Ablage: `chat_gate.jsonl` im Run-Ordner + je Tick in `log.jsonl` (`chat_gate`), `drain_events()`.
- **Filterlogik, 3-Versuche-Regel, `GENERIC`-Liste und `_norm` sind unverändert.** Leeres `sagen` bei offener Nachricht erzeugt neu ein reines Log-Ereignis (`empty/no_answer`); Verhalten (Pending bleibt offen) wie zuvor.
- Altbestand-Problem damit geschlossen: bisher war nicht rekonstruierbar, welche Antworten das Gate verworfen hat. Ein *vollständig ungefilterter* Modus ist **nicht** Teil von Phase 1 (Phase 5).

### 1.6 Zentrale Cognitive Policy + Run-Snapshot (`agent/policy.py`)
- Versionierte Policy (`config`-Defaults im Code, `--policy`-Datei, `--preset baseline|dedupe|homeostasis|active`), tiefes Merge mit Tippfehler-Schutz, `sha256`.
- Jeder Run schreibt `policy_snapshot.json` (volle Policy + Preset + Hash).
- **Phase 1 wirksam:** `similarity.*` (Schwellen des Monitors), `loop_monitor.enabled/streams`, `context_audit.enabled/budget_tokens_est/duplicate_threshold`.
- **Noch nicht wirksam (Phase 2–5, nur dokumentiert):** `dedupe`, `habituation` (inkl. zeitlicher Erholung `recovery_half_life_ticks`), `chat_gate.filter/max_tries` (Gate bleibt wie bisher), `active_intervention`, `reality_grounding`, `sampling.overrides`, `archive.*` (50/450 unverändert).

### 1.7 Run-Summary und Offline-Analyse
- `agent/runsummary.py`: schreibt am Run-Ende `run_summary.json` (Ticks nach Quelle, Modellzüge, `llm_fehler`, Chat-Antworten, `sagen` ohne Antwort, Token-/Latenz-/State-Text-Statistik, Audit-Aggregat mit Kanalanteilen/Redundanzen/Served-Top, Loop-Zähler/Top-Opener/Top-Themen, ChatGate-Bilanz, Memory-Inventar mit Origin/Status/Near-Duplicate-Analyse, Policy-Preset+Hash).
- `tools/cognition_report.py` (+ `agent/cognitionreport.py`): **read-only** Offline-Analyse von Mind-Profilen (ohne Migration!) und Runs; JSON-Export. Für Baseline und spätere Arm-Vergleiche.
- `live.py`: neues optionales `--policy`/`--preset`; Telemetrie-Schreibpfad; Herkunfts-Metadaten an den Schreibstellen (`merk`, neue Zelle, Chat beider Richtungen); Loop-Hooks (Chat-Antwort, `merk`, Reflexions-Zusammenfassung). **Zustandstext/Prompts sind byte-identisch** (nur lokale Variablen + Audit danach; `build_life_state_text`-Aufruf mit denselben Werten).

---

## 2. Betroffene Dateien

**Neu:** `agent/similarity.py`, `agent/provenance.py`, `agent/policy.py`, `agent/loopmonitor.py`, `agent/contextaudit.py`, `agent/runsummary.py`, `agent/cognitionreport.py`, `tools/cognition_report.py`, `tests/test_phase1.py`, `docs/COGNITIVE_HOMEOSTASIS_PHASE1.md`, `docs/COGNITIVE_HOMEOSTASIS_PHASE1_BASELINE.json`.

**Geändert:** `agent/mind.py` (Metadata-Parameter in `add_memory`, Migration in `load`, `memory_entries()`, `retrieve()` delegiert), `agent/livecore.py` (ChatGate-Events + `drain_events`; Herkunft/Belege an beiden `add_memory("gespraech")`-Stellen), `agent/live.py` (Policy/Snapshot, Audit, Loop-Hooks, Gate-Log, Run-Summary, neue Telemetriedateien, Meta-Parameter), `tests/test_live_blender.py` (+1 Test).

**Nicht angefasst:** `agent/contextmem.py` (Konsolidierung, `n`-Logik, Remarkable, Chatverlauf-Länge, Archive 50/450 unverändert), `agent/brain.py` (Prompts/Sampling), `agent/observe.py`, `agent/mind.py:merge_reflection` (Logik), Foundation-/Swift-Code, Welt/Karten. Neue Module sind pur (kein `bpy`, kein Swift, kein Modell, kein Netz) und damit für die spätere gemeinsame Cognitive Runtime vorbereitet.

---

## 3. Ausgeführte Tests und Ergebnisse

| Lauf | Ergebnis |
|---|---|
| `python3 -m unittest tests.test_pure tests.test_nav tests.test_brain tests.test_mind tests.test_live_pure tests.test_context tests.test_pino tests.test_nav_grid tests.test_autonomy tests.test_cognition tests.test_foundation tests.test_resident tests.test_blend_source tests.test_vision tests.test_phase1` | **182 Tests OK** (14,97 s); davon **31 neue** in `tests/test_phase1.py` |
| `python3 -m unittest tests.test_live_blender` (Blender headless, Fake-Brain) | **10 Tests OK** (214,5 s), inkl. neuem Ende-zu-Ende-Telemetrietest |
| `blender -b world/world.blend -P tests/test_blender.py` | **6 Tests OK** (9,2 s) |

Neue Tests decken ab: Normalisierung/Jaccard/Trigramm, alle Bedeutungs-Guards (Verneinung, Zeit, Absicht-Erlebnis, Zahlen, Entitäten, Zweifel→False), Origin-Mapping, Altprofil-Migration auf Kopie (Texte/IDs/art unverändert, `legacy_inferred=true`, nie `confirmed`, idempotent per Byte-Vergleich, Retrieval unverändert), neue Einträge (`merk`→hypothesis/hypothesized), Monitor-Klassifikation inkl. `legit_repeat` bei derselben Namensfrage, Themenfixierung, Seed aus Chat, Audit (Sektionen, Schätzmethode, Redundanz, Budget, Served-IDs, Compact), Policy (Presets, Datei-Merge, unbekannter Schlüssel → Fehler, Snapshot-Hash), ChatGate-Logging (generic→discard_retry→published, exact_repeat, 3 Versuche→published_after_max_tries, leer→no_answer, Belege in `gespraech`-Einträgen), Run-Summary, Read-only-Report ohne Migration, Alt-Runs ohne Telemetrie. Der Blender-Test prüft end-to-end: `policy_snapshot.json`, `context_audit.jsonl` (Akzent `chars/4`), `loop_events.jsonl`, `chat_gate.jsonl` (1× generic verworfen, 1× veröffentlicht mit `retries=1`, Original erhalten), Herkunft in `memory.jsonl`, `run_summary.json` inkl. Tick-Zählern, Policy-Hash.

---

## 4. Gemessene Ausgangswerte (Baseline, 25.12.2026)

Erhoben mit `python3 tools/cognition_report.py --all --json …` (read-only, keine Migration); Rohdaten: `docs/COGNITIVE_HOMEOSTASIS_PHASE1_BASELINE.json`.

### 4.1 Profile

| Profil | Erinnerungen | Near-Duplicate (irgendein) | exakt | same_claim | ähnlich+Konflikt | Selbstaussagen: opening/echo/theme/normal | Top-Opener |
|---|---|---|---|---|---|---|---|
| `mind_alt_20261225-140849` (betroffenes Altprofil, 14:08) | 126 (erkenntnis 77 = 61 %, reflexion 18, gespraech 17, erlebnis 10, exploration 4) | 74 (59 %) | 4 | 29 | 375 | 12 / 29 / 49 / 5 (von 95) | „weissen flecken charmant" **29×**, „bewundere unvergesslichen bilder" 6×, „lila mueder neugieriger" 5× |
| `mind` (aktuell, 14:24) | 61 (erkenntnis 26, exploration 19, erlebnis 8, reflexion 7, gespraech 1) | 46 | 4 | 3 | 218 | 5 / 6 / 21 / 1 (von 33) | „neugieriger wachsam geselliger" 8× |
| `mind_vor_solid_1259` | 98 | 73 | 0 | 5 | 921 | 8 / 19 / 22 / 2 (von 51) | „gruene boden fuessen" 25× |
| `mind_vor_200x200_1129` | 18 | 3 | 0 | 0 | 3 | 0 / 0 / 5 / 5 (von 10) | — |

- Altprofil Herkunft (legacy abgeleitet): hypothesis 77, reflection 18, statement_other 11, world 10, statement_self 6, action_result 4; epistemic: hypothesized 77, unconfirmed 49, **confirmed 0**.
- Konfliktgründe Altprofil: entities 316, numbers 50, negation 48, time_reference 34. Beispiel für sinnvollen Zahlen-Guard: `„Angekommen bei x=5.25, y=-0.75."` vs `„Angekommen bei x=0.75, y=-5.25."` hat Jaccard 1.0 — ohne Guard wäre das „gleich"; mit Guard bleibt es getrennt (verschiedene Orte).
- Chat Altprofil: 23 Nachrichten / 6 Antworten → theme_fixation 4, echo_loop 1, normal 1 (Lila-Muster sichtbar; die 6 Chatantworten selbst beginnen nur 1× mit „Mein Name ist Lila", das Muster sitzt v. a. in `merk`/Reflexionen = Selbstaussagen: 12 opening_loop, 29 echo_loop, 49 theme_fixation).

### 4.2 Runs (vor Phase 1 → keine Telemetriedateien vorhanden; das ist der Ausgangszustand)

| Run | Ticks/Modell | Chat-Antw. | sagen non-empty (ohne Antw.) | prompt_tok Median/Max | out_tok Median/Max | state chars Median/Max | Latenz Median | LLM-Fehler |
|---|---|---|---|---|---|---|---|---|
| 1798204129 | 115 / 40 | 0 | 2 (2) | 2391,5 / 2576 | 343 / 499 | 2846 / 3376 | 12,22 s | 0 |
| 1798203550 | 49 / 24 | 2 | 2 (0) | 2690 / 2910 | 332 / 482 | 3905 / 4494 | 13,22 s | **12** |
| 1798202953 | 17 / 2 | 1 | 2 (1) | 2338 / 2516 | 473 / 547 | 3351 / 3991 | 11,66 s | 0 |
| 1798201922 | 22 / 8 | 0 | — | 2457 / 2560 | 419 / 665 | 3782,5 / 4087 | 10,76 s | 0 |

- In allen vier Alt-Runs fehlen `context_audit.jsonl`, `loop_events.jsonl`, `chat_gate.jsonl`, `run_summary.json`, `policy_snapshot.json` (existierten noch nicht). Kanalanteile/Redundanzen je Tick sind daher erst ab jetzt messbar; das Audit-Format ist im Fake-Brain-Test verifiziert.

---

## 5. Erkannte Probleme (aus Baseline + Code)

1. **Kein Alt-Nachweis der Gate-Eingriffe:** Für 1798204129 gibt es 1 `chat_in` („Hallo!") und 2 `sagen`-Züge ohne `chat_antwort=true`; ob das Gate sie verwarf oder das Modell nur außerhalb eines offenen Chats sprach, ist nachträglich nicht rekonstruierbar → durch `chat_gate.jsonl` geschlossen.
2. **Wiederholung dominiert das Altgedächtnis:** 61 % `erkenntnis`-Anteil, 59 % der Einträge mit Near-Duplicate; im Altprofil 12× Opening-, 29× Echo-Loop und 49× Themenfixierung unter 95 Selbstaussagen.
3. **Bestehende `n`-Logik wirkt als Verstärker** (Aufwertung bei Duplikaten, Archivschutz bei `n>1`) — Phase 1 bewusst unangetastet, Phase 2.
4. **`ChatGate.last_answers` nur im RAM** → Exact-Repeat-Filter startet nach Neustart leer. Vorschlag Phase 2: persistieren (ohne Verhaltensänderung in Phase 1).
5. **Bedeutungs-Guards sind konservativ:** 375 „ähnlich, aber Konflikt"-Paare im Altprofil, davon 316 `entities` — teils gewollt (andere Kuh/Windmühle), teils evtl. zu streng (Großschreibung am Satzanfang, Synonyme). Vor Dedupe in Phase 2 Stichproben prüfen; im Zweifel bleibt es beim Behalten (Auftrag).
6. **Zahlen-Konflikte bei Positions-Einträgen** (`x=…, y=…`) sind korrekt (verschiedene Orte), dürfen aber nicht als „Duplikat" gewertet werden — Dedupe muss `exploration`-Einträge ggf. ausnehmen oder Koordinaten getrennt behandeln.
7. **Modellzuverlässigkeit:** 12 von 49 Ticks in 1798203550 endeten mit `BrainError: LLM-Antwort unbrauchbar … Unterminated string` (Qwen3-VL 8B, JSON abgeschnitten). Für Experimente relevant: `run_summary.json` zählt `llm_fehler` jetzt mit; Arme sollten gleiche Fehlerquote haben bzw. Modell konstant halten.
8. **Token-Schätzung:** `chars/4` ist nur eine Schätzung; echte `prompt_tokens` (API) weichen ab. Report kennzeichnet das überall; in Phase 3 ggf. `/tokenize` (ohne LLM-Aufruf) als optionale Verfeinerung.
9. **Altprofil-Migration schreibt `memory.jsonl` neu** (einmalig, wenn Metadaten fehlen). Kein Prompt-/Retrieval-Einfluss, aber Dateigröße wächst minimal; im Test per Byte-Vergleich abgesichert.

---

## 6. Abweichungen vom Implementierungsplan

| Plan | Umsetzung Phase 1 | Grund |
|---|---|---|
| `merk` → `art="hypothese"` | `art` bleibt `erkenntnis`; `origin=hypothesis`, `epistemic_status=hypothesized` | Phase 1 verhaltensneutral: Archiv-/Konsolidierungsfilter hängen an `art` |
| Herkunft + Status als ein Feld | getrennt `origin` / `epistemic_status` / `evidence_refs` / `legacy_inferred` | Architekturentscheidung 1 (Herkunft ≠ Wahrheit) |
| `served_count` in Erinnerungen | noch nicht geschrieben; nur Audit-Zählung (`memory_ids_served`, `remarkable_served`) | Phase 1: keine Metadaten-Mutation, DELTA unberührt (2.1/2.2) |
| 10 Kategorien | 10 Origins + 3 Status, aber Code-Mapping statt LLM-Feld | kleine Modelle, Schema-Risiko |
| `config/models.json` + Sampling | Policy enthält `sampling.overrides` (leer, unwirksam); `brain.py` unverändert | Phase 5 |
| Ungefilterter Chat-Modus | nicht umgesetzt; nur Logging + bestehende Filter | Phase 5 |
| Habituation inkl. zeitlicher Erholung | Policy-Felder definiert (`recovery_half_life_ticks` etc.), nicht wirksam | Phase 3 |
| Kontext-Budget wirksam | Audit misst nur gegen 1400-Token-Schätzbudget; `build_life_state_text` unverändert | Phase 3 |
| Zusatz: Policy zentral + Snapshot | umgesetzt (2.6) | Anford. 2.6 |
| Zusatz: Report-Tool | `tools/cognition_report.py` read-only | Baseline/Arm-Vergleich |
| LLM-Fehler in Summary | zusätzlich `ticks.llm_fehler` | in Baseline aufgefallen |

**Herkunfts-Einfluss auf bestehende Pfade (geforderte Doku):** keiner. `origin`/`epistemic_status`/`evidence_refs`/`legacy_inferred` werden nur geschrieben und in Report/Summary gelesen; `retrieve`, `memory_lines`, `keywords`, `consolidate`, `apply_llm_consolidation`, `merge_reflection`, `build_reflection_input`, `build_memory_input`, `remarkable_lines`, `chat_history_lines` und `build_life_state_text` bleiben unverändert. Einzige Datei-Mutation: einmalige additive Metadaten-Migration in `MindStore.load()` (bei fehlenden Feldern), Texte/`art`/`id` unverändert.

---

## 7. Empfehlung für Phase 2

1. **Write-Time-Dedupe** (`memorypolicy.ingest`) mit `compare_claims`-Guards; Treffer = `mentions` anhängen, **kein** neuer Eintrag; `hypothesis` bleibt Hypothese. Koordinaten-Einträge (`exploration`) vom Text-Dedupe ausnehmen oder Positions-Token neutralisieren (Problem 6).
2. **`n`-Verstärkung entfernen:** Remarkable-Eviction und Archivschutz nicht mehr an Wiederholungszahl; Quellen bei LLM-Konsolidierung per `superseded_by` logisch ausblenden statt entfernen (Archiv vollständig, IDs stabil); `origin=summary` zählt nie als Bestätigung.
3. **Chat nur einmal speichern:** eigene Antwort steckt heute doppelt in `chat.jsonl` und `memory.jsonl` (dort nie abgerufen) — eine Quelle streichen oder Kennzeichnung; `ChatGate.last_answers` persistieren.
4. **Erst messen, dann schneiden:** 2 Experimentarme (`baseline` vs. `dedupe`, je 2 × 100 Ticks, frisches Profil + Kopie des Altprofils) mit `tools/cognition_report.py`/`run_summary.json` vergleichen; Erfolgskriterien: weniger Near-Duplicates/`opened`/`echo`, **Gesprächsrelevanz, Kontinuität und legitime Wiederholungen dürfen nicht sinken**.
5. **Thresholds aus Baseline kalibrieren:** `entities`-Guard-Stichprobe prüfen (zu streng? Satzanfänge normalisieren); `opening_loop`-Schwelle 3 beibehalten.
6. **Vor Phase 2 entscheiden:** `art` beibehalten (empfohlen, `origin` trägt die Wahrheit) oder neues `art="hypothese"` einführen; Umgang mit `merk`-Häufigkeit (jedes nicht-leere `merk` erzeugt heute einen `erkenntnis`-Eintrag — ggf. auch bei Hypothesen dedupen).
7. **Nicht vorziehen:** Habituation/Context-Builder (Phase 3) erst nach stabiler Dedupe; Sampling/aktive Intervention (Phase 5); Foundation-Adapter (Phase 6) — neue Module sind bereits pur und gemeinsam nutzbar.
