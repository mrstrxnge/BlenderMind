# BlenderMind — Projektbeschreibung (Stand: Neukonzept 24.12.2026)

## In einem Satz

Ein kleines Sprachmodell (Qwen3.5 4B) lebt als Roboterfigur in einem kleinen 3D-Hof, sieht die Welt durch seine eigene Kamera, entscheidet selbst was es tut, erinnert sich, entwickelt sich — und du bist als zweiter Charakter in First Person (WASD + Maus) mittendrin, kannst zuschauen und mit ihm chatten.

## Die Welt

Der Hof (24 × 24 m) mit Wänden, Tür + Kammer, Tisch, Kisten, Baum, zwei Bällen. Blender rendert headless das Kamerabild des Wesens (EEVEE, 448×336), SceneKit zeigt dir dieselbe Welt als Game-Fenster (Szenen aus `layout.json`). Alles läuft in einer macOS-App: Doppelklick startet Welt + Modell + Schleife, Beenden (⌘Q) speichert und beendet alles.

## Das Wesen

- **Wahrnehmung:** Ein Bild aus seinen Augen pro Schritt + ein Zustandstext mit „Körpergefühl": Position/Blick, 5 Boden-Abstände, **Im Blickfeld** (was es sieht — links/Mitte/rechts, in Metern), Langeweile, Erinnerungen, Chat, Beobachter.
- **Aktionen (ohne Greifen, ohne Tools):** `gehen`, `drehen`, `gehe_nach` (A*-Pfad zum Tisch, Ball, Baum, Kiste, Tür — bis 9 m pro Schritt), `oeffnen` (Tür), `warten`. **Die Greif-/Ablege-Mechanik (Bälle tragen) fällt weg** — Bälle und Gegenstände sind Teil der Welt, die es betrachten und anlaufen kann, aber nicht mehr manipuliert. „In Greifreichweite" und die Greif-/Ablege-Affordanzen entfallen. **Keine Werkzeuge/Tool-Aufrufe.**
- **Gedächtnis & Verlauf:** Jedes Ereignis, jeder `merk`, jede Reflexion, jeder Chat bleibt in `memory.jsonl` / `chat.jsonl` — nichts wird vergessen. Das Wesen greift darauf über das Erinnerungs-Retrieval im Zustandstext (letzte Erinnerungen + Stichwort-Treffer) und über die Handoffs zu.
- **Handoff alle 100 Ticks:** Das Modell schreibt kurz (≈ 80–120 Wörter) einen **Handoff**: „Wo stehe ich, was ist zuletzt Wichtiges passiert, was habe ich vor, welche Fakten (z. B. wo steht was) muss ich behalten". Der neueste Handoff steht in jedem Zustandstext als Block **„Dein Stand (Handoff von Tick N): …"** — so holt sich das Wesen jederzeit einen aktuellen Stand, auch nach Neustart oder langen Läufen, ohne dass der Kontext wächst. Alte Handoffs bleiben als Datei in `handoffs/` erhalten.
- **Remarkable-Memory-Handoff:** Beim selben Anlass entsteht zusätzlich ein kleines **Kern-Gedächtnis „unverlierbar"** (max. ~8 Einträge, z. B. „Was war besonders", „Was habe ich über mich gelernt", „Was will ich nie vergessen"). Es wird beim Handoff fortgeschrieben und in jeden Zustandstext gepinnt — es kann nicht durch normales Vergessen/Retrieval verdrängt werden.
- **Memory Consolidation:** Regelmäßig (deterministisch alle 50 Ticks + Vorschläge des Modells bei jedem Handoff) wird das Gedächtnis organisiert: Duplikate zusammenführen (Zähler), veraltete Einträge erkennen und ins Archiv verschieben (`memory_archiv.jsonl`), Zusammenhänge zwischen Erinnerungen als „beziehung"-Einträge notieren, Sammel-Einträge („konsolidiert") anlegen.
- **Persönlichkeit:** Regelmäßige Reflexionen pflegen Selbstbild, Eigenschaften, Vorlieben/Abneigungen, Interessen, Vorhaben in `self.json`; das Selbstbild steht in jedem Zustandstext.
- **Langeweile** (deterministisch, 0–100) ist der Antrieb: steigt beim Warten, sinkt bei neuen Ecken, neuen Objekten, Chat — und drängt zu Abwechslung.
- **Chat:** Du schreibst, es antwortet bei seiner nächsten Entscheidung (in seiner Stimme) und behält das Gespräch.
- **Tempo:** ~2–3 s pro Entscheidung (Qwen3.5 4B, kurzer Prompt, `max_tokens 140`, Server-Flags); die Bewegung läuft dazwischen flüssig als Playback.

## Der Beobachter

Du bist ein zweiter Charakter (orange) im Hof: **First Person** (Kamera = deine Augen, 1,6 m), `WASD` laufen mit Kollision, **Maus bewegen** schaut um (Cursor versteckt), `Esc` gibt die Maus frei. Das Wesen sieht dich als orange Kapsel im POV-Bild und als Zeile „Beobachter (zweiter Charakter, orange): 2.4 m schräg rechts." Du kannst ihm schreiben (Chat) und ihn durchs Fenster beobachten; Overlays zeigen Bewusstsein (Selbstbild, Langeweile, POV), Chat und Gedanken.

## Was sich gegenüber v2 ändert

| | v2 | Neukonzept (v3) |
|---|---|---|
| Greifen/Ablegen | Ball greifen, tragen, auf Tisch legen | **entfällt** (Bälle nur Deko/Beobachtungsobjekt) |
| Aktionsraum | gehen, drehen, greifen, ablegen, oeffnen, warten, gehe_nach | gehen, drehen, **gehe_nach**, oeffnen, warten |
| Tools | keine | **keine** (Wunsch zurückgenommen) |
| Verlauf | Erinnerungen per Retrieval (2–3 Zeilen) | voller Verlauf bleibt gespeichert; Zugriff über Erinnerungs-Retrieval + **Handoffs** |
| Kontext/Stand | Zustandstext + letzte Erinnerungen | + **Handoff alle 100 Ticks** („Dein Stand") |
| Gedächtnis | Erinnerungen + Reflexionen | + **Remarkable-Kern** (unverlierbar, gepinnt) + **Konsolidierung** (Duplikate, Archiv, Beziehungen) |
| Context Manager | fester Zustandstext | Selbst → Handoff → Unverlierbar → Lage/Blickfeld → Erinnerungen (letzte + relevante) → Chatverlauf → Aktion |

## Ausdrücklich nicht

Keine Aufgaben, kein Spieler-Charakter für das Wesen, kein Benchmark, kein Fine-Tuning, keine Tools; die App ist lokal gebaut (ad-hoc signiert), Einzelplatz.


## v4 — Figur & fertige Map (24.12.2026)

- **KI-Figur:** Kenney „Mini Characters" `character-robot` (CC0, ≈ 780 Dreiecke, 1,25 m) statt Kapsel; **Beobachter:** `character-knight` (orange eingefärbt), beide mit Idle-Pose.
- **Map:** fertige CC0-Starter-Scene „Medieval MMO Starter Realm" (3dassets.dev), auf das ummauerte Städtchen (±20 m) zugeschnitten — 216 Bauteile, 118 k Dreiecke: 21 Gebäude, Mauer mit Türmen, Stadttor, Marktplatz mit Brunnen, 3 Stände, Tisch, Bänke, Laternen. Keine grauen Primitiven mehr.
- **Bau/Export:** `world/build_city.py` → `world.blend`, `city.usdz` (SceneKit), `char_robot.usdz`, `city.json` (28 Objekte, 70 Blocker, Spawn, Bälle). App lädt die USDZ-Dateien direkt in SceneKit.
- **Kollision:** nur Bauteile ≥ 2,6 m (Kanten 0,35 m eingerückt) blockieren; kleine Requisiten (Karre, Fass, Kiste, Bank, Tisch) sind Durchlauf-Deko → 656 erreichbare Zellen, alle 28 Objekte erreichbar.
- **Aktionen:** `oeffnen` entfällt (kein interaktives Tor) → `gehen, drehen, warten, gehe_nach`.
- **Tests:** 75 pure Tests, 6 Blender-Szene-Tests, 6 Live-Blender-Tests grün; echter 4B-Lauf im Städtchen: Brunnen → Tisch → Taverne → Marktstand 1, 17,8 m, 0 Kollisionen, p50 2,16 s. Spec: `docs/superpowers/specs/2026-12-24-v4-staedtchen-design.md`.


## v4.1 — Waldlager + neue Figur (24.12.2026)

- **Map:** kleine, einfache Waldlichtung (16,8 × 16,8 m) aus Kenney Mini Forest/Dungeon (CC0, Faktor 2,4): Gras, Pfad, Hütte, 2 Zelte, Feuerstelle, Tisch, Fass, Kiste, Zielscheibe, Fahne, Fels, Bäume, Zaun; 16 Objekte, 16 Blocker.
- **KI-Figur:** Quaternius Worker_Male (1,75 m, Idle-Pose, eingefärbt) — größer und hübscher als der 1,25-m-Kenney-Roboter; Beobachter-Ritter orange 1,65 m.
- **Aktionen unverändert:** `gehen, drehen, warten, gehe_nach` (Ziele: huette, zelt_1, zelt_2, feuerstelle, tisch, fass, kiste, baum_1..4, zielscheibe, fahne, fels, red_ball, blue_ball).
- **Fixes:** USDZ Y-up (Stadt war 90° gekippt), Beobachter-Kinder werden mit ausgeblendet, FBX-Alpha 1, POV-Kamera 0,46 m vor dem Kopf.
- **Tests:** 75 pure + 6 Blender + 6 Live-Blender grün; echter 4B-Lauf: 17,9 m, 0 Kollisionen, p50 2,46 s, Render p50 126 ms.


## v5 — Pino-Prinzip (24.12.2026)

Vorbild Pino (pinos.world, @3eyes.iii): autonome KI in 3D-Welt. Übernommen:
- **Moves 1–3**: `aktion` + `plan` (0–2 Folgezüge als kurze Texte) → Warteschlange, Ausführung ohne Modellaufruf (`quelle: queue`).
- **Bedürfnisse ohne Modell** (`agent/pino.py`): Müdigkeit, Neugier, Gesellschaft, Ausdruck, Ruhe (0..1, sekündlich) + „Angebot" (2–3 passende Züge zum stärksten Drang) im Zustandstext.
- **Autopilot**: nichts Neues + letzter Zug warten/malen → weiterruhen ohne Modell (`quelle: autopilot`, max. 25 Runden).
- **Hobby malen**: Aktion `malen` + `motiv` → abstraktes PNG in `mind/kunst/` (`agent/art.py`); Fähigkeiten malen/erkunden/navigation/reden wachsen; `self.json` hat `beduerfnisse`, `faehigkeiten`, `kunst`.
- Nicht übernommen: Echte-Geld-Loop (Shop/Prints/Bounties), Schlaf-Charaktersheet, Bibliothek, Websites.
Spec: `docs/superpowers/specs/2026-12-24-v5-pino-design.md`. Tests: 90 pure + 7 live_blender + 6 scene. Echter 4B-Lauf: 1 Modellaufruf für 10 Ticks (plan+autopilot), 9,0 m, `gehe_nach huette`, latency 5,0 s.


## v6 — Creek Village, nichts hartcodiert, Pino komplett (24.12.2026)

- **Map:** fertiges **Creek Village** (Download `Creek_Village_V5_Complete_v05`, JadeRealms-Lizenz, Nutzung im Werk erlaubt): Dorfkern 52×50 m, Bach, Brücke, Wasserrad, Mühle, Häuser, Hof, Gemüsegarten, Bäume; `world/build_creek.py` schneidet aus, entfernt Gras-Büschel, fasst je Material zusammen, misst Höhenkarte + begehbare Zellen per Raycast. `city.json` = nur Physik (bounds, ground_z, heightmap, spawn, blockers).
- **Keine Objektlisten, keine Bälle, keine Ziele:** Aktionen `gehen` (relativ), `drehen`, `warten`, `malen`. Die KI sieht nur ihr Kamerabild; sie erkennt und beschreibt selbst, was da ist. `worlddata/act/observe/brain/mind/scene` + `GameScene.swift` (Bodenhöhe, bounds, keine Bälle) umgebaut.
- **Pino komplett:** Moves 1–3 (`plan`-Strings), Bedürfnisse/Angebot ohne Modell, Autopilot (skip), **DELTA** (unveränderte Kontextblöcke weglassen), **CLASSIFY** (fast/quality/skip), **EXPLORE** (Repetitions-Wächter), **ADAPT** (Herzschlag an Müdigkeit/Neugier).
- **Tests:** pure 88 · Szene 6 · Live-Blender 7; echter 4B-Lauf: 1 Modellaufruf für 10 Ticks, 2,4 m, latency 4,1 s, Render 434 ms.
- Spec: `docs/superpowers/specs/2026-12-24-v6-creek-pino-design.md`.


## v6.1 — Map 1:1 (Korrektur, 24.12.2026)

- Creek Village wird **1:1 wie geliefert** benutzt: voller Download-Stand (110×100 m, 19 844 Objekte inkl. Gras, Quell-Licht/-Himmel/-Kameras/-Animation bleiben); nichts zugeschnitten, gelöscht oder verschmolzen. Nur KI-Figur, Beobachter und POV-Kamera kommen dazu.
- SceneKit: `city.usdz` = gelieferte `Creek_Village_V5_Static.glb` nur nach USDZ konvertiert (42,8 MB).
- Physik über die ganze Map (Raycasts 1 m): 2 571 begehbare Zellen, 259 Blocker, Höhenkarte 108×100, Spawn (24,5; 2,5) Blick Norden.
- App-Tests still: `BM_NO_FOREGROUND=1` + `open -g` (kein Fokusklau).
