# BlenderMind — Projektbeschreibung (Stand: Neukonzept 24.12.2026)

## In einem Satz

Ein kleines Sprachmodell (Qwen3.5 4B) lebt als Roboterfigur in einem kleinen 3D-Hof, sieht die Welt durch seine eigene Kamera, entscheidet selbst was es tut, erinnert sich, entwickelt sich — und du bist als zweiter Charakter in First Person (WASD + Maus) mittendrin, kannst zuschauen und mit ihm chatten.

## Die Welt

Der Hof (24 × 24 m) mit Wänden, Tür + Kammer, Tisch, Kisten, Baum, zwei Bällen. Blender rendert headless das Kamerabild des Wesens (EEVEE, 448×336), SceneKit zeigt dir dieselbe Welt als Game-Fenster (Szenen aus `layout.json`). Alles läuft in einer macOS-App: Doppelklick startet Welt + Modell + Schleife, Beenden (⌘Q) speichert und beendet alles.

## Das Wesen

- **Wahrnehmung:** Ein Bild aus seinen Augen pro Schritt + ein Zustandstext mit „Körpergefühl": Position/Blick, 5 Boden-Abstände, **Im Blickfeld** (was es sieht — links/Mitte/rechts, in Metern), Langeweile, Erinnerungen, Chat, Beobachter.
- **Aktionen (ohne Greifen):** `gehen`, `drehen`, `gehe_nach` (A*-Pfad zum Tisch, Ball, Baum, Kiste, Tür — bis 9 m pro Schritt), `oeffnen` (Tür), `warten`. **Die Greif-/Ablege-Mechanik (Bälle tragen) fällt weg** — Bälle und Gegenstände sind Teil der Welt, die es betrachten und anlaufen kann, aber nicht mehr manipuliert. „In Greifreichweite" und die Greif-/Ablege-Affordanzen entfallen.
- **Werkzeuge (Tools):** Das Wesen bekommt eine Toolbox und darf pro Schritt zusätzlich ein Werkzeug aufrufen (Name, Zweck und Parameter stehen im Prompt; der Loop führt es aus und legt das Ergebnis in den nächsten Zustandstext):
  - `verlauf(von_tick, bis_tick | letzte_n)` — **Zugriff auf seinen eigenen Verlauf** bis zum aktuellen Stand: was es erlebt, gedacht, gesagt und getan hat (alles bleibt chronologisch gespeichert).
  - `erinnerung_suche(stichwort)` — sein Langzeitgedächtnis durchsuchen.
  - `merken(text, wichtig?)` — etwas dauerhaft speichern; `wichtig` = unverlierbar (Remarkable).
  - `notiz(text)` — kurzes Arbeits-Notizbuch.
  - `uhr()` — Tages-/Uhrzeit.
  - Erweiterbar: neue Tools sind Python-Funktionen + Eintrag in einer Tool-Registry (Name, Beschreibung, Schema).
- **Gedächtnis & Verlauf:** Jedes Ereignis, jeder `merk`, jede Reflexion, jeder Chat bleibt in `memory.jsonl` / `chat.jsonl` — nichts wird vergessen. Der Verlauf ist über das Tool `verlauf` jederzeit abrufbar.
- **Handoff alle 100 Ticks:** Das Modell schreibt kurz (≈ 80–120 Wörter) einen **Handoff**: „Wo stehe ich, was ist zuletzt Wichtiges passiert, was habe ich vor, welche Fakten (z. B. wo steht was) muss ich behalten". Der neueste Handoff steht in jedem Zustandstext als Block **„Dein Stand (Handoff von Tick N): …"** — so holt sich das Wesen jederzeit einen aktuellen Stand, auch nach Neustart oder langen Läufen, ohne dass der Kontext wächst. Alte Handoffs bleiben als Datei in `handoffs/` erhalten.
- **Remarkable-Memory-Handoff:** Beim selben Anlass entsteht zusätzlich ein kleines **Kern-Gedächtnis „unverlierbar"** (max. ~8 Einträge, z. B. „Was war besonders", „Was habe ich über mich gelernt", „Was will ich nie vergessen"). Es wird beim Handoff fortgeschrieben und in jeden Zustandstext gepinnt — es kann nicht durch normales Vergessen/Retrieval verdrängt werden.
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
| Aktionsraum | gehen, drehen, greifen, ablegen, oeffnen, warten, gehe_nach | gehen, drehen, **gehe_nach**, oeffnen, warten + **Tools** |
| Verlauf | Erinnerungen nur per Retrieval (2–3 Zeilen) | **Tool `verlauf`** — voller Zugriff auf alle Ereignisse bis jetzt |
| Kontext/Stand | Zustandstext + letzte Erinnerungen | + **Handoff alle 100 Ticks** („Dein Stand") |
| Gedächtnis | Erinnerungen + Reflexionen | + **Remarkable-Kern** (unverlierbar, gepinnt) |
| Tools | keine | `verlauf`, `erinnerung_suche`, `merken`, `notiz`, `uhr` (erweiterbar) |

## Ausdrücklich nicht

Keine Aufgaben, kein Spieler-Charakter für das Wesen, kein Benchmark, kein Fine-Tuning; die App ist lokal gebaut (ad-hoc signiert), Einzelplatz.
