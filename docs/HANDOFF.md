# Engineering handoff

Reviewed 26 December 2026 against [00a5867](https://github.com/mrstrxnge/BlenderMind/commit/00a586786cc25a7aa8f6e861bc1bf85b3477597a). This describes source on main. The latest changes still need a native Mac build and acceptance with a real model.

## Start here

The next useful check is a short Mac session on the M4 Pro with 24 GB unified memory. Use the [acceptance checklist](ACCEPTANCE.md) and [model comparison](MODELS.md#short-comparison). Keep the [long tests](TODO.md#deferred-long-tests) deferred. Work with one resident, one profile writer and a disposable copy for experiments.

## Current behavior

- **[Foundation](FOUNDATION.md)** selects actions locally in resident mode. It checks familiar routes with A*, verifies arrival and can resume a return after rest. A saved purpose is reassessed on restart. The active route, pose and carried object are session-local. Dialogue can affect social needs but cannot issue physical commands.
- **Experience and identity.** Tagged meshes use stable IDs. Ambiguous copies cannot inherit preferences. The resident learns measured hunger and thirst relief and can revisit the remembered viewpoint. A failed sighting provides limited evidence. Do not query hidden coordinates to resolve it.
- **[Self-model](SELF_MODEL.md).** The profile stores bounded episodes, decisions and comparable choices. Selected German questions can retrieve up to three past episodes and two summaries. Dialogue cannot write evidence. The controller does not use these assessments for scoring. Keep spontaneous reflection and behavioral feedback deferred.
- **[Live](LIFE.md)** supports observer commands, queued plans, local navigation and model switching. The default remains `baseline`. Try `--preset dedupe` on a separate profile. The earlier 126-to-93 result came from an offline replay of one profile. Live and Foundation use different storage and action interfaces.
- **Integration.** [PR #1](https://github.com/mrstrxnge/BlenderMind/pull/1) and [PR #2](https://github.com/mrstrxnge/BlenderMind/pull/2) are merged. The [decision inspector](AUTONOMY_AUDIT.md) works on main. [Lila's character design](LILA_DESIGN.md) remains separate from the runtime character.

## What was verified

| Area | Evidence and limits |
| --- | --- |
| Python | The latest Linux run passed 179 selected tests, including six memory performance regressions. This count covers the available test selection. |
| Blender | The latest memory changes passed two Live tests with scripted replies, covering chat and telemetry. The previous core round also checked Foundation with a mock HTTP server, object interactions and two Live navigation tests. |
| Navigation | Three paired 300-step lab runs matched all 900 event payloads. An attempted A* shortcut changed a route at a floating-point tie and was removed. Compare event payloads across revisions even when both replays pass individually. |
| Reporting | The memory update reuses text features within a batch and streams log statistics. Duplicate analysis trades temporary allocations for speed. See [benchmarks and reproduction](CORE_PERFORMANCE.md). |

## Next session

1. Run the [short checks](ACCEPTANCE.md#short-checks). Record the code revision, scene, model, mode and whether responses were scripted.
2. On the Mac, verify an edited tagged scene, a changed water source, profile continuity and German self-questions. Compare 4B and 9B from equivalent profile copies. Test Live switching separately and check for stale replies and orphan processes.
3. Inspect the results with the [diagnostic tools](README.md#inspect-a-run). Protect raw logs and profile reports. Keep remaining work in [TODO](TODO.md).

## Historical implementation notes

The original notes below cover several earlier builds. The [current scope](VISION_I_Z.md) takes precedence over old work orders.

<details>
<summary>Original chronological notes in German</summary>

# Handoff — BlenderMind (Stand 25.12.2026)


## Aktuell · Bewohner-Modus in Foundation

Zuerst docs/FOUNDATION.md oben lesen. SwiftPM startet jetzt --resident. Ohne Flag bleibt der ältere CLI-Vertrag aktiv. Der Bewohner entscheidet lokal in agent/resident.py. agent/resident_scene.py prüft Sicht und Blender-Kontakte. Dialoge dürfen keine Aktionen auslösen. Keine zusätzlichen Bewohner. Die alte SceneKit-App blendet die Gedankenzeile aus, die neue Oberfläche liegt in app/Foundation.

149 Python-Tests bestanden. Blender 4.3.2 mit HTTP-Testserver hat Chat ohne Bewegung, lokale Schritte, Kamerawechsel und Stop geprüft. Separater Blender-Test für Trinken, Tragen und Ablegen bestanden. Die neue SwiftUI-/SceneKit-Oberfläche und der neue Dialog mit realem Modell sind auf dem Mac noch zu prüfen. Die ältere Mac-Abnahme unten gilt für den vorherigen Stand.

Nächste Schritte: Swift build und alle fünf Bereiche auf macOS prüfen. Dynamische Kollisionen beim Aufnehmen und Ablegen, kontinuierliche Körperanimation in der Originalszene, stabile Objekt-IDs für Präferenzen und tatsächliche GPU-/RAM-Telemetrie sind offen. Keine gemeinsame Pose in zwei Controllern führen.

## Foundation – direkter Import und Neuladen beim Speichern

Lies zuerst docs/FOUNDATION.md. Im Foundation-Fenster eine .blend auswählen, starten, in Blender ändern und speichern. Der direkte Modus nutzt agent/blend_source.py und den Physikteil des v6.17-Builders. Kein USDZ oder FBX nötig. Jede Revision bekommt ein eigenes Verzeichnis. Blender läuft beim Wechsel weiter. Die alte Lebensmodus-App hat keinen neuen Dateidialog. Mac-Abnahme der neuen Swift-Änderungen steht aus. Test mit `python3 -m unittest tests.test_blend_source`. Für die bestehende Mac-Abnahme vor dieser Änderung siehe Abschnitt 6 der Foundation-Doku.

## Neuer Entwicklungszweig: Foundation | 25.12.2026

**Erst die Grundlage abnehmen, dann A–Z.** Lies [FOUNDATION.md](FOUNDATION.md), danach VISION_I_Z.md. Es gibt jetzt ein getrennt startbares Grundprogramm:
- `agent/foundation.py`: genau ein Controller. Nur er verändert CharState; vorhandenes act/worlddata/scene übernehmen Physik und POV.
- `agent/foundation_protocol.py`: isolierte Sitzungen, versionierte atomare Befehle, ACKs, Snapshots, Ereignisse; keine Zugriffe auf alten Mind-Ordner.
- `agent/foundation_model.py`: ein lokales Vision-LLM mit validiertem Vorschlag; kein Modellcode in Blender. Veraltete Antworten nach Pause, Chat oder Stop werden verworfen.
- `app/Foundation`: separate native SwiftUI-Entwicklungs-App per SwiftPM. Start/Stop, POV, Chat, Schritt, Automatik und Status. Host-Herzschlag; Prozessabschaltung bei Stop.
- `tools/run_foundation_mac.sh --fixture --mock`: kleinster reproduzierbarer Mac-Start ohne Modellgewichte. `--llama` nutzt vorhandene GGUF und mmproj; externer lokaler Server ebenfalls möglich.
- Die alte App und agent/live.py bleiben verfügbar; Foundation ist **kein Austausch des bisherigen Lebensmodus**. Nicht beide Modi gegen dieselben Daten laufen lassen.
- 144 Python-Regressionstests bestanden (136 bestehende + 8 neue Foundation-Tests). Ein zusätzlicher echter Blender-4.3.2-Integrationstest mit lokalem HTTP-Testserver bestanden: echtes PNG, physische Bewegung 0,30 m, Chat, Stop während drittem verzögertem HTTP-Aufruf ohne weitere Bewegung. Gesamtzeit ca. 47 s. Kein echtes LLM, kein Swift/macOS-Compiler in dieser Umgebung. Nicht behaupten, die neue App sei bereits auf macOS abgenommen.
- Erweiterung: Erst Mac und echtes Modell, dann Journal-Port, danach Wahrnehmung/Bedürfnisse/Motivation/Playback. Kein neues paralleles Gehirn. Details und Grenzen in FOUNDATION.md.


## 25.12.2026 — v6.16 (Token-Freiheit) + Map_200x200 mit neuem Haus

- **Token-Freiheit** (`agent/brain.py`, `mind.py`, `livecore.py`, `live.py`): decide max_tokens 700/1000, reflect 1400, memory_update 1200/1800; `chat_template_kwargs: {"enable_thinking": false}` überall (Qwen3.5-Reasoning schnitt JSON ab); Längenklemmen denken 2000 / sagen 2500 / notiz 1500 / merk 1000 / motiv 160, Selbstbild 600, Zusammenfassung 1200, Chatverlauf 1500; Prompts „FREI DENKEN & FÜHLEN“ (50–200 Wörter), Chat-Antworten bis ~200 Wörter, Reflexion/Memory ausführlich; Pläne: `zu_beobachter` nur nach Chat (≤3 Ticks), Beobachter-Zeile neutral. Tests 126 pure + 9 live OK. Commit a2f0035.
- **Map_200x200 neu gebaut** aus `~/Desktop/Map_200x200.blend` (25.12. 11:36) → `source.blend`: neues Haus **`Circle`** (706 Verts / 1 296 Tris, 8 Materialien, Bbox x −13.7..1.1, y −21.7..−7.4, z 0..7.6) unverändert übernommen (kein Decimate/Low-Poly); `city.usdz` 75 KB / 1 298 Tris / alle 8 Materialien via GeomSubsets; Boden y −14.69 (Bounds −99..99 × −114..84), Spawn (−0.25, −0.25), 10 Blocker, `objekte.json` 2 (Circle, Map_200x200); Backup `/tmp/map200_backup/`.

## 25.12.2026 — v6.17: Map_200x200 neu gebaut (alles behalten) + alle Objekte fest (ALL_SOLID)

- `~/Desktop/Map_200x200.blend` (12:54: Haus `House1`, Pferd, Lama, Katzenfisch, Reh, Hühnerstall, Windmühle, 3 Zelte, Tisch, 3 Bäume, Frauen-Figur) als `source.blend` übernommen und neu gebaut. 18 Mesh-Objekte im `city.usdz` (vorher fehlten 12, weil die Quelle `hide_render=True` hatte → Builder setzt Sichtbarkeit jetzt zurück), 17 Hindernisse, Spawn (−0.25, −0.25), `objekte.json` 16 Einträge, `world.blend` 13,9 MB, `city.usdz` 40,7 MB (Frauen-Mesh hat Multires → 1,35 Mio. Dreiecke).
- **ALL_SOLID** (`world/build_flatmap.py`, Default an, `BM_ALL_SOLID=0` aus): Hindernis-Dreiecke werden in die XY-Ebene projiziert und in 0,5-m-Zellen gerastert (Kanten alle 10 cm + Innenfläche) → jedes Objekt blockiert seine Grundfläche lückenlos. 1 676 Zellen aus 42 k Quell-Dreiecken (evaluiert 1,17 Mio.), 125 Blocker-Rechtecke, 153 954 begehbare Zellen. Verifiziert: Haus nicht betretbar (quer 26 m Weg statt 22 m Luftlinie), Windmühle/Zelte/Bäume/Tiere blockiert; keine Lücke an dünnen Wänden.
- Neubau: `bash tools/rebuild_map.sh "<pack>"` (~9 s). App-Bundle enthält den neuen Builder.

## 25.12.2026 — LLM-Wechsel in der App (v6.20)

- `Engine.loadConfig()` findet Modelle jetzt aus zwei Quellen: bundled (`Resources/models/manifest.json`, derzeit Qwen3.5 4B) **und** `~/Library/Application Support/BlenderMind/models/` (alle `*.gguf`-Paare mit `*-mmproj.gguf`; auf diesem Mac als Symlink auf `~/Desktop/BlenderMind/models`). Auswahl wird in `Application Support/BlenderMind/active_model.txt` gemerkt.
- `Engine.selectModel(id)`: im Header-Dropdown (sichtbar bei >1 Modell) wählbar; **im laufenden Betrieb** wird llama-server auf demselben Port mit dem neuen Modell neu gestartet (Blender/Mind laufen weiter, `switchingModel` unterdrückt Watchdog), sonst nur gespeichert. Schöne Labels für qwen35/qwen3vl/gemma4/lfm3vl/minicpm-v46.
- Modelle (lokal vorhanden): Qwen3.5 0.8B/2B/4B, Qwen3-VL 2B/4B/8B, Gemma 4 E2B/E4B, LFM3-VL 2B, MiniCPM-V 4.6 (MTP-Dateien werden ignoriert).

## 25.12.2026 — Cognitive Homeostasis Phase 1 (Beobachten/Messen, verhaltensneutral)

- Neue pure Module: `agent/provenance.py` (origin/epistemic_status/evidence_refs/legacy_inferred, Code-gesetzt; Altprofil-Migration additiv+idempotent), `agent/similarity.py` (Jaccard/Trigramm + Guards Negation/Zeit/Absicht/Zahlen/Entitäten; im Zweifel False), `agent/loopmonitor.py` (passiv: opening_loop/echo_loop/theme_fixation/legit_repeat), `agent/contextaudit.py` (Kanalgrößen, `chars/4`-Schätzung gekennzeichnet, Redundanz, served ids), `agent/policy.py` (versionierte Policy + Presets + `policy_snapshot.json`), `agent/runsummary.py` (`run_summary.json`), `agent/cognitionreport.py` + `tools/cognition_report.py` (read-only Baseline).
- `live.py`: `--policy/--preset`; schreibt `context_audit.jsonl`, `loop_events.jsonl`, `chat_gate.jsonl`, `run_summary.json`; Herkunft an Schreibstellen (`merk`→hypothesis/hypothesized; erlebnis/exploration confirmed mit Beleg; Chat statement_other/self mit chat_message-Beleg). **Zustandstext unverändert**, DELTA unverändert, keine Habituation/Dedupe/Retries/Sampling-Änderung.
- `ChatGate` protokolliert jetzt Original/Typ/Aktion/Retries/veröffentlichte Antwort (`drain_events`), Filterlogik unverändert; leeres sagen → Log `empty/no_answer`.
- Tests: 182 pure OK (31 neu `tests/test_phase1.py`), `test_live_blender` 10 OK (neu: Telemetrie end-to-end), `test_blender` 6 OK. Bericht + Baseline: `docs/COGNITIVE_HOMEOSTASIS_PHASE1.md`, `…_BASELINE.json`. Baseline Altprofil: 59 % Einträge mit Near-Duplicate, 95 Selbstaussagen → 12 opening/29 echo/49 theme; Runs median prompt 2 391–2 690 T, state 2 846–3 905 Z.
- Phase 2 erst nach Freigabe (Dedupe write-time, `n`-Inversion, Chat nicht doppelt speichern, Gate-History persistieren, Alt-/Frischprofil-Experimente).

## 25.12.2026 — Cognitive Homeostasis Phase 2A + 2B

- **2A Inferenzdiagnostik:** `agent/brain.py` klassifiziert Fehler (`output_truncated|invalid_json|schema_violation|empty_response|reasoning_overflow|context_overflow|transport_error|timeout|unknown`), `BrainError.diag` + `llm_diag` je Antwort (finish_reason, max_tokens, usage, content head/tail, reasoning chars). Befund Run 1798203550: 11× invalid_json (`{"denken": "…` abgeschnitten) + 1× HTTP 503, dazu 2× Reflexion abgeschnitten im selben Zeitfenster; frische Server-Repro mit identischen Eingaben fehlerfrei → lange laufende llama-server-Instanz degradiert; Details `docs/COGNITIVE_HOMEOSTASIS_PHASE2A.md`. Fix: `output_truncated`-Retry mit mehr Budget; defekte Antwort → nur warten, keine Erinnerung. `llm_fehler_art`/`llm_diag` in Log, `llm_fehler_by_class` in Summary.
- **2B Kalibrierung:** Stopwörter erweitert; Entitäts-Guard nur Hauptbezug/disjunkt (Entities-Konflikte 316→11), neuer `intensity_or_change`-Guard (Entwicklung ≠ Duplikat); `theme_focus` (kein Loop) vs `theme_fixation` (nur mit Echo/Opening); Cluster-Metrik in `duplicate_analysis` (48 Einträge in 11 Gruppen sicher zusammenführbar im Altprofil, 37 Reduktionspotenzial, 89 Claim-Cluster); Tool `tools/calibrate_similarity.py`, Bericht `docs/COGNITIVE_HOMEOSTASIS_PHASE2B_KALIBRIERUNG.md`.

## 25.12.2026 — Cognitive Homeostasis Phase 2 Abschluss (Memory Integrity & Feedback Reduction)

- **2C Write-Time Policy** (`agent/memorypolicy.py`): konservatives Dedupe (exakt/same_claim, Herkunftsgruppe+Status, Guards inkl. `intensity_or_change`, Entitäts-Hauptbezug), geschützte Ereignisse (exploration, confirmed+evidence nur bei identischem Beleg), Zähler (`mention_count/evidence_count/served_count/visit_count/last_*`; `n` ungenutzt), `memory_mentions.jsonl`, `cluster_id` nur Label; Metadaten `created_by_model/policy_version/world_id` + optionale Spatial-Refs (`place_id`, `action_result_id` bei exploration); `memory_policy.jsonl` Telemetrie. Default-Policy bleibt `baseline` (Dedupe via `--preset dedupe`).
- **2D:** `apply_llm_consolidation` verlustfrei (`superseded_by` / `"stale"`, confirmed geschützt, `origin=summary`), Crash-Repair `repair_supersession` in `MindStore.load`, Zyklen entfernt; aktive Auswahl ignoriert superseded; alte superseded Originale nach Schonfrist ins `memory_archiv.jsonl`; `consolidate` zählt Mentions ohne n-Schutz; Remarkable-Eviction nach Alter + Datei-Rewrite; **Chat entkoppelt** (keine `gespraech`-Memories mehr, nur `chat.jsonl` + `created_by_model`); **ChatGate-History** `mind/chat_gate_history.jsonl` (Default nur Diagnose; `chat_gate.cross_session_filter` opt-in).
- **Benchmark offline** (`tools/benchmark_memory_policy.py`): Altprofil-Replay 126→93 Einträge (33 Mentions, 26 separate), same_claim-Paare 266→1, Policy-Median 4,6 ms; JSONs in `docs/COGNITIVE_HOMEOSTASIS_PHASE2_BENCHMARK_*.json`. Live-Arme (800 Ticks) stehen aus (Protokoll im Bericht).
- **Tests:** 220 pure OK; `test_phase2a` 10, `test_memorypolicy` 16, `test_phase2d` 10; `test_live_blender` 10 OK. Bericht: `docs/COGNITIVE_HOMEOSTASIS_PHASE2.md`. Phase 3 nicht begonnen.

## Aktueller Code: Kernvision, erste Bereinigung | 25.12.2026

**Für die nächste KI:**
- Y ist aus. `agent.lab` akzeptiert genau einen Agenten, Stream `local`. Alte nummerierte Streams nur lesen. Kein KI-zu-KI-Chat. Keine neuen Mehragententests.
- T: Ruhe bleibt, Träume werden nicht mehr erzeugt. Chat und Kommandos unterbrechen Schlaf; eine unterbrochene Expedition senkt die Erfolgsschätzung nicht.
- I/L/X: Journal validiert neue Events vor INSERT, speichert Schema-Version 1 und verwendet die DB-ID als Quellen-ID der Episoden. Doppelte Ticks ändern nichts, rückwärts laufende Ticks und ungültige Zeit werden abgelehnt. Reducer-Snapshot-Version 3; alte Events bleiben unverändert und werden erneut gelesen. JSON-Normalisierung sorgt für identische Live-/Replay-Typen. Kein vollständiger Action-ID/Lifecycle-Vertrag implementiert.
- J/K: echte Objektdatei wird strenger geprüft; leerer/kaputter Export und doppelte UUIDs gelten nicht als gültige Objektliste. Sensor gibt bei Sicht die Quelle geometry, Abstand und Blickwinkel in Weltkoordinaten aus. Keine neue Exportpipeline, keine neuen Welt-IDs.
- W/X: Remote und Fork bleiben ausschließlich kompatibler Altbestand; nicht aktiv weiterentwickeln. Keine Nutzerdaten gelöscht.
- Tests: 136 Python-Tests erfolgreich, Labortest 1000 Schritte auf vorhandener Repo-Karte: 128 Ankünfte (21 Wiederbesuche), 347 Zellen, 0 vom Controller gemeldete Kollisionen, 13.22 ms/Schritt; Replay ohne Snapshots identisch mit Snapshot-Replay. Benchmarkziel unter 10 ms noch nicht erreicht. Kein Nachweis für Original-Blender-Szene, Mac/Swift, echten LLM-Server oder 10k Schritte.
- Nächste Priorität: echte App-Abnahme, dann identischer Zeit-/Action-ID-Vertrag und Wiederanlauf. Kein neues Subsystem ohne konkreten Bedarf.

## Verbindlicher Richtungswechsel | 25.12.2026

[VISION_I_Z.md](VISION_I_Z.md) ist jetzt die reduzierte Kernvision A–Z mit acht Kernsystemen. Y ist ausdrücklich ausgeschlossen; keine Mehragentenentwicklung. W als separater Prozess und X als alternative Lebensverläufe sind keine Ausbauziele. Z bleibt Einzelagenten-Abnahme. Vorhandene Hilfsfunktionen und Nutzerdaten nicht blind löschen. Alle folgenden Abschnitte dokumentieren historischen Implementierungsstand; frühere Ausbauaufträge sind durch die neue Vision ersetzt. Diese Änderung betrifft nur Dokumentation, keine Laufzeittests.


Alle Angaben waren beim Schreiben wahr; vor dem Handeln Git-Status/Dateien prüfen.


## Aktuell | Vision I–Z | 25.12.2026

**Lies zuerst [VISION_I_Z.md](VISION_I_Z.md).** Das ist der verbindliche, in kleine Schritte aufgeteilte Ausbauplan für I–Z. Er enthält Ist-Stand, Zielvertrag und Tests für jeden Buchstaben. Der Abschnitt unten vom 24.12. ist Historie. Basis für diesen Ausbau ist v6.15 (062e471). Dessen Wasser-, Karten- und Exportänderungen wurden nicht überschrieben.

Neu im Code:
- agent/episodic.py: quellengebundener, zeitlich abklingender Abrufindex (bis 256 Episoden); Modelltext allein wird keine Erinnerung.
- agent/motivation.py: begrenzter, routengeprüfter Wiederbesuch bekannter Regionen; Pilot zählt Wiederbesuche getrennt, Inspector zeigt revisit. Kein neuer Erkundungsbonus dafür.
- Wahrnehmung priorisiert Blickkegel vor Kandidatenlimit, kann Abwesenheit am alten Ort feststellen ohne neue unsichtbare Position zu verraten.
- Freie Ruhe mit Hysterese; mentale Ermüdung baut sich im Schlaf ab.
- SQLite Snapshots nach Reducer-Version; bei alter Version Replay aus Ereignissen. Fork kopiert einen Stream einschließlich Original-IDs und Zeitstempeln bis zur ID in neue DB; kein physisches Weitersimulieren daraus. Fehler bei append setzt abgeleiteten Zustand zurück.
- 132 Python-Tests grün (bisherige 125 + 7 neue in tests/test_vision.py). Befehle: `python3 -m unittest tests.test_vision tests.test_cognition tests.test_autonomy tests.test_pino tests.test_pure tests.test_brain tests.test_mind tests.test_live_pure tests.test_nav tests.test_nav_grid tests.test_context`.
- Headless-Labor mit lokal vorhandener Creek-Karte und zwei Agenten je 1000 Ticks. 124/124 Zielankünfte, darunter 22/17 Wiederbesuche; 355/386 besuchte Zellen; 0/0 von der Karte gemeldete Kollisionen; 819/816 Ersatzaktionen, 12.548 ms/Schritt im Mittel. Benchmarkziel <10 ms noch nicht erreicht. Labor-Fork bis DB-ID 100: 50 Ereignisse eines Agenten, 150 simulierte Sekunden; Biografie lesbar. Keine echte v6.15-Szene, keine reale Modellinferenz, kein Mac-/Swift-Build. Das lokale Objektfixture war älter als das letzte Remote-Exportpaket.
- Nicht fertig: versionierter Eventvertrag, vollständige Zielverwaltung, semantische Claims, echte Rig-/Mac-Abnahme, Prozess-Recovery, physische Branches, Mehragenten-Kollision und Renderer. Reihenfolge in VISION_I_Z.md beachten.

## Archiv | Ausbau nach v6.13 | 24.12.2026

**Zuerst [LIFE.md](LIFE.md) lesen.** Basis b93a6f3. Implementierung 5366438 und 1513bf6. I–Z teilweise umgesetzt. Alte Anweisungen unten sind Historie.

- Aktiver Lauf: agent/live.py → agent/decision.py → agent/journal.py und agent/cognition.py. Die vorhandene Navigation bleibt zuständig. agent/planning.py untersucht verschwundene Objekte. agent/executive.py serialisiert Modellaufträge. Die App hat einen Mind Inspector im Selbst-Fenster.
- CLI: Hintergrundbetrieb, optionaler separater Kognitionsprozess, Offline-Ruhe, Labor für mehrere Agenten, Replay und Biografie. Befehle und Grenzen in LIFE.md.
- Tests: 125 Python-Tests grün über `python3 -m unittest tests.test_cognition tests.test_autonomy tests.test_pino tests.test_pure tests.test_brain tests.test_mind tests.test_live_pure tests.test_nav tests.test_nav_grid tests.test_context`. Neun Tests aus tests.test_live_blender grün im Entwicklungsverlauf. Erkundung und Neustart nach letzten Änderungen nochmals grün. Blender 4.3.2 mit minimaler Testszene, Creek-Geometrie aus city.json, FakeBrain. Keine originale world.blend und kein echtes Modell. Exporttest Tisch und Becher grün.
- Labor Creek: zwei Agenten mit je 5000 Schritten, 1553 und 1578 besuchte Zellen, jeweils null gemeldete Kollisionen mit der Karte. 4190 und 4175 Ersatzaktionen. Gemessen 10,058 ms je Schritt im Mittel unter paralleler Testlast. Ziel unter 10 ms noch nicht nachgewiesen. Die erste Version wiederholte vier Ziele trotz Ankunft. Erreichte Zielzellen werden jetzt separat von besuchten Zellen ausgeschlossen.
- Nächste Abnahme: Swift/Xcode, echte Karten und Modell, Hot-Reload mit sichtbarer Brücke, Rig und App-Paket. Offene Funktionen stehen am Ende von LIFE.md. Keine Testszene ins Repo kopieren.

## Archiv | KI-Übergabe | 24.12.2026 nach v6.10

**A–H implementiert. Code-Commit [7c532ae](https://github.com/mrstrxnge/BlenderMind/commit/7c532ae2b90d5f1c3e4eb35bcb97f1da4ddfdeac).** Die Schritte unten sind jetzt Referenz und Prüfliste. Nicht noch einmal einbauen.

- A–C laufen standardmäßig. Schalter `--no-autopilot` deaktiviert freie automatische Züge. Chat, Aufgaben und Plan behalten Vorrang. Hot-Reload startet den Blender-Prozess neu, daher startet auch der Pilot leer.
- D und H laufen automatisch. „Wo warst du?“ liest die letzten zwei bestätigten Erkundungsankünfte. Prüfe `mind/memory.jsonl` und `exploration` in `mind/self.json`. Der Bonus ist auf ±0.10 begrenzt.
- E ist optional. `--intents` an `agent/live.py` übergeben. Dann bekommt das Modell bei freien Entscheidungen zusätzlich explore/rest über JSON-Schema oneOf angeboten. Chat behält das bisherige Schema. Das Flag wird vom App-Launcher nicht automatisch gesetzt.
- F gilt für neue Exporte mit `world/build_objekte.py` und `world/build_flatmap.py`. Alte Karten funktionieren ohne Elternangaben. Für echte Beziehungen Karte neu exportieren. IDs gelten nur innerhalb eines Exports.
- G schreibt die vorausschauende Blickrichtung nach `live.json`. Die simulierte Pose und die POV-Aufnahme am Aktionsende bleiben unverändert.

### Abnahme für 7c532ae

- 115 Python-Tests und 9 Blender-Live-Tests grün. Befehle unter „Abnahme A–C“. Python 3.12, Blender 4.3.2, FakeBrain. Blender 4.3 verwendet EEVEE_NEXT. Testszene lokal erzeugt mit char_root, observer_root und char_camera. Originale world.blend konnte der GitHub-Connector nicht liefern. Testszene gehört nicht ins Repo.
- Separater Blender-Exporttest mit Tisch und Becher bestanden. Nach Entfernen des Tisches bleibt parent_id null.
- Zwei Blender-Probeläufe mit je 30 Ticks während der Entwicklung. Beide mit 28 automatischen Zügen, FakeBrain nur bei Tick 1 und 27 für die Aktionswahl, null Kollisionen. Nach Ergänzung der Ergebnisprotokollierung für Modell-Intents beide Abläufe mit dem finalen Code und virtueller Uhr wiederholt. Ergebnisse der Wiederholung unten. Gezählt sind eindeutige 1-m-Zellen der ausgeführten Wegsegmente.
- Creek Village mit Repo-city.json. Start (24.25, 2.25), 84 Zellen, 22 Ankünfte, 0 Abbrüche.
- Synthetische flache Testkarte ohne Blocker, Bounds ±99 m. Start (−0.25, 0.25), 102 Zellen, 29 Ankünfte, 0 Abbrüche. Das lokale Originalpaket Map_200x200 war nicht verfügbar.
- Reproduktion der Wiederholung in `tests/test_autonomy.py`: `LoopTests().simulate(30, actions=[{"aktion":"warten","dauer_s":0.25},{"intent":"explore"}], flags=["--intents"])`. Anfangsneugier 1.0. Für andere Karten BM_WORLD_DIR vor Prozessstart setzen.
- Kommando „komm zu mir“ im Blender-Test. „warte 5 Sekunden“, „stop“, Chat-Priorität, Pause und Wandumweg in der Hauptschleife mit virtueller Uhr getestet.
- **Noch abnehmen:** echte Creek-Szene und eigenes Map_200x200-Paket in der macOS-App, Hot-Reload in der App, Blickvorschau am Modell und `--intents` mit echtem llama-server. Kein App-Bundle gebaut.

### Referenz für A–H

**Beispiel für fertig:** Figur steht auf freier Karte. Neugier hoch. Kein Chat. Figur wählt selbst eine unbesuchte Stelle, läuft um eine Wand und meldet das echte Ergebnis im Tick-Log. Kommt „warte 5 Sekunden“, gewinnt das Kommando. Danach neu entscheiden. Kein altes Ziel nachholen.

### Lies das zuerst

- Prüfe Branch, `git status --short`, letzte Commits und Tests. Fremde Änderungen behalten. Prüfe jede genannte Funktion im aktuellen Code.
- v6.10 hat A*, Kollision, `geh_zu`, Chat-Aufgaben, Bedürfnisse, Gedächtnis und Playback. Behalten. Kein zweiter Pathfinder. Kein neues Gehirn als separater Prozess. Kein Umbau von App, Renderer oder Modellformat in A–C.
- Lies `docs/superpowers/specs/2026-12-24-navigation-chat-design.md`. Dessen Nicht-Ziele gelten für v6.10. Hier beginnt die nächste Etappe. Der alte Entwurf weiter unten beschreibt den Stand **vor** v6.10.
- Architekturidee von [Pino](https://protocol.pinos.world/). Alle Schwellen, Gewichte, Dateinamen für neue Module und Testwerte unten sind **BlenderMind-Entscheidungen**. Pinos interner Code ist unbekannt.
- Einheiten: XY in Metern, Dauer in Sekunden, Winkel in Grad. Position immer aus `CharState.x/y`. Nie aus Bild, Text oder angezeigter Zwischenposition.
- Ablauf pro Etappe: Test schreiben → Fehler reproduzieren → kleinste Änderung → Tests ausführen → Ergebnis unten eintragen. Bei rotem Test Ursache prüfen. Kein „fertig“ ohne Nachweis.

### A | Zeit richtig zählen

**Problem im geprüften Stand:** `agent/live.py` ruft `needs.step(dt)` ohne Aktion auf. Der Aufruf mit Aktion hat `dt=0`. Damit fehlt die Erholung über Zeit. `agent/livecore.py::Playback.start` gibt Warten keine Bewegungsdauer. Ein Chat-Kommando kann eine eigene Wartefrist haben.

1. Schreibe eine reine Hilfsfunktion in `agent/pino.py`. Eingaben: Needs, Intervallbeginn, Intervallende, Aktionsname, Aktionsbeginn, Aktionsende. Verwende dieselbe Uhr wie `live.py`.
2. Teile das Intervall an den Aktionsgrenzen. Innerhalb der Aktion rufe `needs.step(teil_dt, akt=aktionsname)` auf. Außerhalb rufe `needs.step(teil_dt)` auf. Nur positive Zeiten. Keine Zeit doppelt zählen. Bestehende 5-s-Kappe pro Update behalten, dafür die letzten maximal 5 s verwenden.
3. In `live.py` vor jedem Aktionswechsel bis jetzt abrechnen. Bewegung endet bei `playback.end_t`. Für `warten` eigenes Ende setzen: Start + `dauer_s`, bei Kommando-Warten höchstens bis `task["bis"]`. Neue Aktion beendet vorige. Während einer freien Ruhezeit vor der nächsten Autopilot-Auswahl bis zum Ende warten. Chat, Stop, Aufgabe und Plan dürfen sie vorzeitig beenden. Pause schließt Intervall. Beim Fortsetzen Restzeit erhalten und Zeitbasis neu setzen. Ereignisse wie Chat und neue Zelle weiter genau einmal mit dt=0 verrechnen.
4. Test in `tests/test_autonomy.py` (neu): Start Müdigkeit und Ruhe je 0.50. Drei Sekunden warten → beide 0.47. Zwei Sekunden gehen → Müdigkeit 0.4732, Ruhe 0.4736. Prüfe `needs.v` mit Toleranz 1e-6. Zehn Sekunden Pause → keine Änderung. Teste auch ein Update über das Aktionsende hinweg.

### B | Ziel finden und bewerten

**Neue Datei** `agent/autonomy.py`. Reines Python. Keine Blender-Imports, kein Modell, kein Zufall, keine Dateioperationen. Bestehendes NavGrid als Parameter übergeben. Weder Welt noch Needs verändern.

1. `pick_goal(nav, x, y, visited, cell_of, excluded)` liefert `(tx, ty, weg_m)` oder `None`. `visited` ist `world.visited_cells`. `cell_of` ist `agent.worlddata.cell_of`. `excluded` enthält vorübergehend gesperrte 1-m-Zellen.
2. Suche um `nav.ij(x,y)` im Quadrat mit Radius `ceil(8/nav.step)` Rasterfelder. Nur `nav.ok(i,j)`. Nimm `nav.center(i,j)`. Luftlinie d im geschlossenen Bereich 2 bis 8 m. Verwerfe besuchte und gesperrte Zellen. Achtung: NavGrid hat 0.5 m, Besuchsraster 1 m. Vergleiche immer `cell_of(tx,ty)` mit visited und excluded.
3. Sortiere aufsteigend nach `(abs(d-4.0), tx, ty)`. Pro 1-m-Zelle nur ersten Punkt behalten. Prüfe höchstens die ersten 12 Punkte in dieser Reihenfolge per `nav.path(x,y,tx,ty)`. Leerer Pfad oder None → weiter. Summiere euklidische XY-Segmentlängen ab echter Startposition. Über 12 m → weiter. Gib ersten gültigen Treffer zurück. Sonst None. Das heißt nur „kein lokaler Treffer“.
4. `choose(v, goal, repeats)` erhält `needs.v`, Ergebnis aus Schritt 3 und Anzahl direkt vorangegangener Autopilot-Wartezüge. Liefert `"explore"`, `"rest"` oder `None`. Berechne ohne Rundung:

```text
rest    = max(v["muedigkeit"], v["ruhe"]) - 0.10 * min(repeats, 3)
explore = v["neugier"] - 0.02 * weg_m
```

5. Ohne Ziel entfällt explore. Höchster Wert gewinnt. Bei Gleichstand gewinnt rest. Ist der höchste Wert kleiner als 0.45, gib None zurück. Gesellschaft bleibt dem bestehenden Chat-/Modellpfad überlassen. Kein automatisches Verfolgen des Beobachters.
6. Tests: Neugier 0.80, Weg 4 m, Müdigkeit 0.30, Ruhe 0.20 → explore mit 0.72. Müdigkeit 0.90 und repeats=0 → rest. Kein Ziel und beide Ruhewerte 0.20 → None. Teste Gleichstand, exakt 0.45, negative Koordinaten, gesperrte Zelle, Wand ohne Durchgang, maximal 12 Pfadabfragen und identische Ausgabe bei gleicher Eingabe.

### C | Autopilot anschließen

**Datei** `agent/live.py`, im vorhandenen Block `if due and not pending_stop`. Behalte genau einen Weg zur Ausführung über `result_q` und `playback.start`. Letzteres ruft bereits `apply_action` auf. Doppelter Aufruf bewegt die Figur doppelt.

1. Priorität strikt von oben nach unten. Erste passende Zeile gewinnt. Maximal eine Aktion pro Tick.

| Bedingung | Tun |
|---|---|
| Pause, Shutdown, laufendes Playback oder laufende Entscheidung | Keine neue Entscheidung starten. Bestehende Steuerung behalten. |
| `gate.pending` oder `gate.force` | Freies Ziel löschen. Bestehenden Chatpfad nehmen. |
| `task` vorhanden | Freies Ziel löschen. Nur `_task_item(now)`. Ist die Aufgabe gerade beendet, diesen Durchlauf keine freie Aktion starten. |
| `plan_queue` gefüllt | Freies Ziel löschen. Genau einen Eintrag wie bisher ausführen. |
| `--no-autopilot`, erste Entscheidung nach Prozessstart (auch nach Resume eines gespeicherten Laufs), Langeweile ≥70, neue Objekte oder 25 Autopilot-Aktionen in Folge | Freies Ziel löschen. Normale Modellentscheidung. |
| Freies Ziel vorhanden | Dasselbe Ziel weiterverfolgen. |
| Sonst | B aufrufen. Bei None normale Modellentscheidung. |

2. Ersetze den alten Warte-Zweig mit `P.autopilot_ok` an dieser Stelle. Dessen Bedingung „letzte Aktion = warten“ würde Erkundung verhindern. Bestehende Funktion und ihre Tests behalten. Neue Zelle allein beendet keinen Weg.
3. Freies Ziel nur im RAM als `auto_goal = (tx,ty)`. Niemals in `task` oder `plan_queue` schreiben. Bei neuem Kommando inklusive Stop, Kartenwechsel, Hot-Reload oder Reset sofort verwerfen. Stop darf im selben Durchlauf keine neue freie Bewegung auslösen. Bereits eingereihte veraltete Autopilot-Items vor `playback.start` verwerfen und `inflight` freigeben. Bereits angewandte Bewegung nicht zurückspulen.
4. Bei rest: `warten`, `dauer_s=3.0`. Bei explore: internes Aktionsformat aus `_task_item` kopieren, `aktion="geh_zu"`, `_ziel=auto_goal`, `_tol=0.5`, `dauer_s=3.0`. Beide ohne Sprache, Merktext oder Folgeplan. `source="autopilot"`, Tokenzahlen 0. Keine Kommando-Statuszeile. Kein `brain.decide` für diese Aktion. Hintergrundreflexion separat lassen.
5. Wertung nach jeder ausgeführten Autopilot-Bewegung in dieser Reihenfolge:
   - `arrived` wahr → Erfolg. Ziel löschen. Zähler für dieses Ziel löschen.
   - Sonst `blocked`, `stuck`, `collided` oder `moved_m < 0.05` → Fehlschlag. Sonst Fehlschlagserie auf 0 setzen. Fehlende boolesche Felder gelten als falsch, fehlendes `moved_m` als 0.
   - Zwei Fehlschläge in Folge oder sechs Bewegungen zum selben Ziel ohne Ankunft → aufgeben. Zielzelle für die nächsten zehn abgeschlossenen Ticks sperren. Beispiel: Abbruch in Tick 20, gesperrt in 21–30, frei ab 31. Ziel und Zielzähler löschen. Nie Ankunft vortäuschen.
   - Sonst Ziel behalten. Nächster Zug startet vom neuen CharState. Nie direkt `state.x/y` setzen.
6. `still` zählt alle direkt aufeinanderfolgenden ausgeführten Autopilot-Aktionen. `repeats` zählt nur aufeinanderfolgende Autopilot-Wartezüge. Bei jeder anderen ausgeführten Aktion jeweiligen Zähler auf 0 setzen. Kartenwechsel löscht auch Sperren und Zähler.
7. Tick-Log erweitern um `auto_intent`, `auto_goal_xy`, `auto_result` für Autopilot-Aktionen. Werte für Ergebnis: `rest`, `moving`, `retry`, `arrived`, `aborted`. `retry` bedeutet Fehlschlag mit weiterem Versuch, `moving` bedeutet Fortschritt ohne Ankunft. Bei Ankunft/Abbruch das eben verwendete Ziel loggen. Bei rest Ziel null. Bestehendes `quelle` behalten.
8. Tests mit FakeBrain: Nach Starttick hohe Neugier erzwingen. Hindernis mit Durchgang → Umweg und Ankunft. Zwei Blockaden → Abbruch. Chat, Stop, Aufgabe, Queue, Pause, Kartenwechsel und `--no-autopilot` einzeln prüfen. Nach 25 automatischen Zügen ohne höhere Priorität genau eine Modellentscheidung. Kein zusätzlicher Modellaufruf pro Wegpunkt.

### Abnahme A–C

Im Repo-Stamm ausführen. Erster Befehl für A/B und nach C. Zweiter Befehl mit verfügbarer Blender-Installation. Direkte Blender-Aufrufe immer mit `--python-exit-code 1`.

```bash
python3 -m unittest tests.test_autonomy tests.test_pino tests.test_pure tests.test_brain tests.test_mind tests.test_live_pure tests.test_nav tests.test_nav_grid tests.test_context
python3 -m unittest tests.test_live_blender
```

- Auf Creek Village und Map_200x200 je einen Lauf mit 30 abgeschlossenen Ticks prüfen. Karte, Startposition, Zahl neuer Besuchszellen, Ankünfte, Abbrüche und Modellentscheidungen festhalten. Zusätzlich „komm zu mir“, „warte 5 Sekunden“, „stop“ einzeln prüfen. Log muss zum tatsächlichen Weg passen.
- Fehlt Blender oder eine Karte, markiere genau diesen Test als **nicht ausgeführt** und schreibe den Grund dazu. Keine alten Testzahlen übernehmen.
- Ergebnis und noch fehlende Abnahmen stehen oben.

### D–H | Umgesetzte Erweiterungen

**D · Erinnerungen und Fakten.** `agent/mind.py::add_memory` um optionale Felder `tags` (Liste) und `source_tick` (Zahl oder null) erweitern. Alte Einträge ohne Felder lesbar halten. Für echte Ankunft Tags `["ort","ankunft"]`, für Abbruch `["ort","blockade"]`. Pro abgeschlossenem Ziel genau ein Ereignis aus dem Ergebnis von C. Zwischenpunkte nicht als Ankunft speichern. Bei „Wo warst du?“ die letzten zwei bestätigten Ankünfte nach absteigender Eintrags-ID liefern. Keine Treffer → „Keine bestätigte Ankunft gespeichert.“ Modelltext allein gilt nie als Beleg. Test: Abbruch nach früherer Ankunft darf die Antwort nicht verfälschen.

**E · Modell wählt Absicht.** In `agent/brain.py` einen optionalen Adapter für `{"intent":"explore"}` und `{"intent":"rest"}` ergänzen. Nur diese beiden Werte, keine zusätzlichen Schlüssel. Ziel immer in B berechnen. Ungültige Absicht oder explore ohne Ziel → einmal 1 s warten und Warnung loggen. Alte gültige Aktionen und Chat unverändert lassen. Test: Modell liefert eigene Koordinaten → keine Bewegung. Keine zweite Modellanfrage zur Reparatur.

**F · Objektbeziehungen.** In `world/build_objekte.py` explizite Elternbeziehung aus Blender als optionales `parent_id` exportieren. Nur auf ein ebenfalls exportiertes Objekt derselben Karte verweisen. Sonst null. In `agent/worlddata.py` alte Karten ohne Feld laden. Test: Tisch mit untergeordnetem Becher, danach Karte ohne Tisch. Keine Beziehung aus bloßer Nähe erfinden. Keine neuen Aktionen zum Greifen, Öffnen oder Essen.

**G · Bewegung und Blick.** In `agent/livecore.py` die vorhandene Playback-Bahn rein lesend bei `min(now + 0.9, end_t)` abtasten. Aktuellen und zukünftigen XY-Punkt für Blickrichtung verwenden. Bei Abstand unter 0.01 m bisherige Blickrichtung behalten. Nur visuelle Ausrichtung ändern. Niemals Physik, Weg oder Ankunftszeit verändern. Test: identischer Endzustand mit und ohne Blickvorschau, auch bei 90°-Kurve und Pause.

**H · Lernen bei bestehender Reflexion.** Nur bestätigte Ergebnisse aus D verarbeiten. Pro neuem explore-Erfolg +0.01, pro Abbruch −0.01 auf einen gespeicherten explore-Bonus. Nach jedem Ereignis auf [−0.10, +0.10] begrenzen. Start 0. Bonus in B vor Auswahl zum explore-Wert addieren. Letzte verarbeitete Eintrags-ID zusammen mit Bonus speichern. Zweite Reflexion ohne neue Ereignisse ändert nichts. Test: Neustart, dieselbe Erinnerung zweimal lesen → Bonus nur einmal ändern. Keine Erinnerungen löschen.

**Weiterhin offen:** Eigene Stimmungsachsen, echte Fuß-IK, dynamische Hindernisse und ein separater Socket-Dienst brauchen eigene Spezifikationen. Keine davon ist Voraussetzung für A–H.

## Archiv | Stand v6.10 (24.12.2026) — Navigation + Chat-Kommandos (Etappen 1–3 umgesetzt)
- Neu: `agent/navgrid.py` (0,5-m-Raster + A*, Ecken-Regel, nearest), `agent/kommando.py` (Parser: kommen/folgen/warten/stop/wo/gehen_zu + Objektsuche), `worlddata.nav_grid()` + `OBJECTS` aus `objekte.json` (Geometrie, keine Aufgaben), `act.py`-Aktion `geh_zu` (+ `zu_beobachter` delegiert), Aufgaben-Slot + Statuszeilen (`von: system`) in `live.py`, `task_line` im Zustand, `world/build_objekte.py`, `objekte.json` im Kartenpaket + Repo (Creek 4753 Objekte).
- Prioritäten im Tick: offene Chatfrage (LLM) > Kommando-Aufgabe (Code, `quelle: kommando`) > Plan-Queue > Autopilot > LLM. Befehle kosten **keinen** Modellaufruf; Statuszeilen schreibt der Code („→ Ich komme zu dir (6.0 m).“ → „✓ Bei dir angekommen.“).
- Tests: 96 pure (inkl. `test_nav_grid.py` A*/Parser/Objekte) + 8 Live-Blender (neuer `test_command_kommen_via_parser`) OK; Flat-Map-Probe: „komm zu mir“ → 2 Schritte (7,2 m), exakt beim Beobachter, dann normaler LLM-Betrieb.
- Spec: `docs/superpowers/specs/2026-12-24-navigation-chat-design.md`. Offen (später): LLM-Intent-Mini-Schema, gewichteter Autopilot, Memory-Fragen-Tagging.

## Archiv vor v6.10 | Architekturentwurf (24.12.2026) — Pino-inspirierte, weltbewusste Navigation
**Historisch. Die Angaben zum damaligen Ist-Zustand und die Schritte 1–3 sind durch v6.10 überholt. Für neue Arbeit gilt die KI-Übergabe oben.** Dieser Abschnitt hält die Architekturentscheidung aus dem Gespräch fest. Er ist kein Bericht über bereits vorhandene Funktionen und soll vor der Umsetzung gegen den aktuellen Code geprüft werden.

### Leitgedanke
Pinos relevante Architekturidee ist die klare Trennung zwischen Entscheidungsinstanz („Mind“) und Welt („World“): Die Mind formuliert eine Absicht bzw. wählt eine angebotene Möglichkeit; die Welt kennt ihren Zustand, führt die Aktion aus und meldet das Ergebnis zurück. Bedürfnisse und Teile des Autopiloten können deterministisch außerhalb des LLM laufen.

Für BlenderMind übernehmen wir dieses **Prinzip der Zuständigkeitstrennung**, nicht Pinos unbekannte Implementierungsdetails. Öffentlich zugängliche Informationen belegen keine konkrete Pino-Wegfindung (z. B. A*, NavMesh oder Wegpunktgraph). Daher nicht behaupten oder voraussetzen, dass Pino einen bestimmten Pathfinder verwendet.

### Ist-Zustand im BlenderMind-Repository
- `agent/worlddata.py`: `city.json` liefert aktuell primär Physik-/Kartendaten: Bounds, Boden-/Höhenkarte, Spawn und Blocker. Der Modul-Docstring sagt ausdrücklich: keine Objektliste und keine festen Ziele.
- `World.reachable_cells()` berechnet derzeit Rasterzellen für die Abdeckungsstatistik. Das ist **noch kein Navigationsgraph und kein Pathfinder**.
- `agent/act.py`: `gehen` bewegt relativ zur Blickrichtung; bei Kollision wird angehalten. `zu_beobachter` läuft direkt auf die bekannte Beobachterposition zu und stoppt bei einem Hindernis. Es gibt dabei noch keine globale Umgehungsroute.
- `agent/observe.py`: Das LLM erhält ein POV-Bild sowie Zustandstext und fünf Boden-Abstandsmessungen.
- `agent/brain.py`: Das aktuelle Aktionsschema lässt das Modell niedrigstufige Aktionen wie `gehen`, `drehen`, `warten` und `zu_beobachter` wählen.
- `agent/pino.py`: Bedürfnisse, Angebote, Übung/Skills und Wiederholungswächter laufen deterministisch. Der vorhandene `autopilot_ok`-Mechanismus ist noch kein allgemeiner Ziel-Autopilot, der selbstständig neue Weltziele auswählt.

Wichtig: Die frühere `gehe_nach`-/Objektziel-Lösung wurde bewusst entfernt. Keine feste Objektliste und keine hartcodierten Interaktionen wieder einführen.

### Zielarchitektur
Die KI soll **Absichten** wählen, nicht Weltkoordinaten, Pfade oder einzelne Physikschritte berechnen. Die aktuelle Position kommt immer aus dem Simulationszustand (`CharState`), niemals aus einer Schätzung des Screenshots.

```
LLM / deterministischer Autopilot
            │
            ▼
       Intent-Vertrag
  (z. B. explore, wander, approach_observer, wait)
            │
            ▼
        Goal Resolver
  (Absicht → erreichbarer Weltzielpunkt)
            │
            ▼
     Navigation / A*
  (Start = CharState, Ziel = World-Koordinate)
            │
            ▼
    Bewegungs-Controller
  (Wegpunkte ablaufen, Fortschritt prüfen)
            │
            ▼
   Kinematik + Kollision (act/geometry)
            │
            └── Ergebnis / Blockade / Ankunft
                       zurück an World und Mind
```

**Zuständigkeiten**
1. **Mind / LLM:** wählt eine verständliche Absicht und begründet sie knapp. Es muss weder XYZ-Koordinaten schätzen noch Wegfindung betreiben.
2. **World / Simulation:** kennt Positionen, Kartenbegrenzungen, Höhen, Blocker, begehbare Flächen und den Beobachter. Sie validiert Ziele und Aktionen.
3. **Goal Resolver:** übersetzt eine Absicht oder Ziel-ID in einen gültigen, erreichbaren Punkt. Ungültige/unerreichbare Ziele werden abgelehnt oder auf einen nahegelegenen gültigen Punkt abgebildet.
4. **Pathfinder:** berechnet deterministisch eine Route. Als erster Kandidat A* auf einem aus den vorhandenen Kartendaten abgeleiteten Navigationsraster.
5. **Controller:** läuft die Route ab, meldet Ankunft/Blockade/Stuck und fordert bei Bedarf eine Neuberechnung an.
6. **Kollision/Physik:** bleibt normale Programmierung. Keine LLM-Aufrufe pro Bewegungsframe oder pro Navigationsrasterzelle.

### Intent-Schnittstelle (Vorschlag)
Zunächst nur wenige, hochrangige Intents. Beispiel für ein späteres, schema-validiertes LLM-Ergebnis:

```json
{
  "intent": "explore",
  "target_id": null,
  "reason": "Ich möchte eine neue Gegend erkunden."
}
```

Vorgeschlagene erste Intents:
- `explore`: einen noch wenig erkundeten, erreichbaren Bereich ansteuern.
- `wander`: selbstständig einen sinnvollen erreichbaren Zielpunkt wählen.
- `approach_observer`: zur bekannten Position aus `observer.json` navigieren.
- `wait`: stehen bleiben/ruhen.
- `look_around`: vor Ort die Blickrichtung ändern, ohne einen Weg zu starten.

Regeln:
- Im LLM-Vertrag zunächst **keine freien XYZ-Koordinaten**.
- `target_id` nur verwenden, wenn die World-Schicht diese ID tatsächlich angeboten hat.
- Modellantwort strikt per JSON-Schema validieren; unbekannte Intents → sicherer Fallback (z. B. warten oder wander).
- Die bestehende Aktions-/Plan-Warteschlange nicht blind entfernen. Migration schrittweise und rückwärtskompatibel durchführen.

### Zielwahl ohne feste Objektliste
Für den ersten Navigationsausbau braucht BlenderMind keine semantische Objektliste. Die World-Schicht kann Ziele aus der Karte selbst erzeugen:
- erreichbare, noch nicht besuchte Rasterbereiche bzw. „Frontiers“ an der Grenze zwischen erkundetem und unbekanntem Bereich;
- alternative erreichbare Punkte, wenn eine Frontier nicht mehr erreichbar ist;
- den Beobachter als Sonderziel, weil dessen Position bereits bekannt ist.

Ein deterministischer Autopilot kann Ziele gewichten, z. B. nach Neuheit/Erkundungswert, Entfernung bzw. Routenkosten, Wiederholungsvermeidung und aktuellem Bedürfnisdruck. Eine kleine Zufallskomponente mit festgehaltenem Seed ist für Abwechslung möglich. Der Autopilot soll nicht nur eine Warteaktion endlos fortsetzen, sondern bei passender Situation selbstständig ein neues erreichbares Ziel wählen. Das LLM wird nur bei sinnvollen Entscheidungsereignissen gefragt (z. B. neue Chatnachricht, Ziel erreicht, festgefahren, neue relevante Beobachtung oder Autopilot braucht eine Absichtsentscheidung).

### Navigationstechnische Leitplanken
- Navigationsraster aus `bounds`, `blockers` und `heightmap` ableiten; Rasterauflösung konfigurierbar halten (0,5 m als Startwert prüfen, nicht ungeprüft festschreiben).
- Begehbarkeit mit Figurenradius plus Sicherheitsmarge prüfen (Hindernisse gedanklich um den Figurenradius erweitern / Clearance berücksichtigen).
- Höhenunterschiede bzw. Steigungen anhand der Höhenkarte begrenzen.
- Diagonales Durchschneiden von Hindernisecken verhindern.
- Erreichbare Komponenten beim Kartenladen berechnen oder cachen; nach Karten-Hot-Reload neu aufbauen.
- A* zunächst auf dem Raster; später bei Bedarf auf Navmesh oder hierarchischem Graphen optimieren. Keine vorzeitige komplexe Navigationsinfrastruktur.
- Controller folgt Wegpunkten mit der vorhandenen Geschwindigkeit/Kollision. Bei Blockade, Stuck oder Kartenänderung Route neu berechnen; nicht das LLM zur Kollisionslösung befragen.
- `livecore.Playback.start()` unterstützt bereits mehrteilige `result.path`-Segmente. Prüfen, ob diese bestehende Fähigkeit für die Animation einer A*-Route genutzt werden kann.

### Verhältnis zur visuellen Wahrnehmung
Das POV-Bild bleibt wichtig für Persönlichkeit, Orientierung und das Erkennen dessen, was der Agent sehen kann. Für **freie Erkundung** muss das LLM aber keine Bildpixel in Weltkoordinaten umrechnen: Die World-Schicht kann sichere Frontier-/Erkundungsziele bereitstellen.

Ein späterer Sonderfall ist ein rein visuell erkanntes Ziel, das nicht in Kartendaten annotiert ist (z. B. „geh zu dem Baum links“). Dafür ist noch eine Grounding-Erweiterung nötig, etwa:
- virtuelle Bildmarker, die auf gültige Navigationsziele abgebildet sind; oder
- Bildkoordinate + Blender-Ray-Cast/Projektion + Suche nach einem nahen begehbaren Punkt.

Diese Bild-zu-Welt-Abbildung ist **nicht Teil des ersten Navigations-MVPs**. Marker sind eine optionale Brücke für visuelle Zielauswahl, nicht die Grundlage der gesamten Navigation.

### Abgrenzung / Nicht-Ziele
- Keine KI-Interaktion mit Weltobjekten in diesem Schritt (kein Greifen, Öffnen, Benutzen, Sammeln o. Ä.).
- Keine Rückkehr zu einer fest codierten Objektliste oder zu festen Spielaufgaben.
- Bedürfnisse, Langeweile, Gedächtnis, Chat, Physik, Kollision, Wegfindung und Bewegungs-Playback bleiben deterministische Software, wo sinnvoll.
- Nicht jeden Tick und nicht jeden Frame das LLM aufrufen.
- Keine Behauptung, Pinos interner Pathfinder sei bekannt oder werde exakt nachgebaut.

### Umsetzung in kleinen Schritten
1. **Tests/Spezifikation:** Navigationsraster aus den aktuellen Kartendaten erzeugen; freie/gesperrte Zellen, Clearance, Höhenübergänge und Komponenten testen.
2. **A* isoliert:** reinen Pathfinder ohne Blender-Abhängigkeit implementieren und mit künstlichen Karten testen (gerade Strecke, Hindernis-Umweg, Sackgasse, kein Pfad, Rand, diagonale Ecke).
3. **Route ausführen:** Route als Wegpunktliste an `act.py`/Controller geben; Kollision und Stuck-Erkennung testen; `Playback`-Pfadsegmente prüfen.
4. **World-Ziele:** Frontier-/Erkundungsziele deterministisch erzeugen; `wander` und `explore` zunächst ohne LLM testen.
5. **Intent-Adapter:** erst danach das LLM-Schema um hochrangige Intents ergänzen und bestehende Aktionen schrittweise migrieren.
6. **Evaluation:** auf Creek Village und Map_200x200 testen: erreichbare Ziele, Umwege um Blocker, kein Festfahren, sinnvolle Frontier-Abdeckung, reproduzierbare Entscheidungen, Karten-Hot-Reload.

### Abnahmekriterien für den ersten Navigations-MVP
- Startpunkt ist immer exakt der aktuelle `CharState`.
- Ein gültiges Ziel wird über einen kollisionsfreien Pfad erreicht, sofern es in derselben erreichbaren Komponente liegt.
- Bei nicht erreichbarem Ziel wird kein Endlosversuch gestartet; World liefert einen klaren Fehler/Fallback.
- Blockaden und Stuck führen zu begrenzter Neuberechnung, anschließend zu einem sauberen Abbruch oder neuen Ziel.
- Freie Erkundung funktioniert ohne Objektliste und ohne Modellaufruf pro Bewegungsframe.
- Das bestehende POV-/Chat-/Gedächtnisverhalten bleibt erhalten.
- Keine Weltobjekt-Interaktionen werden nebenbei eingeführt.

## Stand v6.9 (24.12.2026) — „Komm zu mir" funktioniert: Aktion zu_beobachter
- Befund aus Lukas' Lauf: Wesen sagte „Ich komme sofort zu dir!", wählte aber nur relatives gehen in Zufallsrichtung — es gab keine Möglichkeit, zum Beobachter zu navigieren (nur Winkelwort „26 m hinter dir" + relative Züge); nach 1–2 Zügen verlor es das Ziel (Müdigkeit/Langeweile).
- Fix: neue Aktion `zu_beobachter` (geht zielgerichtet bis dauer_s ≤3 s ≈3,6 m, dreht sich selbst zu ihm, stoppt bei 1,2 m; Kollision/Rand normal; ohne frisches observer.json → bleibt stehen). Observer-Zeile nennt jetzt auch Relativwinkel (z.B. „+0°") + Hinweis „Mit zu_beobachter läufst du zu ihm, plane weitere Züge"; Ergebnis: „… noch 4,4 m — weiter mit zu_beobachter"; ChatGate-AUFGABE + Prompt erwähnen zu_beobachter; Angebot bei Gesellschaft enthält zu_beobachter; plan-Strings „zu_beobachter 3" erlaubt; Playback animiert es.
- Tests: 89 pure OK (neuer test_zu_beobachter_laeuft_hin), test_nav/brain/pino auf 4 Aktionen. Echter 4B-Test (Beobachter 8 m nördlich, Chat „komm bitte zu mir"): Tick 1 zu_beobachter 3.0 → 3,6 m; Queue Tick 2 zu_beobachter 3.0 → „Beim Beobachter angekommen (1.2 m)" bei (24.25, 9.09) vs (24.25, 10.25); Antwort „Komme gerne zu dir, ich sehe dich schon."

## Stand v6.8 (24.12.2026) — Hot-Reload + Blender-Live-Ansicht
- Hot-Reload im Betrieb: `Engine.startMapWatcher` prüft 1×/s source.blend (aktive eigene Karte). Neuer mtime (≥0,8 s alt) → `build_flatmap.py` im Hintergrund → `game.reload(...)` (SceneController.reload: Szene/Kamera/Spieler neu, Timer/Key-Monitor bleiben) + KI-Blender wird neu gestartet (`expectedBlenderRestart`, blenderFinished ignoriert alten Exit). Getestet: touch 21:27:14 → reload.log 21:27:17 → world/live/city neu, Blender-PID 67508→67529, App läuft weiter.
- Live-Ansicht: `build_flatmap.py` baut zusätzlich `live.blend` (beide Figuren sichtbar, Originalgröße 1,75/1,65 m, `live_camera` folgt der KI, Script als Textblock) ; `world/blender_live_view.py` (bpy.app.timers, 0,12 s) liest `~/Library/Application Support/BlenderMind/live_view.json` (App schreibt being+observer inkl. Bodenhöhe in pollLive/writeObserver) und bewegt char_root/observer_root/live_camera; erster Tick setzt Viewport auf Kameraperspektive. Menü-▶ (`Engine.openLiveView`) startet `/Applications/Blender.app` mit `live.blend -P world/blender_live_view.py`. Getestet: Script-Test bewegte char_root auf (-1.5; 21.64), Kamera folgte.
- Blender hat keine eingebaute Live-Sync-Funktion zu fremden Apps — Script+Datei ist der übliche Weg (Addons wie Live-Link sind auch nachinstalliert).
- Bundle: world/*.py wird mitkopiert (inkl. blender_live_view.py). Keine Blender-Grundfunktion für Live-Sync; SceneKit bleibt Spielansicht.

## Stand v6.7 (24.12.2026) — Map in Blender bearbeiten ohne manuelles Konvertieren
- Kartenpaket enthält jetzt `source.blend` (bearbeitbare Map; Kopie von Lukas' Desktop-Datei). App-Start prüft bei eigenen Karten: source.blend neuer als world.blend/city.json/city.usdz → baut automatisch neu (`Engine.rebuildStaleMaps` ruft gebündeltes Blender mit `world/build_flatmap.py` + `BM_PACK_DIR`). Getestet: touch source → App-Start → world.blend/city.json neu (1–2 s).
- `world/build_flatmap.py` generalisiert: Boden = flächengrößtes Mesh (Name ground/terrain/map/floor bevorzugt), Physik-Raycasts 0,5 m über ganze Karte mit Überhang-/Steig-Regeln (LOW_STEP 0,45, HEADROOM 1,35), Blocker-Row-Merge-Bug gefixt (794 → 8), city.usdz exportiert ALLE Karten-Meshes; Paketname = Ordnername; `tools/rebuild_map.sh <pack>` für CLI.
- Menü: Stift-Button neben eigenen Karten mit source.blend → `editMap` öffnet source.blend im Standard-Blender (`NSWorkspace.open`); Hinweistext aktualisiert.
- Bundle: `build_app.sh` kopiert `world/*.py` (Builder) + `assets/chars/{worker.fbx,character-knight.glb}` (1,7 MB) mit, damit der Auto-Neubau in der App funktioniert.
- Map_200x200 neu gebaut: 396×396-Raster, 155 236 begehbare Zellen, 8 Blocker, Spawn (-0,25; 0,25).

## Stand v6.6 (24.12.2026) — Zweite Karte: Map 200×200 (Lukas' Desktop-Blend)
- `Desktop/Map_200x200.blend` = eine grüne 200×200-m-Ebene (1 Mesh `Map_200x200`, Material MapGround, z=0). Neuer Builder `world/build_flatmap.py` (generisch für einfache Ebenen): `BM_PACK_DIR=<pack> blender -b <map>.blend -P world/build_flatmap.py` → world.blend (Worker 1,75 m/Ritter/Kameras, Himmel aufgehellt, EEVEE 448×336), city.json (Bounds ±99, Höhenkarte 198×198 flach, 4 Randblocker, Spawn 0,0), city.usdz (Ebene, Y-up), char_robot.usdz.
- Paket liegt in `~/Library/Application Support/BlenderMind/maps/Map_200x200/`; `active_map.txt` = `Map_200x200` (also vorausgewählt im Startmenü). Altes Creek-Mind archiviert → `mind_creek_v64`.
- App-Testlauf (BM_SKIP_MENU=1): 55 Ticks, live.json ok, 0 Tracebacks. Python-Gegenprobe: 39 204 reachable Zellen, Spawn frei.

## Stand v6.5 (24.12.2026) — Karten-Startmenü
- App-Start zeigt Overlay „Karte wählen" (`Engine.showMapMenu`, `ContentView.mapMenu`): builtin `Resources/world` + `~/Library/Application Support/BlenderMind/maps/<Name>/` (city.json, city.usdz, world.blend [+ char_robot.usdz]); Auswahl in `active_map.txt`; Wechsel = Neustart mit `BM_SKIP_MENU=1`; Abnahme/Start-ohne-Menü via `BM_SKIP_MENU=1`.
- `Engine.worldDir` für alle Weltpfade; Blender-Prozess bekommt `BM_WORLD_DIR`; `agent/worlddata.py` liest city.json von dort.
- Map-Format: Quelle `.blend` (Blender, Z-up, Meter) + optional `.glb` (glTF 2.0, Y-up, Meter); fertiges Paket = Ordner mit city.json (Physik), city.usdz (Anzeige), world.blend (KI), char_robot.usdz. Bau: `world/build_creek.py` (TERRAIN_NAME/WALK_WHITELIST/Spawn anpassen) + `world/convert_glb.py` (GLB-Pfad).

## Stand v6.4 (24.12.2026) — Flacher + einfach + Bach-Fläche
- Auf Lukas' Wunsch: Map-Hochachse × 0,6 (`map_scale` in `build_creek.py`, `exp.scale` in `convert_glb.py`); Gras + kleine Details gelöscht (`REMOVE_KEYWORDS`: V5_* etc. → 19 630 → 4 881 Meshes; GLB-Kopie 11 124); Bach = einfache blaue Fläche `m_wasser` ohne Animation; 839 Blocker, 33 077 Zellen, Spawn z 3,22. Tests 88/6/7 grün, POV + SceneKit-Snapshot geprüft.
- Merke: Lukas will die Map inzwischen bewusst vereinfacht (nicht mehr 1:1), Figuren bleiben echte Größe (Häuser niedriger).

## Stand v6.3 (24.12.2026) — Trittfallen + dunkle Map
- Trittfallen-Ursache: Top-down-Raycasts trafen Baumkronen/Dachtraufen über begehbarem Boden → ganze Zellen blockiert (unsichtbare Wände unter Bäumen/Traufen); 1-m-Raster + Radius 0,3 machte Gassen dicht.
- Fix: `world/build_creek.py` 0,5-m-Raster, Überhang-Regel (zweiter Ray ≤1,35 m über Boden; nur Wände/Zäune/Kisten/Felsen/Stämme/Wasser blockieren), 32 852 begehbare Zellen (8 213 m²), 1 166 Blocker, Spawn (24,25; 2,25); `CHAR_RADIUS`/`playerRadius` 0,22.
- Dunkle Map: GLB ohne Texturen, Terrain/Gras/Laub/Borke nur Vertexfarben (COLOR_0) → SceneKit schwarz. `world/convert_glb.py` setzt mittlere Vertexfarbe als Base-Color (10 Mats) → grün (SceneKit-Snapshot geprüft).

## Stand v6.2 (24.12.2026) — Hobby „malen" entfernt (Pino-Klon)
- Auf Lukas' Wunsch: kein hardcodiertes Hobby. Aktionen nur gehen/drehen/warten; `agent/art.py` gelöscht; `kunst/`-Ordner/Zähler/„malen"-Fähigkeit weg; Bedürfnis „Ausdruck" weg (4: Müdigkeit, Neugier, Gesellschaft, Ruhe); Angebot/Autopilot/Prompt/Schema/Validierung ohne malen.
- Tests: 88 pure + 7 Live-Blender OK; echter 4B-Lauf OK (Chat-Antwort inhaltlich).

## Stand Chat-Fix (24.12.2026)
- Chat-Bug: Wesen sagte nur „Hallo, wie geht es dir?“ statt zu antworten. Ursache: schwache Prompt-Regel („sagen meist ''“) + 4B-Modell grüßte; Floskel wiederholte sich.
- Fix in `agent/livecore.py` (ChatGate: AUFGABE-JETZT-Zeile + Floskel-/Wiederholungsfilter bis 3 Versuche), `agent/brain.py` (Prompt-Regel). Echter 4B-Test: „Ich erkunde neue Ecken und male gerne.“
- Perf-Fix vorher: 7-Mio-Tris-Map + 4×MSAA + Schatten → 30 fps; jetzt MSAA/Schatten aus (BM_AA/BM_SHADOW), Messhaken BM_FORCE_PLAY/BM_FPS_FILE; gemessen 120 fps.

## Stand v6.1 (Map 1:1 — 24.12.2026, Nachtrag)
- Korrektur: v6 hatte die Map eigenmächtig beschnitten/verschmolzen (falsch). Jetzt **1:1**: `world/build_creek.py` öffnet `assets/creek/Creek_Village_V5.blend` und lässt alles (19 844 Objekte inkl. Gras, Quell-Licht „Warm late afternoon sun", Quell-Kameras, Animation); nur Worker/Ritter/char_camera/god_camera ergänzt. world.blend 69,7 MB. `world/convert_glb.py`: gelieferte `assets/creek/Creek_Village_V5_Static.glb` → `world/city.usdz` 42,8 MB (Y-up; BBox x ±55, y −4..25,65, z ±52).
- Physik ganze Map (1 m-Raster 108×100): 2 571 begehbare Zellen, 259 Blocker, Höhenkarte 108×100, Spawn (24,5; 2,5) z 5,4 Blick Norden. pure 88 · Szene 6 · Live 7 OK; 4B-Lauf 10 Ticks: 7,2 m, latency 3,64 s, Render p50 1 275 ms (EEVEE volle Szene).
- App still testen: `BM_NO_FOREGROUND=1` im AppDelegate + `open -g` in acceptance_app.sh (kein Fokusklau). Hintergrundjobs ohne notify.
- Merke: Lukas will Map-Assets **unverändert** nutzen (kein Crop/Join/Delete); eigener kleiner Pino, keine 1:1-Kopie von Pino.

## Stand v6 (Creek Village, keine Objekte, Pino komplett — 24.12.2026, später Abend)
- Welt: **Creek Village** aus `assets/creek/Creek_Village_V5.blend` (Lukas' Download) via `world/build_creek.py` (Dorfkern 52×50 m, 31 Material-Meshes `cv_*`, Höhenkarte, 6504 begehbare Zellen, 494 Blocker). `city.json`: nur name/bounds/ground_z/heightmap/spawn/blockers. Spawn (24,25; 2,25) z 5,37, Blick Norden.
- **Nichts hartcodiert:** Aktionen nur gehen/drehen/warten/malen; `gehe_nach`, `OBJECTS`, `SIGHT`, Bälle, `seen`, `Im Blickfeld`, `beschreiben` entfernt (worlddata/act/observe/brain/mind/scene/GameScene.swift). KI sieht ihr Kamerabild + Physik-Abstände.
- Pino komplett: DELTA (Kontext-Dedup, mem-Signatur ohne Tick-Präfix), CLASSIFY (`stufe`), EXPLORE (`rut_score`), ADAPT (`heartbeat_factor`).
- Tests: pure 88 · Szene 6 · Live-Blender 7. Echter 4B-Lauf 10 Ticks: 1 Modellaufruf, gehen+Drehen+Warten-Queue, dann Autopilot.
- Neue Assets/Lizenzen: `assets/creek/` (JadeRealms Commercial-1.0 — Nutzung im Werk ok, kein Roh-Weiterverkauf), `assets/forest|dungeon|chars` bleiben.
- Speicher: assets/creek blend 64 MB, world/world.blend 97 MB, world/city.usdz 51 MB (git eingecheckt).
- Lukas-Vorgaben: keine Hintergrund-Benachrichtigungen (notify aus); keine Objekt-/Ball-Hartcodierung; eigener kleiner Pino, keine 1:1-Kopie.

## Stand v5 (Pino-Prinzip, 24.12.2026)
- Neu: `agent/pino.py` (Bedürfnisse Müdigkeit/Neugier/Gesellschaft/Ausdruck/Ruhe sekündlich ohne Modell, Angebot, Autopilot-Regel, Fähigkeiten), `agent/art.py` (PNG-Maler, Hobby `malen`), Schema +`motiv`/`plan` (Strings) +`malen`, Live: Plan-Warteschlange + Autopilot (`quelle` im Log: modell/queue/autopilot), `--no-autopilot`, `mind/kunst/`, `self.json`: beduerfnisse/faehigkeiten/kunst.
- Vorbild Pino (pinos.world): 1–3 Züge pro Modellaufruf, Bedürfnisse ohne Modell, Autopilot wenn nichts Neues; Geld-Loop NICHT übernommen. Spec `docs/superpowers/specs/2026-12-24-v5-pino-design.md`.
- Tests: 90 pure + 7 live_blender + 6 scene. Echter Lauf: 10 Ticks = 1 Modellaufruf, 9 m, latency 5,0 s.

## Ziel
Ein kleines LLM (Qwen3.5 4B, lokal via llama-server) lebt als Figur in einer 3D-Welt, sieht per eigener Kamera (POV-Bild + Zustandstext), entscheidet selbst in Echtzeit, hat Persönlichkeit + Langzeitgedächtnis + Chat mit dem Beobachter (Second-Life-Style). Auslieferung als macOS-App + DMG (Doppelklick startet Welt/Modell/Schleife; Beenden stoppt alles). Repo: `~/Desktop/BlenderMind` (Git, letzter Commit `b67310f`).

## Architektur
```
App (SwiftUI + SceneKit) ─ startet/überwacht/beendet:
  ├─ llama-server (Kindprozess, 127.0.0.1:<freier Port>, Qwen3.5 4B Q4 + mmproj)
  └─ Blender -b (Kindprozess: world/world.blend, agent/live.py)
       Echtzeit-Schleife: POV-Render (EEVEE 448×336) → Zustandstext → LLM (Worker-Thread)
       → Aktion als Playback (1,2 m/s, Kollision) → live.json (10 Hz), log.jsonl, frames/
  App liest live.json/log.jsonl/self.json/chat.jsonl/current.png, schreibt observer.json (WASD+Maus-First-Person), chat_in.jsonl, CONTROL
```
- **Welt v4.1 „Waldlager"**: 16,8 × 16,8 m, Kenney Mini Forest/Dungeon (CC0) ×2,4: Hütte, 2 Zelte, Feuerstelle, Tisch, Fass, Kiste, Zielscheibe, Fahne, Fels, 4 Bäume, Zaun, Gras/Dirt-Kacheln. 16 Objekte, 16 Blocker (Kartenrand inkl.), 141 begehbare 1-m-Zellen.
- **Figuren**: KI = Quaternius `Worker_Male` (1,75 m, Idle-Pose, eingefärbt); Beobachter = Kenney-Ritter (orange, 1,65 m). Beide CC0 (`assets/README.md`).
- **Aktionen** (Schema-erzwungen, max_tokens 140): `gehen, drehen, warten, gehe_nach` + `denken/sagen/notiz/merk`. `gehe_nach` = A*-Pfad (0,5-m-Raster, 9 m/Schritt) zu einem der 16 Objekte.
- **Wahrnehmung/Zustandstext** (`agent/observe.py`): Selbst → Handoff → Unverlierbar → Tick/Position/Blick → 5 Boden-Abstände → Im Blickfeld (Objekt, links/Mitte/rechts, Meter) → Beobachter-Zeile → Langeweile → Erinnerungen (letzte 3 + 2 relevante) → Chatverlauf (4) → offene Chat-Nachricht → Letzte Aktion/Davor → Notizbuch → Hinweis → (POV-Bild).
- **Gedächtnis v3** (`agent/contextmem.py`, `agent/mind.py`): `mind/self.json` (Selbstbild, Eigenschaften, mag/mag nicht, Interessen, Vorhaben, seen), `memory.jsonl` (IDs, Arten erlebnis/erkenntnis/reflexion/gespraech/konsolidiert/beziehung), `chat.jsonl`, `world.json`; **Handoff** alle 100 Ticks + beim Beenden (LLM: stand/ereignisse/entwicklungen/entscheidungen/aufgaben/fakten/remarkable_neu/zusammenfassen/veraltet/beziehungen) → `handoff.json` + `handoffs/`; **Remarkable** (`remarkable.jsonl`, max 12, „Unverlierbar: …"); **Konsolidierung** deterministisch alle 50 Ticks (Duplikate, Archiv `memory_archiv.jsonl`) + LLM-Vorschläge; **Not-Handoff** (`fallback_handoff`) bei Modellfehler/Zeitablauf.
- **Reflexion** alle 15 Ticks + beim Beenden (`self.json`-Merge, gekappt).
- **Langeweile** deterministisch 0–100 (steigt +2/+3 Warten, sinkt bei neuer Zelle/Objekt/Chat/Interaktion).

## Dateien (wichtig)
- `agent/{worlddata,geometry,act,observe,brain,contextmem,mind,livecore,live,scene,log}.py` — Logik pur, außer `live/scene/observe(render)/log` (bpy in Funktionen).
- `world/build_camp.py` → `world/world.blend`, `world/city.usdz` (SceneKit, **Y-up: Inhalt −90° um X gekippt exportiert**), `world/char_robot.usdz`, `world/city.json` (Objekte, Blocker, Spawn, Bälle) — alles deterministisch.
- `app/BlenderMind/Sources/{BlenderMindApp,Engine,ContentView,GameScene}.swift`; `GameScene` lädt city.usdz/char_robot.usdz, FPV-Rig (yaw→pitch, kein Roll), WASD-Kollision aus city.json, Maus-Look ohne Klick (Esc).
- `packaging/build_app.sh 35-4b [--dmg] [--install]` (baut in `$TMPDIR/blendermind_build`, ad-hoc-Signatur, Modelle/Agent/World ins Bundle); `tools/acceptance_app.sh 75` (3× Start/erster Tick/quit/Prozess-Check).
- Tests: `python3 -m unittest tests.test_pure tests.test_brain tests.test_mind tests.test_live_pure tests.test_nav tests.test_context` (75) · `python3 -m unittest tests.test_live_blender` (6, Fake-Brain) · `blender -b world/world.blend -P tests/test_blender.py` (6).
- Docs: `README.md`, `docs/BESCHREIBUNG.md` (Konzept + Versionshistorie), `docs/ACCEPTANCE.md`, Specs in `docs/superpowers/specs/` (v1 blendermind, v2 leben, v3 kontext, v4 staedtchen inkl. Nachtrag v4.1), `docs/CHATGPT_BRIEF.md`.
- Assets: `assets/forest`, `assets/dungeon`, `assets/chars` (CC0, Quellen in `assets/README.md`). Modelle in `models/` (gitignored): qwen35-4b-q4.gguf + mmproj, qwen35-2b, lfm3vl-2b, qwen3vl-4b/8b, gemma4.
- App-Daten: `~/Library/Application Support/BlenderMind/mind/` (+ Archive `mind_alt_20261224-151611` (v1/2), `mind_v3_hof`, `mind_v4_stadt`), `runs/<ts>-leben/`.
- Scratch: `~/.hermes/cache/scratch/` (Helfer: `v4_run.sh`, `fin_test.sh`, `mem_test.sh`, `patch_*.py`, `ghskills/`).

## Verifiziert (zuletzt)
- Tests 75 + 6 + 6 grün; echter 4B-Lauf `runs/v4test`: feuerstelle → tisch → red_ball → blue_ball, 17,9 m, 0 Kollisionen, p50 2,46 s, Render p50 126 ms.
- App-Build + Abnahme (v4.1): FAILS=0 (3× PASS, erster Tick ~9 s, keine Restprozesse); frischer Mind mit handoff.json/handoffs/remarkable. v4 (Stadt) war ebenfalls 3× PASS.
- USDZ-Bbox SceneKit: x ±8.9, y −0.7..5.8, z ±8.4 (aufrecht). POV-Render sauber (Kamera 0,46 m vor Kopf), Worker sichtbar, Ritter nur wenn `set_observer` aktiv.

## Getroffene Entscheidungen
- Kein Greifen/Ablegen (v3 entfernt); kein `oeffnen` (v4); keine Tools/Function-Calls.
- `gehe_nach` statt mehrstufigem Planen; deterministische Hinweise (Wiederholung/Dreh-Schleife/Hindernis/Langeweile) statt größerem Modell.
- Kollision: nur große Teile blockieren; Weltdaten aus `city.json`, identisch für Blender-Logik und SceneKit.
- SceneKit lädt USDZ direkt (kein glTF); Blender exportiert dafür vorgekippt.
- Beim Beenden: finaler Handoff **seriell vor** der Reflexion (GPU), App wartet bis 32 s auf Blender; Not-Handoff verhindert Datenverlust.
- Token-Sparmodus dauerhaft (caveman-Skill + Memory-Eintrag); Effizienz-Skills installiert: `caveman, i-have-adhd, strategic-compact, context-engineering, writing-for-agents, handoff` (`~/.hermes/skills/efficiency/`).
- Blender-Aufrufe: immer `--python-exit-code 1`; Builds/Signaturen in `$TMPDIR` (FinderInfo-xattr sonst codesign-Fehler).

## Ältere offene Punkte bis v6 | Vor Übernahme gegen v6.10 prüfen
0a. v6: App-Bundle mit Creek Village neu bauen + abnehmen (läuft); GameScene.swift-Änderungen (heightmap/bounds, keine Bälle) kompilieren prüfen.
0b. v6-Beobachtung: Nach Autopilot-Kette (25 Runden) fragt wieder das Modell; prüfen ob 4B genug erkundet (gehen/drehen) statt nur zu ruhen.
0. v5: App-Bundle nach Pino-Umbau neu bauen + abnehmen; `runs/v4test` von v5-Änderungen belegt (Datei-Name historisch).
1. v4.1-Bundle-Abnahme bestätigen (Log `/tmp`/Notify) und ggf. App-Snapshot im echten Bundle prüfen (SceneKit: Lichtung + Worker).
2. Beobachter-Figur im 3D-Fenster: `playerNode` ist noch die Kapsel (in First Person unsichtbar) — optional Ritter-Modell.
3. Worker-Textur: Figur ist eingefärbt (flache Materialfarben), Gesicht weiß — optional bessere Farben/Textur.
4. Handoff/Remarkable-Qualität des 4B in längeren Läufen beobachten (z. B. 100+ Ticks, `--handoff-every 100`).
5. 2B-„Turbo"-Build (`packaging/build_app.sh 35-2b`) nicht neu getestet.
6. Bekannte Grenzen: 4B wiederholt Ziele gelegentlich („Du stehst schon bei …"), `loop_hz` im Blender-Render ~16–48; KI-Modell-Wahl in App via `models/manifest.json`.

## Vorgeschlagene Skills (skill_view)
`caveman` (Token-Stil, aktiv), `handoff`, `strategic-compact`, `writing-for-agents`, `blender-headless-python`, `local-vlm-llamacpp`, `macos-app-dmg-packaging`, `xcode-ios-development`, `swiftui-pro` (bei Swift-Arbeit), `superpowers:*`.

</details>
