# STANDBY — BlenderMind (Stand 25.12.2026 12:05)

**Kurzstatus:** Die App läuft auf **Map_200x200** (Haus `Circle` + gelber Briefkasten). Letzter Code-Commit: `a2f0035` (v6.16: freies Denken/Token-Limits weg, Chat-Fix, zu_beobachter-Planfilter). Aktueller Bericht: `docs/INSTANZ_LOG_2026-12-25_3.md`.

- Aktive Instanz: `Application Support/BlenderMind/runs/1798195641-leben` · 187 Ticks · 0 LLM-Fehler · FPS ~49.
- Getestet: 126 pure + 9 Live-Blender grün (Stand v6.16). Foundation (Swift) baut & läuft mit Mock und echtem 4B (Fix `enable_thinking: false`, `duration`-Clamp; Commit `8e81802`).
- **Bekanntes Hauptproblem:** Modell hängt in `drehen 180°`-Rummel-Schleife + Gedanken-Echo (seit T74, 24× in Folge); Autopilot erkundet stattdessen; Langeweile bleibt 0 (Autopilot-Zellen resetten); Handoff seit T102 nur Fallback.
- **Nächste Schritte (Priorität):** (1) Schleifenschutz/Oszillation, (2) Langeweile an visuelle Neuheit koppeln, (3) Handoff-Budget 1800/2600 + kürzere Einträge, (4) Gedächtnis-Echo/Duplikate eindämmen, (5) `zu_beobachter`-Regel, (6) mehr Objekte auf der Karte oder Karte wechseln.
- Kartenpakete: `maps/Map_200x200` (aktiv), `Katze`, `Creek_Fixed`; Builtin = Creek Village 1:1 low-poly. Build: `bash packaging/build_app.sh 35-4b --dmg --install`.
