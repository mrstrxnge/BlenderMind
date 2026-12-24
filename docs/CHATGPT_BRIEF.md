# Brief für ChatGPT (kopierbar) — Ideen für BlenderMind

Ich baue „BlenderMind": Ein kleines Sprachmodell (Qwen3.5 4B, lokal via llama.cpp, Q4) lebt als Roboterfigur in einer kleinen 3D-Welt (ein 24×24 m Hof mit Wänden, Tisch, Kisten, Baum, Tür). Ich bin Beobachter und laufe als zweiter Charakter in First Person (WASD + Maus) im selben Hof herum; ich kann zuschauen und mit ihm chatten. Läuft als macOS-App (SceneKit-Game-Fenster; Blender rendert headless das Kamerabild des Wesens).

**So tickt das Wesen (alle ~2–3 s eine Entscheidung):**
- Es „sieht" nur sein eigenes Kamerabild (448×336, Augenhöhe) und bekommt dazu einen Zustandstext: Position/Blickrichtung, 5 Boden-Abstände, „Im Blickfeld" (sichtbare Objekte mit links/Mitte/rechts + Metern), Langeweile 0–100, ein paar Erinnerungen, Chat-Nachrichten, wo der Beobachter steht.
- Es antwortet mit JSON: `denken` (1 Satz), `sagen`, Aktion (`gehen`, `drehen`, `gehe_nach`, `oeffnen`, `warten`), plus `merk` (dauerhafte Erinnerung) und `notiz`. Schema-erzwungen.
- Bewegung läuft als Echtzeit-Playback zwischen den Entscheidungen (1,2 m/s, Kollision). `gehe_nach` plant einen A*-Pfad zu Tisch/Ball/Baum/Kiste/Tür (bis 9 m pro Schritt) — weil das 4B selbst nicht mehrstufig navigieren kann.
- Kein Greifen/Ablegen (Wunsch zurückgenommen), keine Tools/Function-Calls.
- Persönlichkeit: alle 15 Ticks eine Reflexion, die Selbstbild, Eigenschaften, Vorlieben/Abneigungen, Interessen, Vorhaben in `self.json` fortschreibt; das Selbstbild steht im Zustandstext.
- Gedächtnis: jedes Ereignis, jeder Chat, jede Reflexion bleibt in `memory.jsonl` gespeichert; im Zustandstext stehen nur die letzten 2 Erinnerungen + 2 Stichwort-Treffer (Retrieval).
- Neu geplant: alle 100 Ticks schreibt das Modell ein kurzes „Handoff" (Wo stehe ich, was war wichtig, was habe ich vor) → steht als „Dein Stand" in jedem Zustandstext; zusätzlich ein kleines unverlierbares „Remarkable"-Kern-Gedächtnis (max. 8 Sätze), das gepinnt bleibt.
- Langeweile ist deterministisch (steigt beim Warten, sinkt bei neuen Ecken/Objekten/Chat) und drückt als Hinweis zu Abwechslung.

**Hardware/Constraints:** MacBook Pro M4 Pro, 24 GB; llama.cpp; ~1.500 Prompt-Tokens + ~70 Output-Tokens pro Entscheidung; 1 Entscheidung alle ~2–3 s; alles offline, keine Cloud; ein Modell ≤ 9B (aktuell 4B).

**Was mäßig läuft:** Das 4B plant schlecht (dreht sich im Kreis, „zentriert" Objekte statt hinzulaufen, vergisst wo Dinge sind), wiederholt Aktionen, erfindet manchmal Dinge im Bild; Persönlichkeit/Reflexion funktioniert überraschend gut; `gehe_nach` + Hinweis-Zeilen (bei Wiederholung/Hindernis) + Affordanzen („Ablegen/Greifen jetzt möglich") haben viel gebracht.

**Meine Frage an dich:** Welche Ideen hast du, um dieses „kleine LLM lebt in einer Welt"-Setup besser zu machen — insbesondere:
1. Wahrnehmung & Zustandstext (was sollte rein, was raus — z. B. Kartenskizze, Objektgedächtnis, räumliche Erinnerungen?)
2. Entscheidungsarchitektur (z. B. Plan-Schicht vs. reaktive Ebene, Aufgaben-/Vorhaben-Stack, Neigungen/Drives, Zufall, optionale Denk-Schritte — ohne das 2–3-s-Budget zu sprengen)?
3. Langzeitgedächtnis & Identität (Handoff-Ansatz, Remarkable-Memories, Beziehungen zu Objekten/Beobachter, Tagebuch, Träume?)
4. Soziale Interaktion mit dem Beobachter (Chat, gemeinsame Aktivitäten, Rollen, kleine Spiele/Aufträge, Geschenke?)
5. Wie man aus dem Passiv-Zuschauen ein fesselndes Erlebnis macht (Ziele des Beobachters, Ereignisse, Weltveränderung, Szenarien)?
6. Robustheit/Tempo mit 4B-Modellen (Prompt-Tricks, Schema, Wiederholungs-/Schleifen-Erkennung, bessere Tool-freie Steuerung)?
Bitte konkret, mit Aufwand/ Nutzen für ein Hobbyprojekt, und gern mit Verweis auf ähnliche Ansätze (Generative Agents, Voyager, Small-LM-Agents, Embodied LLM).
