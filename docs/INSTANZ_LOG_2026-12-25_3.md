> Historical session record. Observations apply to this run only. [Current documentation](README.md) · [Open work](TODO.md)

# Instanz-Log #3 & Stellungnahme — Map_200x200 (Instanz ab 11:47)

Stand: 25.12.2026 12:05 · Sitzung `1798195641-leben` · 11:47:30–12:04:57 · **187 Ticks**

## Kennzahlen (aktuell)

- Quellen: {'modell': 50, 'queue': 87, 'autopilot': 50}
- Modell-Aktionen: {'gehen': 12, 'drehen': 27, 'zu_beobachter': 8, 'warten': 3}
- Modellzüge: 50 · LLM-Fehler: 0 · Latenz Median 11.2 s (max 21.2 s)
- Gedanken: Median 138 Wörter (max 247) · Output-Tokens Median 496 (max 995)
- `sagen`: 27 nichtleer, davon nur 3 Chat-Antworten
- Bewegung: 229.1 m · Kollisionen 0 · neue Zellen 57 · Position (-51.4, -23.8)
- FPS: Median 48.8, Min 28.3
- Klassifizierung: {'quality': 21, 'fast': 31}, Routine gemeldet: 1×
- Erinnerungen: 88 {'erlebnis': 10, 'erkenntnis': 34, 'exploration': 27, 'reflexion': 11, 'gespraech': 6} · Handoffs: 1 (T102 = Fallback)
- Selbstbild: „Ich bin ein müder, aber entschlossener kleiner Bewohner, der bereit ist, die Geheimnisse dieses Ortes zu entdecken, ohne dabei zu viel zu tun, aber auch nicht einfach nur hier zu sitzen. Ich bin beständig, auch wenn die Langeweile steigt.“
- mag: ['grüner Boden', 'ruhige Ecke', 'grüner Boden wie Teppich', 'orange Farbe des Beobachters', 'neue Richtung', 'weicher Teppich']
- Eigenschaften: ['neugierig', 'vorsichtig', 'gesellig', 'ausdauernd', 'beständig'] · Interessen: ['die Geheimnisse dieses Ortes entdecken', 'die Ruhe genießen', 'einen neuen Weg finden, um nicht einfach nur zu sitzen'] · Vorhaben: ['mich umdrehen und in eine neue Richtung gehen', 'etwas Neues entdecken, da ich seit 5 Zügen nicht von der Stelle gewechselt habe'] · Fähigkeiten: {'erkunden': 1.0, 'reden': 0.09}

## Was seit Bericht #2 passiert ist (T110–187)

- Der Autopilot hat die Erkundung übernommen: 27 Züge, Zielkette nach Westen/Südwesten bis (-51, -24); neue Zellen 57, 0 Kollisionen.
- **Das Modell hat seit T110 in JEDEM seiner 17 Züge `drehen` gewählt** (fast immer 180°, dauer 1,0–1,5 s), Plan jeweils [gehen, warten] — 24× `drehen` in Folge am Ende. Kein einziges `gehen` vom Modell seit T12.
- Die Gedanken sind seit ~T74 nahezu wortgleich („Ich bin müde, aber die Ruhe hier ist fast zu still. Der grüne Boden unter meinen Füßen fühlt sich wie ein weicher Teppich an, und der Himmel ist grau wie alter Stein …“), 120–247 Wörter, 8–21 s pro Zug.
- Neue Reflexionen (10×): Selbstbild/Ziele ändern sich weiter („nicht zu viel tun“, „die Ruhe genießen“, „mich umdrehen und in eine neue Richtung gehen“); `erkunden`-Fähigkeit auf 1.0, `mag` wächst.
- Kein neuer Chat; Handoff seit T102 nur der automatische Fallback („Automatischer Stand: Tick 102, Position (−30.9, −4.2)“) — der LLM-Handoff scheiterte an abgeschnittenem JSON.

## Analyse: Warum die Schleife?

1. **Echo-Schleife im Gedächtnis:** Ihre eigenen langen `merk`-Sätze landen als `erkenntnis` im Langzeitgedächtnis und werden im Zustand als „Erinnerung: [vor 6 Ticks] …“ wörtlich zurückgespielt (plus Chatverlauf mit ihren letzten Antworten). Das Modell liest seine eigene Monologie und schreibt sie fort (33 `erkenntnis`-Einträge, viele Duplikate: „grüner Boden“ / „grüner Boden wie Teppich“ / „weicher Teppich“).
2. **Langeweile bleibt 0:** `Langeweile: 0/100` obwohl seit 10 Minuten nichts Neues zu sehen ist — der Autopilot besucht laufend neue Rasterzellen (`neue_zelle`), und jeder neue Zellwert setzt Langeweile zurück. Dadurch fehlt das Signal, das „such was Neues“ auslösen würde.
3. **Eintönige Welt:** 200×200-Map = grüne Fläche + grauer Himmel (POV T180 geprüft) — das Bild ändert sich nicht; das Modell beschreibt korrekt, hat aber nichts zu reagieren. „Ruhe genießen“ + Selbstbild „nicht zu viel tun“ verstärken das Sitzenbleiben.
4. **Kein Oszillations-Schutz für Modellzüge:** Routine-Melder (`rut`) feuerte nur 1× (T88/89); danach wiederholte das Modell `drehen 180°` 16× in Folge, ohne dass ein Schutz griff.
5. **Handoff veraltet:** Weil der LLM-Handoff bei T102 scheiterte (1200 Tokens zu knapp), steht im Zustand dauerhaft der automatische Fallback mit Position von T102 — kein „was war zuletzt wichtig“-Gedächtnis, nur rohe Ereignisse.

## Stellungnahme

**Technisch hat das Update geliefert, was du wolltest** — die KI denkt, fühlt und redet frei (0 Fehler, 100–250-Wörter-Gedanken, tiefe Reflexion, Chat in 10–15 s, Identität entwickelt sich). **Verhaltensmäßig ist die Instanz auf der leeren 200×200-Fläche aber in einer Rummel-Schleife gefangen:** das Modell dreht sich seit 10 Minuten im Kreis und wiederholt seine Gedanken, während der Autopilot heimlich die eigentliche Erkundung macht. Das ist kein Modellfehler, sondern ein Systemproblem aus vier Teilen: Echo-Gedächtnis, Langeweile-Reset durch Autopilot-Zellen, reizarme Karte, fehlender Schleifenschutz — plus kaputter Handoff.

**Wichtigste Konsequenz:** Zuerst Schleifenschutz + Langeweile entkoppeln + Handoff reparieren, dann ist die Karte/Umgebung dran (mehr Objekte oder auf die Katze-/Creek-Karte wechseln). Ohne das erzeugt jede Minute auf der leeren Fläche nur teure, fast identische Gedanken (≈11 s Modellzeit pro Zug für dasselbe Ergebnis).

### Konkrete nächste Schritte (vorgeschlagen)

1. **Schleifenschutz:** 3× gleiche Modellaktion oder 180°-Pendeln (Yaw-Differenz ≥150°) → für 4 Ticks nur `explore`-Ziel/Autopilot erlauben + Zustandshinweis „Du drehst dich im Kreis — geh woanders hin“. `rut`-Melder daran koppeln.
2. **Langeweile neu definieren:** nicht an `neue_zelle` (Autopilot) hängen, sondern an *visueller* Neuheit (Bild-Hash/neue Objekte im Blick) oder daran, ob das Modell seit N Ticks nichts anderes als `drehen` gewählt hat → Langeweile steigt, Angebot wechselt auf „geh zu X“.
3. **Handoff reparieren:** `memory_update` max_tokens 1800 (Retry 2600) + Obergrenze „höchstens X Einträge, je ≤ 25 Wörter“; nach Fehler schneller erneut versuchen (nicht 100 Ticks warten).
4. **Gedächtnis entkoppeln:** `merk`/Reflexion nur als Kurzfassung (≤ 20 Wörter) speichern und im Zustand nur EINE Erinnerung + keine Chatverlaufs-Wiederholung; Duplikat-Filter für `erkenntnis`; `merk`-Prompt: „nur wenn wirklich neu“.
5. **Beobachter-/Selbstgesprächs-Regel:** `sagen` ohne Chat nicht in den Zustand zurückfließen lassen; `zu_beobachter` nur bei Chat oder Gesellschaft > 0,55.
6. **Karte/Abwechslung:** auf 200×200 ein paar Objekte verteilen (Bäume, Zäune, Teiche) oder Katze/Creek_Fixed als Testwelt; sonst ist „nur Wiese + Himmel“ ein sinnvolles, aber langweiliges Lebewesen.

