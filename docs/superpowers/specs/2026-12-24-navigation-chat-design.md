> Historical design. Use the current [A–Z scope](../../VISION_I_Z.md) for implementation decisions. [Current documentation](../../README.md) · [Open work](../../TODO.md)

# Navigation + Chat-Kommandos (v6.10) — Design

Datum: 2026-12-24 · Status: umgesetzt (Etappen 1–3) · Vorbild: Pino (protocol.pinos.world: Welt bietet
Aktionen an, Code führt aus, Ergebnis zurück) — bewusst klein gehalten: **Code macht alles
Deterministische, das LLM plaudert und hat gelegentlich eigene Ideen.**

## Prinzip
- Chat-Befehle werden **deterministisch** geparst (kein LLM) und als Aufgabe ausgeführt.
- Laufen/Ausweichen/Wegfindung ist normale Programmierung (A* + Controller).
- Das LLM wird für Befehle **nicht** gefragt; es bleibt für freien Chat, Gedanken und eigene Züge.

## Bausteine
| Datei | Aufgabe |
|---|---|
| `agent/navgrid.py` | Begehbares 0,5-m-Raster (`build_grid`), A* mit 8-Nachbarn, Ecken-Regel, `nearest(x,y,max_r)`, `path(...)` |
| `agent/worlddata.py` | `nav_grid()` (gecacht), `OBJECTS` aus `objekte.json` (Name, x, y, Radius, Höhe — reine Geometrie) |
| `agent/kommando.py` | `parse_command(text)` → `kommen · folgen · warten(dauer_s) · stop · wo · gehen_zu(name)` oder None (freier Chat); `resolve_object(...)` |
| `agent/act.py` | Aktion `geh_zu` (`_ziel`, `_tol`): A*-Weg ab aktueller Position, läuft bis `dauer_s` Budget, Rückgabe `{moved_m, arrived, stuck, blocked, remaining_m, path}`; `zu_beobachter` delegiert an `geh_zu` |
| `agent/live.py` | Kommando-Eingang, **ein Aufgaben-Slot** (`task`), Prioritäten, Statuszeilen im Chat (`von: "system"`), `task_line` im Zustandstext |
| `world/build_objekte.py`, `world/build_flatmap.py` | `objekte.json` exportieren (auch automatisch beim Karten-Neubau) |

## Ablauf
1. `chat_in.jsonl` → `parse_command`.
   - Kommando → Chat-Eintrag `beobachter` + Statuszeile (`system`), Aufgabe in den Slot.
   - Sonst → freier Chat (`ChatGate` → LLM antwortet in `sagen`).
2. Aufgaben-Slot (`task`): `{typ, label, ziel?, tol, start, versuche, max_s}`; Prioritäten beim Tick:
   **offene Chatfrage (LLM) > Kommando-Aufgabe (Code) > Plan-Warteschlange > Autopilot > LLM**.
3. Jeder Aufgaben-Schritt ist ein normaler Tick mit `quelle: "kommando"` (Log, Playback, Bedürfnisse):
   - `kommen`: Ziel = aktuelle Beobachterposition (`observer.json`), Ankunft ≤ 1,2 m.
   - `folgen`: wie `kommen`, bleibt aktiv; ist sie nah dran → warten/drehen.
   - `warten`: bis Zeit abgelaufen.
   - `gehen_zu`: Objektname → `resolve_object` → nächstes begehbares Plätzchen → `geh_zu`.
4. Ergebnis: angekommen/blockiert → Statuszeile (`✓ … angekommen`, `✗ … kein Weg`) und Slot leeren;
   3 Fehlversuche oder Zeitlimit → Aufgabe abbrechen. Neues Kommando ersetzt die Aufgabe, `stop` leert sie.
5. `wo bist du?` → direkte Antwort (`von: "wesen"`) mit Koordinaten.

## Statuszeilen (Code, nicht LLM)
- `→ Ich komme zu dir (6.0 m).` / `→ Ich folge dir.` / `→ Ich warte hier (15 s).` / `→ Ich gehe zu „Haus“.`
- `✓ Bei dir angekommen.` / `✓ Bei „Haus“ angekommen.` / `✓ Fertig gewartet.`
- `✗ … kein Weg — ich bleibe stehen.` / `✗ Ich sehe dich gerade nicht.` / `⏹ Gestoppt.`

## Nicht-Ziele (vorerst)
- Keine LLM-Intent-Migration (Modell behält `gehen/drehen/warten/zu_beobachter` + `plan`).
- Kein gewichteter Autopilot/Frontier (weiter Pino-Autopilot = warten).
- Kein Memory-Fragen-Tagging; kein Faktencheck-Modell.
- Keine Objekt-Interaktionen.

## Tests
- `tests/test_nav_grid.py`: A* (um Wände, keine Ecken-Diagonale, unerreichbar, nearest, Creek-Pfad), Parser-Fälle, Objektsuche.
- `tests/test_live_blender.py::test_command_kommen_via_parser`: Observer 6 m nördlich, Chat „komm bitte zu mir“ →
  Tick 1 `quelle=kommando`, Statuszeilen `→ Ich komme zu dir` + `✓ … angekommen`, Figur ≤1,5 m beim Beobachter.
- Manuell auf Map_200x200: „komm zu mir“ → 2 Schritte, exakt beim Beobachter, danach normaler LLM-Betrieb.
