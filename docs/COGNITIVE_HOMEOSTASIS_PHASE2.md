> Historical engineering report. Results apply to the stated test conditions. [Current documentation](README.md) · [Open work](TODO.md)

# Cognitive Homeostasis — Phase 2: Memory Integrity & Feedback Reduction (Abschlussbericht)

**Datum:** 25.12.2026 · **Umfang:** Phase 2A (Inferenzstabilität) + Phase 2B (Kalibrierung) + Phase 2C (Write-Time Policy) + Phase 2D (Konsolidierung/Archiv/Chat-Entkopplung). Keine Phase-3-Funktionen (keine Habituation, kein Context Builder, keine Prompt-Änderungen, keine neuen Retries, kein Sampling-Eingriff).

Commits: `a3ca789` (2A) · `bdeade1` (2B) · `7a323b6` (2C) · `685e1d5` (2D) · dieser Abschluss-Commit (Tests/Benchmark/Docs + begrenzte Archivierung superseded Originale).

---

## 1. Phase 2A — Inferenzstabilität (Kurzfassung, Details `COGNITIVE_HOMEOSTASIS_PHASE2A.md`)

- Fehlerklassen eingeführt: `output_truncated`, `invalid_json`, `schema_violation`, `empty_response`, `reasoning_overflow`, `context_overflow`, `transport_error`, `timeout`, `unknown`. `BrainError.diag` + `llm_diag` je Antwort (finish_reason, max_tokens, usage, content head/tail, reasoning chars, attempt, model). Log: `llm_fehler_art`, `llm_diag`; Summary: `llm_fehler_by_class`.
- Befund Run 1798203550: 11× `invalid_json` (Prefix `{"denken": "…`, 2 Versuche), 1× `transport_error` (HTTP 503), 2× `reflexion_fehler` im selben Zeitfenster, alle auf einer lange laufenden Server-Instanz; frische Repro mit identischen Eingaben fehlerfrei (finish=stop, 345–503 Tokens) → Server-Degradation, kein Prompt-/Kontext-/Tokenlimit-Problem. Exakte Attribution aus Altlogs nicht möglich (finish_reason/usage fehlten).
- Ein konkreter technischer Fix: bei `finish_reason=length` erhöht der 2. Versuch das Ausgabebudget (`min(1600, 1,5×+100)`). Keine Sampling-Änderungen. Defekte Antworten → nur `warten`, keine Erinnerung/Chat/Persönlichkeit.

## 2. Phase 2B — Kalibrierung (Kurzfassung, Details `…PHASE2B_KALIBRIERUNG.md`)

- `theme_fixation` war zu scharf (49/95; Stichprobe 10/10 kein Loop) → neuer nicht-Loop-Typ **`theme_focus`** (anhaltendes Interesse); `theme_fixation` nur noch bei Themenwiederholung **plus** Echo/Opening.
- Entitäten-Guard nahm alle großgeschriebenen Wörter (inkl. „Auch", Nebennennungen) → kalibriert auf **Hauptbezug** (erste 2 Entitätskandidaten) bzw. disjunkte Mengen; Satzanfangs-Füllwörter ignorieren. Entities-Konflikte Altprofil **316 → 11**.
- Neuer Guard **`intensity_or_change`** (`immer`, `zunehmend`, `mehr`, `sehr`, `weniger`, `kaum`, `inzwischen`, `mittlerweile`, Komparative …): Entwicklungsaussagen („interessant" → „immer interessanter") werden nie zusammengeführt. Lukas' 4 Beispielsätze: 5/5 Paare korrekt kein Duplikat.
- Stopwörter um Modal-/Hilfsverben erweitert (`werde`, `möchte`, …).
- Neue Cluster-Metrik in `duplicate_analysis`: similar Einträge ≠ sicher zusammenführbare Einträge ≠ Claim-Cluster (DSU nur über exakte + `same_claim`-Kanten; keine transitive Ähnlichkeitsverkettung).
- Kalibrierte Zahlen Altprofil: near-dup Einträge 76; `same_claim`-Paare 266; sicher zusammenführbar 48 Einträge in 11 Gruppen (Reduktionspotenzial 37); 89 Claim-Cluster; Selbstaussagen: opening 12, echo 29, theme_focus 47, theme_fixation 0 als Klassifikation, normal 7.

## 3. Phase 2C — Write-Time Memory Integrity (`agent/memorypolicy.py`)

Pipeline in `decide()` (konservativ, im Zweifel beide behalten):
1. Normalisierter **exakter** Vergleich; 2. Herkunftsgruppe (`confirmed` = world/action_result/perception/body | `self` = statement_self/reflection/hypothesis/summary | `other` | `unknown`); 3. `epistemic_status` muss gleich sein; 4. Entitäten/Hauptbezug & Zahlen (Guard); 5. Zeitbezug; 6. Negation; 7. Absicht vs. Erlebnis; 8. lexikalische Ähnlichkeit (Policy-Schwellen 0,70 / 0,80) + `same_claim`; 9. unabhängige Erfahrung (Belege).

Entscheidungen: `mention` (exakt oder `same_claim`, gleiche Gruppe/Status, kein geschütztes Ereignis) · `separate` (ähnlich, aber Guard-Konflikt / andere Gruppe / geschütztes Ereignis → bleibt eigener Eintrag, optional `cluster_id`) · `new`.

**Geschützte Ereignisse:** `exploration` (nie Text-Dedupe), bestätigte Ereignisse (`confirmed` + `evidence_refs`) — verschmelzen nur bei **identischem Beleg** (Duplikat-Schreibvorgang desselben Ereignisses), sonst immer eigenständig. Damit bleiben wiederholte Besuche, Objektinteraktionen, Körper-/Selbstbild-/Absichtsänderungen erhalten. Aktivierung über Policy (`dedupe.enabled`; Default `false`, Preset `dedupe`/`homeostasis`/`active` = `true`).

**Bei `mention`:** bestehender Eintrag: `mention_count += 1`, `last_mentioned = tick`; Originaltext der Wiederholung → `memory_mentions.jsonl` (verlustfrei, kein wachsendes Array im Eintrag); `memory.jsonl` wird atomar neu geschrieben; kein neuer Eintrag. **`n` wertet nie mehr auf.**

**Zähler (Auftrag 4):** `mention_count` (Aussagenhäufigkeit), `evidence_count` (unabhängige Belege, nur bei confirmed), `served_count` + `last_served` (vorbereitet; Kontextzuführung wird in Phase 2 nur read-only im Audit gezählt, nicht in Einträge geschrieben), `visit_count` (Ortsbesuche bei `exploration`, aus `place_id`), `last_mentioned`, `last_confirmed`. Altbestand: `mention_count` aus `n` (bzw. 1), `evidence_count=0`, `last_confirmed=None` — keine erfundenen Belege.

**Cluster (Auftrag 5):** `cluster_id = "cl-<sha1(primary entities)[:8]>"` nur als nicht-autoritatives Gruppierungslabel bei `separate`; Cluster werden nie als Identität behandelt, keine transitive Zusammenführung, keine automatische Bestätigung durch Erwähnung.

**Metadaten (Auftrag 9/10):** neue Einträge tragen `created_by_model`, `policy_version`, `world_id` (aus Runtime-Kontext; keine Bewertung nach Modell). Optionale räumliche Felder: `world_id`, `world_revision`, `place_id`, `observation_id`, `object_refs`, `action_result_id` (nur explizit gesetzt; `exploration` bekommt `place_id` (`xy:x:y`) und `action_result_id` (`exploration_<status>:<tick>`)). Altbestand: keine künstlichen Felder. `model_generation`/`source_request_id` nicht umgesetzt (keine solchen IDs vorhanden) — dokumentiert.

## 4. Phase 2D — Konsolidierung, Archiv, Chat-Entkopplung, ChatGate-History

- **Verlustfrei:** `apply_llm_consolidation` erzeugt `konsolidiert` (`origin=summary`, `epistemic_status=unconfirmed`, `evidence_refs=[]`) und setzt an den Quellen `superseded_by = neue_id` (+ `superseded_at`, `superseded_reason`); Originale bleiben unverändert im Bestand. `veraltet` setzt `superseded_by = "stale"`. **Bestätigte Ereignisse werden nie superseded.** Keine Zyklen (Prüfung + `repair_supersession`).
- **Logisch vs. physisch:** Retrieval/Kontext/`build_memory_input` nutzen nur aktive Einträge (nicht superseded). Alte superseded Originale werden nach Schonfrist (`archive_after//2`) physisch in `memory_archiv.jsonl` verschoben — Texte, IDs, `superseded_by` bleiben erhalten (Quellen über `aus_id` + Archiv-ID auflösbar); Hauptdatei wächst nicht unbegrenzt.
- **Crash-Konsistenz:** Zusammenfassung wird zuerst mit `aus_id` angehängt; bricht der Prozess vor dem Markieren der Quellen ab, stellt `repair_supersession()` beim nächsten Laden `superseded_by` her (idempotent, Byte-Vergleich im Test). Unauflösbare/zyklische Verweise werden entfernt (Quelle wieder aktiv).
- **Deterministische Konsolidierung:** exakte Duplikate → `mention_count` (ohne n-Schutz); Archivierung nach Alter nur noch für nicht-wichtige, nicht-bestätigte, nicht-superseded Einträge (>450 Ticks, letzte Erwähnung >225 her); bestätigte Erlebnisse werden nie archiviert.
- **Remarkable:** Eviction nach Alter (nie die neuesten) statt `n`; Datei wird beim Evict atomar konsistent geschrieben; `mention_count` zusätzlich gepflegt, `n` bleibt nur als Altzählerfeld.
- **Chat entkoppelt (Punkt 7):** `gespraech`-Einträge werden **nicht mehr** beim Chat geschrieben (weder Beobachter noch Wesen) — rohes Gespräch nur in `chat.jsonl` (+ `created_by_model`). Legacy-`gespraech`-Einträge bleiben in Altprofilen erhalten, werden aber weder retrievalt noch kontextiert. Deterministische Extraktion von Präferenzen/Absichten aus Chat: bewusst zurückgestellt (nur `merk`-Hypothesen und Reflexionen schreiben weiter Selbstauskünfte).
- **ChatGate-History (Punkt 8):** persistiert in `<mind>/chat_gate_history.jsonl` (t, tick, session, model, text, norm_sha1). Standard: frühere Sitzungen werden **nur zur Diagnose** geladen (`prev_session_answers`), Filter bleibt sitzungsintern. `chat_gate.cross_session_filter` (Default `false`) aktiviert Filterwirkung über Sitzungsgrenzen. Filterlogik selbst unverändert.

## 5. Benchmarks & Experimente

**Policy-Kosten (Offline-Replay):** Median 4,6 ms / p95 14,6 ms / max 23,2 ms pro Schreibvorgang (Altprofil, 126 Einträge, max 120 Vergleiche je Schreiben); aktuelles Profil Median 2,0 ms. Keine LLM-Aufrufe.

**Offline-Write-Time-Replay (Kopie, kein LLM):** `tools/benchmark_memory_policy.py`, Ergebnisse `COGNITIVE_HOMEOSTASIS_PHASE2_BENCHMARK_*.json`:

| Metrik | Altprofil Baseline | Altprofil + Dedupe-Replay | Aktuell Baseline | Aktuell + Replay |
|---|---:|---:|---:|---:|
| Einträge | 126 | **93** | 61 | **50** |
| near-dup Einträge | 76 | **39** | 46 | **31** |
| same_claim-Paare | 266 | **1** | 19 | **1** |
| sicher zusammenführbar (Einträge/Gruppen) | 48 / 11 | **4 / 2** | 18 / 5 | **2 / 1** |
| Entscheidungen | – | new 67 · mention 33 (exakt 3, same_claim 30) · separate 26 (protected 12, guard 12, cross_group 2) | – | new 23 · mention 11 · separate 27 (protected 25, guard 2) |
| bestätigte Ereignisse | 0 (Altbestand legacy) | 0 | 0 | 0 |
| Cluster-Label-Einträge | – | 14 | – | 2 |

- **Live-Experimente (2 Arme × 2 Profile × 2 Läufe × 100 Ticks = 800 Ticks):** Infrastruktur fertig (`--preset baseline|dedupe`, `tools/cognition_report.py`, `run_summary.json` mit allen geforderten Metriken, Seed-/Modell-/Policy-Snapshot). **Noch nicht durchgeführt** (Zeitbudget; 800 Ticks mit echtem LLM ≈ mehrere Stunden). Protokoll: gleiches Modell (`qwen35-4b` und `qwen3vl-8b` getrennt), gleiche Sampling-Parameter (unverändert), gleiche Startposition/Welt (Map_200x200), identische Beobachter-Nachrichtenfolge, paarweise identische Seeds, gleiche Inferenzschicht (`a3ca789`), Altprofil nur als isolierte Kopie. Messgrößen: neue aktive Erinnerungen, archivierte Originale, Mentions, abgelehnte Merges (`kept_separate`), unsichere Kandidaten, Speicherwachstum, Prompt-Anteile je Kanal, Satzanfänge, Themenvielfalt, erhaltene bestätigte Ereignisse/Präferenzen, Fehler pro Modellzug, Policy-ms — alle in `run_summary.json`/`context_audit.jsonl`/`memory_policy.jsonl` enthalten.
- **Keine Qualitätsbehauptung allein aus sinkenden Duplikatzahlen:** Offline-Replay zeigt nur das Reduktionspotenzial; die Qualitätsfrage (Gesprächsrelevanz, Kontinuität, legitime Wiederholungen) beantworten erst die Live-Arme.

## 6. Abnahmekriterien (Auftrag 12)

| Kriterium | Status |
|---|---|
| Nachweislich redundante Erinnerungen reduziert | ✅ Offline-Replay: 126→93 Einträge (33 Mentions), same_claim-Paare 266→1 (Live-Läufe offen) |
| Originalinformationen erhalten | ✅ `memory_mentions.jsonl` + `memory_archiv.jsonl`, IDs stabil, Tests |
| Keine bestätigten Erlebnisse verloren | ✅ confirmed nie superseded/archiviert/gedupet (außer identischer Beleg) |
| Wiederholung wertet nicht auf | ✅ `n` ungenutzt; Remarkable-Eviction nach Alter; Archivschutz entfernt |
| Keine automatische Hypothesenbestätigung | ✅ `merk`→hypothesis/hypothesized; Mentions/LLM-Summaries zählen nie als Bestätigung |
| Keine legitime Entwicklung überschrieben | ✅ `intensity_or_change`-Guard + Tests (Lukas-Beispiele) |
| Keine zusätzlichen regulären LLM-Aufrufe | ✅ Phase 2 komplett deterministisch |
| Keine neuen aktiven Antwortfilter | ✅ ChatGate-Filter unverändert, Cross-Session-Filter Default aus |
| Modellwechsel funktioniert weiter | ✅ Gedächtnis im Mind-Profil; Modell nur Metadatum; Engine unverändert |
| Regressionstests bestehen | ✅ siehe §7 |
| Migration/Rückwärtskompatibilität | ✅ Altprofil-Kopie: Metadaten/Zähler additiv, idempotent, Texte/IDs/Arts unverändert; Replay-Tool |
| Inferenzfehler untersucht & dokumentiert | ✅ 2A-Bericht |

## 7. Tests

- Pure Suite: **220 Tests OK** (neu: `tests/test_phase2a.py` 10, `tests/test_memorypolicy.py` 16, `tests/test_phase2d.py` 9; Phase-1-Tests an kalibrierte Semantik angepasst).
- `python3 -m unittest tests.test_live_blender` (Blender headless, Fake-Brain): **10 Tests OK** (160 s) — Telemetrie-, Herkunfts-, Gate- und Chat-Tests an neue Semantik angepasst.
- `blender -b world/world.blend -P tests/test_blender.py`: 6 Tests OK (Welt unverändert; nach Phase 2 nicht erneut nötig, Welt/Code dort unberührt).

## 8. Abweichungen / bewusste Entscheidungen

1. **Default bleibt `baseline`:** Ohne `--preset dedupe` verhält sich die App wie bisher (keine Dedupe); die App startet weiterhin mit `baseline`, damit Baseline/Dedupe-Läufe vergleichbar bleiben. Aktivierung: `--preset dedupe` oder Policy-Datei `{"dedupe":{"enabled":true}}`.
2. `art` bleibt `erkenntnis` für `merk` (Herkunft trägt die Wahrheit) — aus Phase 1 fortgeführt.
3. `served_count`/`last_served` nur vorbereitet; tatsächliche Kontextzuführung wird weiterhin read-only im Audit gezählt (Phase 3 Habituation).
4. `visit_count` nur für `exploration` (Ortsbesuche); andere Ereignistypen haben keinen sinnvollen Visit-Begriff.
5. `cluster_id` heuristisch aus Hauptentitäten; nicht autoritativ, keine Migration alter Einträge.
6. `model_generation`, `source_request_id` nicht umgesetzt (keine Datenquelle); `policy_version`, `created_by_model`, `world_id` gesetzt.
7. Chat: keine automatische Extraktion von Präferenzen/Absichten aus Gesprächen; als späterer deterministischer Parser vorgemerkt.
8. `repair_supersession` entfernt bei Konflikt den Verweis (Quelle wird wieder aktiv) statt zu raten.
9. Remarkable-Datei wird beim Evict neu geschrieben (Konsistenz), sonst append-only.
10. Live-LLM-Experimente nicht ausgeführt (Zeit); Offline-Benchmark + vollständige Messinfrastruktur geliefert.

## 9. Offene Punkte → Phase 3 (Empfehlung, nicht freigegeben)

1. Live-Arme `baseline` vs. `dedupe` (2×100 Ticks × frisch/alt) nach Protokoll; danach Entscheidung, ob Dedupe Standard wird.
2. Context Builder mit Budget + Habituation (inkl. zeitlicher Erholung, Identity-Schutz differenziert: Persistenzschutz ≠ Unveränderlichkeit), `served_count` nur bei tatsächlich übermittelten Inhalten (DELTA unberührt).
3. Reality Grounding (Bedürfnis-Labels, diagnostischer Widerspruchs-Monitor).
4. Optional aktive Stufe + Per-Modell-Sampling-Konfiguration; Foundation-Adapter (gemeinsame pure Module).
