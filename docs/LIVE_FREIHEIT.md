# Live-Freiheit

**Stand 27.12.** Die Figur wird nur gerendert. Nachrichten erscheinen als „Wahrgenommene Worte“.
Die Modellaktion `zu_beobachter` ist entfallen. Siehe [Wahrnehmung und Werkzeuge](RESIDENT_AGENCY.md#first-encounter).

## Historischer Stand vom 26.12.2026

Anlass: Lilas erste Antwort auf „Hi" wirkte wie ein Skript („Hihi! Ja, ich habe gerade angekommen, aber
ich bin noch nicht ganz entspannt. Die Müdigkeit ist noch da, aber die Neugier auf die rote Hütte …").
Analyse (ChatGPT, im Code geprüft): Der Live-Prompt und die Kontextzusammenstellung haben Lila
vorgeschrieben, wie sie denkt, fühlt, antwortet und was sie wollen soll; der ChatGate hat natürliche
kurze Antworten („Hi!", „Hallo, wie geht es dir?") sogar bis zu dreimal verworfen.

Leitlinie für diese Überarbeitung: Die Software gibt Wahrnehmung, Fähigkeiten und Gedächtnis vor —
nicht Denken, Fühlen, Antwortlänge oder Absichten. Keine neuen Regeln, nur weniger Vorgaben.

## Was geändert wurde

| Bereich | Vorher | Jetzt |
|---|---|---|
| `agent/brain.py` `LIFE_SYSTEM_PROMPT` | „Du bist ein neugieriger kleiner Bewohner…", „Folge dem stärksten Drang", „Angebot nennt passende Züge", „gern 50–200 Wörter", `sagen` „bis ~200 Wörter", „handle danach", „Langeweile ist dein Antrieb", „AUFGABE JETZT … MUSS … keine Standardfloskeln", „Befolge Hinweis", Creek-Village-Festnennung | Neutrale Rolle („Du bist ein Bewohner in dieser Welt. Du entscheidest selbst, was du tust und sagst."), funktionale JSON-/Aktionsbeschreibung, `denken`/`sagen` „so knapp oder ausführlich, wie du magst", Chat als Möglichkeit („du kannst antworten") ohne Pflicht, Beobachter als orange Figur nur „wenn er in deinem Blickfeld ist" |
| `agent/brain.py` `REFLECTION_PROMPT` | „gern ausführlich bis ~200 Wörter" bei Zusammenfassung/Interessen/Vorhaben/Selbstbild, Creek Village | Leere Änderungen erlaubt, optionales `vorhaben_beendet`, Herkunft pro Schritt, kein fester Weltname |
| `agent/livecore.py` `ChatGate` | Verwirft Grüße/Floskeln und Wiederholungen (`discard_retry`, bis 3 Versuche), `state_lines` hängte „AUFGABE JETZT: … direkte, inhaltliche Antwort … 200 Wörter … KONKRET …" an | **Kein Filter, kein Retry**: jede nicht-leere Antwort wird sofort veröffentlicht (auch „Hi!" oder Wiederholung). `kind` (`greeting`/`exact_repeat`/`empty`) nur noch Diagnose. `state_lines` liefert nur `Beobachter sagt: „…"`. Bleibt `sagen` zweimal leer, wird die offene Nachricht aus der Warteschlange genommen (bleibt im Chatarchiv) → Schweigen blockiert nicht dauerhaft |
| `agent/live.py` Bedürfnisse | Jeder Tick `Bedürfnisse: … — stärkster Drang: …` + `Angebot: …` | **Keine Daueranzeige, keine Angebote** mehr im Zustand. Neuer `pino.needs_signal_line(needs)`: nur wenn ein Wert ≥ 0,70 ist, erscheint eine neutrale Zahlenzeile `Körperzustand: Müdigkeit 0.95 · …` (keine Deutung, kein Drang, keine Empfehlung). Startwerte (0,25/0,55/0,40/0,35) → Zeile leer |
| `agent/live.py` Beobachter | Position immer im Zustand, Satz „… im Bild sichtbar" + „Mit zu_beobachter …"; auch wenn er hinter Lila stand | `observer_visible(state, obs)`: Position nur wenn im Blickfeld (±75°) und ≤ 15 m; `observer_line` nur Fakten („… 2.4 m schräg rechts (+40° relativ zu deinem Blick)."); keine Handlungsaufforderung, kein „im Bild sichtbar"-Versprechen |
| `agent/live.py` Langeweile / Hinweise | `Langeweile: 42/100 — es wird ruhig …` + `boredom_hint` („Such dir etwas Neues") ; Hinweise mit Befehlen („Wechsle die Richtung …", „nicht nochmal geradeaus") | Langeweile bleibt intern (Autopilot/Heartbeat/Stufe), wird aber **nicht mehr angezeigt** und gibt keine Hinweise. `_hint` und `pino.rut_score` sind jetzt **faktische Beobachtungen** („Vor dir war ein Hindernis.", „Du drehst dich seit 4 Zügen im Kreis.") ohne Handlungsanweisung |
| `agent/live.py` Simulation | `Simulation: Stimmung 0,50, Aktivierung 0,65, Fokus '…'.` im Zustand | Aus dem Zustandstext entfernt (interne Werte bleiben für Technik/Audit) |
| `agent/pino.py` | Bedürfnisse/Angebote weiter berechnet | unverändert berechnet (Autopilot, Heartbeat, Telemetrie); `needs_text`/`offers` bleiben als Funktionen erhalten, werden von `live.py` aber nicht mehr in den Zustand geschrieben |

Unverändert (bewusst): JSON-Schema/Aktionen, Pino-Bedürfnis-Mechanik intern, Autopilot, Chat-Archiv
(`chat.jsonl`, keine `gespraech`-Memories), Memory-/Handoff-/Konsolidierungslogik, Herkunftsmetadaten,
Context-Audit und Telemetrie (die Audit-Sektionen `needs`/`observer`/`simulation` existieren weiter,
`simulation` ist jetzt leer).

## Erwartete Wirkung

- Auf „Hi" darf Lila „Hi!", „Hey, was machst du da?" oder etwas Eigenes sagen — ohne erzwungenen
  Monolog, ohne Müdigkeits-/Neugier-Bericht, ohne „Beobachter du stehst hinter mir".
- Wenn sie gerade stark müde/allein/neugierig ist (≥ 0,70), sieht sie die nackten Zahlen als
  Körpersignal; sie entscheidet selbst, ob das Gesprächsthema wird.
- Der Beobachter taucht im Zustand nur auf, wenn er tatsächlich in ihrem Blickfeld steht; eine
  Chat-Nachricht erreicht sie trotzdem („Beobachter sagt: …") — auch ohne ihn anzusehen.

## Tests

- Angepasste Erwartungen: `tests/test_brain.py`, `test_nav.py`, `test_pino.py`, `test_live_pure.py`,
  `test_phase1.py`, `test_phase2d.py`, `test_live_blender.py`.
- Neu: `test_needs_signal_line_only_strong_and_neutral`, `test_observer_only_when_in_view`,
  `test_chat_gate_allows_greeting_and_repeat`, `test_chat_gate_silence_drops_pending_after_two_empty_ticks`,
  `test_exact_repeat_is_published_and_classified`, `test_silence_drops_pending_after_two_empty_ticks`.
- Läufe: **275 pure Tests OK**; `tests.test_live_blender` Ergebnis siehe Commit/Log (Blender headless,
  FakeBrain).
- **Noch offen:** ein echter Lauf mit Qwen3.5 4B/9B und Chat „Hi", um die neue Erstantwort qualitativ
  zu prüfen (FakeBrain-Tests prüfen nur Mechanik/Promptinhalt, nicht die Wirkung aufs Modell).

## Mögliche nächste Schritte (nicht umgesetzt)

- Echte Erstantwort mit 4B und 9B vergleichen; ggf. Prompt weiter kürzen.
- Prüfen, ob der Foundation-Dialog eigene, ähnlich restriktive Vorgaben hat (eigener Strang, hier nicht angefasst).
- ChatGate-Diagnose `greeting`/`exact_repeat` in Loop-/Qualitätsauswertung aufnehmen.

## Aktueller Profilstart

[Entscheidungsherkunft und Testplan](RESIDENT_AGENCY.md) dokumentiert den neuen neutralen Start. Der folgende Test stammt aus dem vorherigen Build mit vorgegebenem Selbstbild.

## Echter Modelltest (26.12., Qwen3.5 4B, Map_200x200, frisches Profil, Chat „Hi")

Lauf über die echte Live-Pipeline (Blender headless + `llama-server` + `agent/live.py`, 1 Tick,
`/tmp/frei_real_test2`):

- **Zustandstext:** nur `Beobachter sagt: „Hi"`, Chatverlauf, Position/Winkel/Abstände, Selbstbild —
  **keine** Bedürfnis-/Angebot-/Langeweile-/Simulationszeile, kein Beobachter-Koordinatensatz.
- **Antwort:** `sagen = "Hallo! Ich bin auch hier. Ich sehe eine Hütte da drüben."`
  (statt Monolog; 181 Ausgabe-Tokens inkl. JSON, 5,5 s; `chat_antwort=True`).
- Aktion: `zu_beobachter` (sie ging einen Schritt auf den Beobachter zu).
- Damit ist die Erstantwort in der echten Pipeline kurz und gesprächsnah; die alten
  Langtext-/Floskel-Verwerfungen sind weg.

**Nebenbefund (wichtig für Builds):** Das gebündelte
`BlenderMind.app/Contents/Resources/llama/bin/llama-server` stürzt bei multimodalem Request mit
SIGSEGV ab (Crash-Report 17:06/17:13); `/opt/homebrew/bin/llama-server` mit identischen Argumenten
funktioniert. `Engine.swift` sucht `Resources/bin/llama-server` (nicht vorhanden) und fällt daher
tatsächlich auf `/opt/homebrew/bin/llama-server` zurück — der App-Lauf nutzt also Homebrew. Bei
einem künftigen Build entweder Pfad/Bündelung fixen (und Crash untersuchen) oder Fallback bewusst
dokumentieren. Der Test in `test_live_blender` nutzt FakeBrain und ist davon unabhängig.
