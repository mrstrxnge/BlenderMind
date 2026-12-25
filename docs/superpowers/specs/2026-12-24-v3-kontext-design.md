> Historical design. Use the current [A–Z scope](../../VISION_I_Z.md) for implementation decisions. [Current documentation](../../README.md) · [Open work](../../TODO.md)

# BlenderMind v3 — Persistentes Kontext- & Gedächtnissystem (Designspezifikation)

Datum: 2026-12-24 · Status: umgesetzt · ersetzt die Greif-Funktion

## 1. Ziel

Die KI arbeitet dauerhaft mit einem **konsistenten aktuellen Zustand**, **vollständiger Verlaufskontinuität** und einem **persistenten Langzeitgedächtnis** — ohne dass wichtige Informationen über lange Laufzeiten verloren gehen oder der gesamte Kontext bei jedem Tick neu verarbeitet werden muss.

- Die KI hat Zugriff auf ihren **vollständigen bisherigen Verlauf** (alles bleibt chronologisch in `memory.jsonl` / `chat.jsonl`; der aktive Kontext wird daraus zusammengestellt).
- Nach jeweils **100 Ticks** entsteht ein **Context Handoff** (kompakte Zusammenfassung: wichtigste Ereignisse, Entwicklungen, Entscheidungen, laufende Aufgaben, aktueller Zustand).
- Ein separates **Remarkable Memory System** speichert besonders wichtige/außergewöhnliche/langfristig relevante Informationen dauerhaft, unabhängig von Handoffs; geladen wird, was gerade passt (plus die neuesten).
- Ein **Memory Consolidation System** organisiert das Gedächtnis regelmäßig: Duplikate zusammenführen, Veraltetes erkennen/archivieren, Beziehungen zwischen Ereignissen herstellen.
- Der **Context Manager** baut bei jedem Tick den aktiven Kontext: relevanter Verlauf + aktueller Handoff + passende Langzeiterinnerungen.

## 2. Was entfällt (Greif-Funktion)

- Aktionen `greifen` und `ablegen`, Ball-Tragen (`world.held`, `support`), „In Greifreichweite", Affordanzen „Ablegen/Greifen: JETZT möglich", die zugehörigen Hinweise, `ball_auf_tisch`-Prädikat, `_grab`/`_place` in `act.py`, Held-Logik in `scene.py`/`observe.py`/`live.py`/Swift.
- Bälle bleiben als **Objekte der Welt**: `Im Blickfeld`, `visible_objects`, `SIGHT_OBJECTS` (Neuheit/Langeweile), `gehe_nach ziel=red_ball|blue_ball`, Kollision.

## 3. Aktionsraum (v3)

`gehen`, `drehen`, `gehe_nach` (A*-Pfad, `ziel`), `oeffnen` (Tür), `warten` — plus `denken`, `sagen`, `notiz`, `merk`. Schema-erzwungen (`ACTION_SCHEMA`), `max_tokens 140`. `ziel` nur für `gehe_nach`/`oeffnen`.

## 4. Context Handoff

- **Wann:** alle `HANDOFF_EVERY = 100` Ticks (im Worker-Thread, blockiert die Entscheidungen nicht) und **einmal beim Beenden**, wenn seit dem letzten Handoff etwas passiert ist (`--handoff-every N` für Tests/Dev).
- **Wer:** ein Text-Only-Aufruf an dasselbe Modell (`Brain.memory_update`, `MEMORY_PROMPT`, `HANDOFF_SCHEMA`, `temperature 0.3`, `max_tokens 700`). Eingabe: bisheriges Selbst, letzter Handoff, die Erlebnisse seit dem letzten Handoff (bis 45 Zeilen), bisherige Unverlierbar-Erinnerungen, die letzten ≤ 40 nummerierten Erinnerungen + Tick/Position/Langeweile.
- **Ausgabe (JSON):** `stand` (1–3 Sätze), `ereignisse` (≤ 4, wichtigste seit letztem Handoff), `entwicklungen` (≤ 3), `entscheidungen` (≤ 2), `aufgaben` (≤ 3 laufende Vorhaben), `fakten` (≤ 4 dauerhafte Fakten), `remarkable_neu` (≤ 2), sowie die Konsolidierungsfelder (§6).
- **Speicher:** `mind/handoff.json` (aktueller Stand) und `mind/handoffs/handoff_<tick>.json` (Archiv, je 5-stellig).
- **Not-Handoff:** Liefert das Modell nichts Brauchbares (z. B. abgeschnittenes JSON nach 2 Versuchen) oder läuft beim Beenden das Zeitbudget ab, wird ein deterministischer Ersatz geschrieben (`fallback_handoff`: Stand = „Automatischer Stand: Tick N, Position …", Ereignisse = letzte Aktionen/Ergebnisse, Aufgaben/Fakten vom Vorgänger). Beim Beenden wird er sofort geschrieben und bei erfolgreichem Modell-Handoff überschrieben — ein Quit verliert also nie den Stand.
- **Im Zustandstext:** Block `Dein Stand (Handoff von Tick N): …` + `Wichtige Ereignisse: …`, `Entwicklungen: …`, `Entscheidungen: …`, `Laufende Aufgaben: …`, `Fakten: …` — direkt nach dem Selbstbild, vor der Lage (Tick/Position…).

## 5. Remarkable Memory

- **Speicher:** `mind/remarkable.jsonl`, je Eintrag `{tick, text, grund, n}`; Dedupe über normalisierten Text (Treffer → `n += 1`), Obergrenze 12 (älteste mit niedrigstem `n` fallen).
- **Quellen:** `remarkable_neu` aus Handoffs (max. 2 je Handoff, Text ≤ 240 Zeichen).
- **Laden (bei Bedarf):** `remarkable_lines(kw, limit=4)` — Bewertung = Stichwort-Überlappung mit dem aktuellen Kontext (Chat, Notizbuch, Blickfeld-Objekte) × 6 + Bonus für die zwei neuesten; Ausgabe `Unverlierbar: …` (chronologisch), max. 4 Zeilen.
- Bleibt unabhängig von Handoffs bestehen und überlebt Neustarts (mind-Ordner).

## 6. Memory Consolidation

**Deterministisch (alle 50 Ticks + bei jedem Handoff + beim Beenden), `ContextMemory.consolidate(tick)`:**
- Duplikate: gleicher normalisierter Text → ein Eintrag, `n` zählt Vorkommen, `zuletzt` = jüngster Tick.
- Veraltet/Archiv: `erlebnis`/`erkenntnis`/`reflexion`, älter als 450 Ticks, nicht `wichtig`, `n` ≤ 1 und seit > 225 Ticks nicht referenziert → in `mind/memory_archiv.jsonl` (bleibt erhalten, nicht mehr im aktiven Store), Rest wird als `memory.jsonl` neu geschrieben.
- Gibt Zähler zurück (`vorher/nachher/duplikate/archiviert`) → `live_log.jsonl` (`evt: handoff`).

**LLM-Vorschläge (im selben Aufruf wie der Handoff) + `apply_llm_consolidation(res, tick, id_map)`:**
- `zusammenfassen: [{aus:[Nr…], text}]` → neue Erinnerung `art=konsolidiert`, `wichtig=True`, `aus_id`, `quellen`; Quellen werden entfernt (archiviert).
- `veraltet: [Nr…]` → Eintrag entfernen (archiviert mit `archiv_grund=konsolidiert`).
- `beziehungen: [{a, b, text}]` → neuer Eintrag `art=beziehung` mit Text + Kurzfassungen der beiden Quellen.
- Nummern beziehen sich auf die nummerierte Liste im Prompt; Zuordnung über **stabile Memory-IDs** (`MindStore.add_memory` vergibt fortlaufende `id`; `id_map[nummer-1]`), ungültige Nummern werden ignoriert.

## 7. Context Manager (jeder Tick, `live.py` + `observe.build_life_state_text`)

Reihenfolge im Zustandstext (Prompt bleibt ~1.200–1.400 Tokens + Bild):

1. Einleitung („Du lebst im Hof …")
2. Selbst: Selbstbild, Eigenschaften, mag/mag nicht, Interessen, Vorhaben, Langeweile-Zeile, Hinweis-Zeile (später)
3. **Handoff-Block** (`handoff_lines()`)
4. **Unverlierbar** (`remarkable_lines(kw, 4)`)
5. Lage: Tick · Position · Blick; 5 Boden-Abstände; „Achtung: vorne Hindernis …"
6. **Im Blickfeld** (Objekt, links/Mitte/rechts, Meter)
7. Beobachter-Zeile (`Beobachter (zweiter Charakter, orange): …`)
8. Langeweile-Zeile
9. **Erinnerungen:** letzte 3 + bis zu 2 stichwort-relevante aus dem Store (`MindStore.retrieve(kw, 2)`; `kw` = Wörter aus offenen Chat-Nachrichten + Notizbuch + sichtbaren Objektnamen)
10. **Chatverlauf (zuletzt):** die letzten 4 Chat-Zeilen (Beobachter/Ich)
11. Offene Chat-Nachricht: `Beobachter sagt: „…"` (bis 3)
12. Letzte Aktion · Davor (2) · Notizbuch
13. Hinweis (Wiederholung/Dreh-Schleife/Hindernis/Kreis/Langeweile)

## 8. Dateien im Mind-Ordner (neu)

| Datei | Inhalt |
|---|---|
| `handoff.json` | aktueller Handoff `{tick, stand, ereignisse, entwicklungen, entscheidungen, aufgaben, fakten}` |
| `handoffs/handoff_XXXXX.json` | Archiv aller Handoffs |
| `remarkable.jsonl` | Unverlierbar-Erinnerungen (anhängend) |
| `memory_archiv.jsonl` | archivierte/verschmolzene Erinnerungen |
| `memory.jsonl` | aktiver Speicher (Einträge mit `id`, `n`, `zuletzt`; Arten erlebnis, erkenntnis, reflexion, gespraech, konsolidiert, beziehung) |

## 9. Module

- `agent/contextmem.py` — `ContextMemory` (Handoff, Remarkable, Consolidation, Chatverlauf, `build_memory_input`), pur.
- `agent/brain.py` — `HANDOFF_SCHEMA`, `MEMORY_PROMPT`, `Brain.memory_update(text)`; Aktionen ohne greifen/ablegen.
- `agent/live.py` — `mem_q`/`_memory_worker`, Trigger alle `--handoff-every` Ticks + beim Beenden, deterministische Konsolidierung alle 50 Ticks, Kontext-Aufbau.
- `agent/observe.py` — `build_life_state_text(..., handoff_lines, remarkable_lines, chat_history_lines)`; Greif-Zeilen entfernt; `Gehe_nach`/Blickfeld/Affordanzen unverändert (Affordanzen jetzt ohne Greifen: nur Blickfeld/Hinweise).
- `agent/mind.py` — Memory-IDs, `save_memory()`.

## 10. Tests

- `tests/test_context.py` (8): Handoff-Dateien/Zeilen/Cleanup, Remarkable-Dedupe/Relevanz, Chatverlauf, deterministische Konsolidierung (Duplikate n/zuletzt, Archiv, ID-Zähler), LLM-Konsolidierung (zusammenfassen/veraltet/beziehungen, ungültige Nummern), `build_memory_input` (Text + id_map), Prompt/Schema.
- `tests/test_live_blender.py` (6, Fake-Brain): 4-Tick-Lauf (gehe_nach/warten/drehen/gehen) mit Handoff beim Beenden + remarkable.jsonl; Restart mit „Dein Stand"/„Unverlierbar" im Zustandstext; Handoff-Zyklus mit `--handoff-every 1`; Chat inkl. Chatverlauf-Zeile; Beobachter; Stop.
- `tests/test_pure.py`, `test_brain.py`, `test_nav.py`, `test_live_pure.py`, `test_blender.py`: Greif-/Ablege-Tests entfernt bzw. auf „entfernt → warten" umgestellt.
- Echter Lauf (`--handoff-every 4`, 8 Ticks, Qwen3.5 4B): Handoff bei Tick 5 + 8, remarkable.jsonl 4 Einträge, Konsolidierung `merged 1 / relations 1` je Handoff, Zustandstext mit allen Blöcken, p50 2,77 s.
