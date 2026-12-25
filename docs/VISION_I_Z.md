# BlenderMind | Vision I–Z | verbindlicher Ausbauplan

Stand 25.12.2026. Ziel: ein Bewohner einer veränderlichen Welt mit kontinuierlichem, nachvollziehbarem Eigenleben. Keine Behauptung von Bewusstsein. Originale Architektur für BlenderMind, keine Behauptung über Pinos internen Code.

**An die nächste KI:** Lies zuerst LIFE.md und den aktuellen Code. Jeder Buchstabe unten ist ein Vertrag. »Vorhanden« heißt Code vorhanden, nicht alle Abnahmetests erfüllt. »Ziel« ist noch umzusetzen. Nicht das komplette Projekt ersetzen. A–H, App, Exportpipeline und Navigation behalten. Kein neues LLM pro Tick. Keine Weltfakten aus LLM-Text. Keine heimlichen Änderungen der Karte. Immer nur ein Besitzer des physischen Zustands. Einen Vertrag nach dem anderen abarbeiten. Tests zuerst, echte Abnahme danach. Keine Ergebnisse erfinden.

## Systembild und unveränderliche Regeln

```text
Karte + Pose -> Sensor -> Beobachtung + Ergebnis
                         |
                         v
                  Journal (Ereignisse)
                         |
                         v
                Reducer (subjektiver Zustand)
                         |
                         v
       Bedürfnisse + Erinnerungen + Ziele -> Bewertung
                         |
                         v
         Chat / Aufgabe / Plan / Autonomie / Modell
                         |
                         v
                   Controller -> Aktion -> Ergebnis
                         |
                         v
           Playback / Blender / Swift (nur Anzeige)
```

- Weltwahrheit: CharState, NavGrid, Karte und tatsächliche Aktionsergebnisse. Subjektive Wahrheit: zuletzt beobachtete Objekte, Aussagen mit Quelle, Unsicherheit und abgeleitete Erinnerungen. Der Agent liest nie die vollständige Objektliste als Wissen. Navigation darf physische Geometrie für sichere Pfade verwenden.
- Ticks: eine abgeschlossene Entscheidung/ein protokolliertes Ergebnis. Simulationssekunden sind nicht Wandzeit. Monotone Uhr für Intervalle. SQLite-ID für Replay. Keines davon austauschen.
- Priorität: Shutdown/Pause/Stop, Chat, explizite Aufgabe, vorhandener Plan, erzwungene Ruhe, offene Untersuchung, autonomes Ziel, freie Auswahl, Modell. Chat gewinnt auch bei Schlaf. Kein autonomes Folgen des Beobachters.
- Einheiten: XY Meter, Yaw Grad (0 = +Y), Zeit Sekunden. Normierte Größen 0..1, Stimmung -1..1. Jede Zahlenänderung begrenzen. Keine NaN/Inf. Deterministische Tie-Breaks per Schlüssel.
- Jeder Input bekommt Herkunft. Ein geplanter Schritt ist kein Ergebnis. Eine fehlende Beobachtung ist kein Beweis der Zerstörung. Keine Erinnerung an zukünftige Ereignisse. Eine LLM-Antwort darf höchstens eine Absicht/Aussage erzeugen.
- Alle neuen Zustandsfelder haben Defaults; alte Ereignisse bleiben lesbar. Änderungen am Reducer erhöhen die Snapshot-Version in journal.py. Nie historische Ereignisse umschreiben. Keine Nutzerdaten in Git.
- Neue Module sollen ohne bpy, Netzwerk oder LLM testbar sein. Tests verwenden FakeBrain und synthetische Karten. Echte Szenen separat prüfen. Source-of-truth niemals in Swift verschieben.

## I — Ereignisse, Zeit und kausale Ordnung (Grundlage vorhanden)
**Ist:** journal.py speichert pro Welt/Agent Tick, Ergebnis, Pose, Bedürfnisse, Beobachtungen, Nachrichten, dt und Quelle. Reducer ist deterministisch. Offline-Ereignisse separat. 
**Ziel:** Ergänze ein versioniertes Envelope an der Grenze in decision.py. Felder: schema_version, world_id, agent_id, event_id (DB), tick (optional für offline), dt, type, action_id, payload. Union für step/offline/lifecycle. action_id wird beim Start erzeugt und beim Ergebnis übernommen; abgebrochene/unterbrochene Aktionen ausdrücklich kennzeichnen. Migration alte payloads über Adapter, keine Änderung der DB-Originale. Validierung vor INSERT. Bei falschem Typ, negativen dt oder doppeltem Tick kein Redux-Update. Erhalte Legacy-Unique(stream,tick).
**Test:** identische Eingaben ergeben bytegleich kanonisierten JSON-Zustand; Duplikat verändert nichts; falsche Eingabe hinterlässt weder Event noch veränderten Zustand; Unterbrechung erzeugt keine falsche Ankunft; Pause 10 s zählt 0 s.
**Abnahme:** 10.000 Ereignisse replayen; Endzustand gleich Live-Reducer.

## J — Wahrnehmung und Aufmerksamkeit (teilweise)
**Ist:** perception.Eyes.scan(pose,known) liefert seen/missing. Radius 12 m, ±60°, geometrische Sicht. Fokus in cognition.observe anhand Neuheit, Konfidenz, Änderung und Interesse. Korrektur: Kandidaten hinter dem Agenten verdrängen keine sichtbaren; alter Ort eines verschobenen Objekts kann als nicht gefunden gemeldet werden.
**Ziel:** pro Kandidat strukturierte Beobachtung mit observed_at, uuid, position, confidence, bearing, distance, occlusion und source. Sichtbudget 80 Winkelkandidaten, sortiert Entfernung dann ID. Aufmerksamkeit maximal 3 IDs pro Tick; Fokus mit 2 Ticks Haltezeit außer dringender Änderung. Audio und Bildsensoren später als getrennte Quellen. Sensor liefert keine unsichtbaren Koordinaten.
**Test:** Objekt hinter Wand, außerhalb FOV, über Radius oder ohne geladene Liste darf keine Erkenntnis erzeugen. 100 Objekte hinter Agenten plus ein sichtbares: Sichtbares bleibt. Verschobene Brücke: alt nicht gefunden, neuer Ort erst nach Sicht. Fehlende Sicht ≠ absent.

## K — Objektidentität und Weltänderung (teilweise)
**Ist:** bm_uuid in Exporten; alter Namens/Positions-Fallback. Reducer erkennt Änderungen in Position, Größe, Rotation, Parent. 
**Ziel:** UUID beim ersten Export in der autorisierten Quelldatei speichern (nicht ungefragt speichern); Duplikate als Exportfehler. world_id dauerhaft, revision separat pro Export. revision markiert Sensordaten, löst keine automatische Enthüllung aus. Toleranzen 0.1 m Position, 5° Rotation, 5 % Größe; Parent per UUID exakt. Status: observed, absent_at_last_location, uncertain. Keine neue Identität aus Namen allein. Alte Welten explizit legacy behandeln. v6.15-Wasser/Exportänderungen behalten.
**Test:** Rename mit gleicher UUID behält Erinnerung; verschobenes Objekt außerhalb Sicht bleibt unlokalisiert; Kopie erhält neue UUID; gleichnamige verschiedene Welt trennt Streams; leerer/kaputter Export bildet keine Massen-Abwesenheit.

## L — Subjektives episodisches Gedächtnis (erweitert)
**Ist:** episodic.py indexiert Ankunft, Abbruch, bis zu 3 Objektänderungen und 3 Aussagen pro Tick. Maximal 256 abgeleitete Episoden; Journal bleibt vollständig. Wichtigkeit .45 (gesehen), .8 (Ergebnis), .95 (Änderung), .65 (Aussage). Stärke = Wichtigkeit * 0.5^(Alter/(600+86400*Wichtigkeit^3)). Abruf: .55 Stärke + .35 Wortübereinstimmung + .10 räumliche Nähe exp(-d/8), höchstens 8. Aussagen origin statement:<speaker>. Live-Kontext enthält Herkunft und Tick.
**Ziel:** Episode zusätzlich event_id, subject_ids, valence, revision; keine LLM-erfundene Lebensgeschichte. Speicher in drei Schichten: aktueller Kontext (4–8 Episoden), indexierte Episoden (256), vollständiges Journal. Bei Wiederabruf keine Weltfakten aktualisieren. Spätere Konsolidierung fasst nur zitierte Event-IDs zusammen. Retrieval anhand UUID und Wörter, danach räumlich. UI erklärt Quelle und Alter.
**Test:** verfällt mit Simulationszeit, niemals unter Null; wichtige Erinnerung verdrängt gewöhnliche; 400 Sichtungen <=256 Indexeinträge; Mond-Erfindung im raw wird nicht Erinnerung; Fremdaussage bleibt unbestätigt; Replay identisch.

## M — Affekt, Erregung, mentale Kapazität (teilweise)
**Ist:** mood, arousal, control, confidence, mental, fatigue. Exponentielle Rückkehr zum Basiswert und Fehlerreaktion. Schlaf reduziert mental zusätzlich.
**Ziel:** Definiere jede Stärke als Engine-Zahl, keine Psychodiagnosen. Ereignisänderungen separat protokollieren: Ankunft mood +.12, Abbruch -.15 (bereits vorhanden); Überraschung erhöht arousal, Schlaf senkt es. Neue Schwellen nur nach Messung. Stimmung höchstens ±.06 auf Exploration; kann keine Stop/Chat-Regel umgehen. Inspector zeigt die letzten 3 kausalen Beiträge samt Ereignis-ID.
**Test:** 100 Fehlschläge bleiben im Bereich; ohne Ereignis Rückkehr zur Basis; keine künstliche Belohnung für Modelltext; dieselben Eingaben reproduzierbar.

## N — Erwartung, Überraschung und Lernen (teilweise)
**Ist:** regionaler EMA für Erfolgswahrscheinlichkeit, Start .5, Update p += .2*(outcome-p); surprise = abs(outcome-p). forecast nutzt Chancen, Kosten, Müdigkeit, Stimmung.
**Ziel:** beim Zielstart Erwartung fixieren: {goal_id, success_p, predicted_cost_m, predicted_seconds, start_tick}. Bei Ankunft/Abbruch genau einmal mit echtem Ergebnis vergleichen. Abbruch durch Chat ist neutral, kein Misserfolg. Ortstyp/Aktionsklasse separat schätzen, ab 5 Beobachtungen regionale Werte nutzen. Erklärungsdaten an UI, keine LLM-Korrektur der Statistik.
**Test:** zehn Erfolge erhöhen p monoton, zehn echte Misserfolge senken p; ein Duplikat zählt nicht; Chat-Abbruch neutral; Vorhersage nicht nachträglich verändern; Kalibrierung auf Laborprotokoll messen.

## O — Wünsche, Motive, längerfristige Ziele (erweitert)
**Ist:** freies Explore/Rest, aktive Ziele, Untersuchung, neue Revisit-Auswahl. motivation.remembered_places wählt bis zu 6 bekannte Regionen, letzter Besuch >=15 Ticks, Abstand 2..12 m. Wert .55 Ortswert + .25 min(Alter/100,1) + .20*(1-d/12). Ziel innerhalb 1 m am bekannten Ort auf NavGrid, Weg <=14 m, gesperrte Zellen ignorieren. Nur wenn die normale Auswahl keine zugelassene Aktion liefert. Utility = .30 Neugier + .15 max(Ruhe,Müdigkeit) + .38 Langeweile + .10 max(0,-Stimmung) + .28 - .012 Weglänge. Schwelle .45 und mindestens der aktuelle Ruhewert nach Wiederholungsabschlag. Revisit zählt nicht als neue Exploration; 40 Ticks Cooldown.
**Ziel:** ein Register von höchstens 8 offenen Zielen {id, kind, evidence_ids, target, created_tick, expires_tick, priority, status}; pending/active/suspended/succeeded/failed/cancelled. Maximal ein aktives freies Ziel. Zielvorschläge aus Bedarf, offener Frage, bekanntem Ort oder bestätigter Aufgabe. Motive: explore, revisit, investigate, rest, social (Gespräch nur mit verfügbarer Gegenstelle). Utility = benefit - echte Weg-/Zeitkosten - Risiko; gleiche Priorität deterministisch. Hysterese: bestehendes Ziel behalten, außer konkurrierendes freies Ziel ist >=.15 besser. Bei Stop löschen, keine heimliche Wiederaufnahme. 
**Test:** alle freien Ziele belegt, Sperre und unmögliche Pfade eingehalten, Chat verdrängt sofort, Ankunft nur bei Controller-Bestätigung, Ortsbesuch zählt nicht doppelt.

## P — Planen, Ausführen und Umplanen (teilweise)
**Ist:** planning.py erstellt kurze Untersuchung approach/turn/inspect; pro Schritt neu geplant, höchstens fünf Versuche. Autopilot besitzt begrenzte Wegsegmente.
**Ziel:** einfacher hierarchischer Planer vor allgemeinem GOAP: Ziel -> 1..5 Schritte -> vorhandene Aktionen. Schritt: {kind, preconditions, expected, timeout_ticks, retry_limit}. Vor jeder Ausführung Pose, Ziel, Navigation und Abbruchgeneration prüfen. Fortschritt aus result. Kein zweiter Bewegungspfad. Wenn zwei Fehlversuche oder Zeitbudget verbraucht: gescheitert/ungeklärt, Grund protokollieren und neu wählen. 
**Test:** Wand erscheint zwischen Schritten, nächste Bewegung plant neu; Stop leert Queue und verwirft veraltete Items; kein phantom success; Plan mit unerfüllbarer Voraussetzung terminiert.

## Q — Interessen, Routinen, Persönlichkeit (teilweise)
**Ist:** interests nach beobachtetem Fokus/Erfolg, regions mit visits/value/last, habits mit Erfolgsschätzung, kleine Anpassungen an curiosity/persistence. 
**Ziel:** Interessen über stabile Objekt-IDs und Kategorien; nach positiver belegter Erfahrung v += .08*(1-v), nach wiederholtem neutralem Kontakt langsamer sinken; Grundwerte konfigurierbar, Veränderung max .01 pro simulierter Stunde für Persönlichkeit, nicht für Interessen. Routine ist Tageszeitfenster plus bekannte Region, entsteht erst nach 3 bestätigten Besuchen an 3 simulierten Tagen. Routine optional, kein harter Zwang.
**Test:** 2 Agenten mit unterschiedlicher Ausgangsneugier entwickeln unterscheidbare Touren bei gleichen Bedingungen; kein Interesse aus beliebigem Prompt; Routine bricht bei Stop oder neuer Geometrie.

## R — Überzeugungen, Fragen, Untersuchung (teilweise)
**Ist:** beliefs aus Nachrichten (verified=False); questions mit Status für verschwundenes Objekt. 
**Ziel:** {claim_id, subject, predicate, value, source, evidence_ids, confidence, status}. Status unverified, supported, contradicted, uncertain. Beobachtungen können nur passende Claims stützen/widerlegen. Bei Widerspruch alte Version behalten, neue Belege verlinken. Fragen aus Widerspruch/Abwesenheit, nicht jeder neue Gegenstand. Fragebudget 32, Auswahl nach Dringlichkeit und Informationsgewinn, keine Endlosschleife.
**Test:** »Ich war dort« bleibt eine Aussage auch wenn der Agent die Region sieht; zwei widersprüchliche Aussagen bleiben getrennt; Brücke wieder sichtbar löst offene Ortsfrage, beweist nicht Ursache der Änderung.

## S — Autobiografie und Kontinuität (teilweise)
**Ist:** Journal.biography gliedert echte Ereignisse nach simulierter Woche/Tag; keine generative Erfindung. 
**Ziel:** Tagesübersicht nach Salienz: max 10 Ereignis-IDs, erste/letzte Position, Ziele/Ergebnisse, offene Fragen. Text optional aus diesen Daten, mit überprüfbaren Quellen. Kein LLM während Replay. Live-Inspector Link zur ausgewählten Episode. Alte historische Aussage bleibt unverändert, auch bei späterer Korrektur.
**Test:** Tage wechseln nach 86400 Simulationssekunden; jede Zeile auf Event-ID zurückführbar; unverifizierbare Behauptung wird als Aussage oder gar nicht dargestellt.

## T — Schlaf, Offline-Zeit, träumende Reorganisation (erweitert)
**Ist:** freie Ruhe ab Müdigkeit >=.85, bis <=.45; Chat darf unterbrechen. Schlaf baut mental zusätzlich mit Halbwert 60 s ab. Offline optional, max 12 h Ruhe; keine erfundene Bewegung. Dreams nur IDs bekannter Dinge als ausdrücklich imagined/unverified.
**Ziel:** explizite Zustände awake, drowsy, asleep, waking. Schlaf nur nach echtem Warten, kein Bildschirm-/Animationstrick. Ruheintervall exakt einmal verrechnen; Offline-Event beendet aktives Ziel, keine Auto-Bewegung. Konsolidierung ausschließlich aus bestehenden Episoden, Traum niemals Sensor. Weckgrund und Ruhezeit loggen. Keine Hintergrundprozesse ohne explizite Aktivierung.
**Test:** hohe Müdigkeit wählt Ruhe selbst bei Routine; Chat kommt sofort durch; Pause zählt nicht als Schlaf; Offline-Zeit >12 h wird gekappt; kein Traum wird belief oder object; Wiederanlauf behält Pose.

## U — Körper, Blick, Animation (teilweise)
**Ist:** Playback, Sichtkegel-Vorschau, optionale IK-Ziele bm_foot_L/R. Kein getestetes universelles Rig.
**Ziel:** visuelle Schicht übernimmt bestätigten Pfad, berechnet Geschwindigkeit/Turnrate und Phasen idle, walk, turn, rest. Zielblick aus Fokus, max 90°/s, getrennt von physischem Sensor-Yaw. Füße bei Standphase auf gefundener Bodenhöhe halten, bei fehlendem Raycast zu Standardanimation zurückfallen. Erst Original-Worker-Rig inspizieren und gezielt opt-in adaptieren. Keine automatische neue Rig-Hierarchie.
**Test:** Kollisionsresultat mit Animation an/aus identisch; Unterbrechung startet aus aktuell gezeigter Pose ohne physische Teleportation; Treppe/Unebenheit/fehlender Boden im echten Blender; Swift/Blender Screenshot und Sichtprüfung.

## V — Modell-Scheduler und Ressourcen (teilweise)
**Ist:** executive.Scheduler serialisiert Modelljobs mit Priorität und TTL; kein echtes Interrupt laufender Inferenz.
**Ziel:** Prioritäten chat100, active-plan70, choice50, reflection10; pro Agent max 1 wartender Job je Typ. Jeder Job erhält generation, request_id, agent_id, deadline. Veraltete Antworten vor Anwendung verwerfen. Ein einziger GPU-Zugriff gleichzeitig. Reflexion bei Last auslassen. Queue-Metriken und Antwortlatenz im Inspector. Stop muss unabhängig von GPU-Aufruf funktionieren.
**Test:** 10 Reflexionen blockieren keinen Chat nach laufendem Job; abgelaufene Jobs starten nicht; Antwort alter Generation verändert keine Pose; Fehler leeren inflight; deterministischer FakeBrain-Test.

## W — Prozessgrenzen und Fehlerbehandlung (teilweise)
**Ist:** decision.Mind in-process / optional Remote über blendermind/1 JSON-Zeilen. Controller hat Navigation, Chat, Modell. 
**Ziel:** Handshake {protocol,schema,capabilities}; Request-ID, bounded payload, definierte Fehlerantwort. Timeout und Neustart nur bei explizit behandeltem Status. Journal ist einzige Recovery für Kognition; nie zwei Writer desselben Streams. Bei Kindprozess-Abbruch freie Autonomie pausieren, Chat/UI Fehler anzeigen, kein unendlicher Block in readline. Kein zweiter paralleler Controller.
**Test:** falsche Version, ungültiges JSON, Kindprozess-Ausfall, verzögerte Antwort, Neustart nach commit-before-response; keine doppelte Anwendung eines Events. Lokaler und Remote-Reducer ergeben gleiche Zustände.

## X — Persistenz, Replay und alternative Historien (erweitert)
**Ist:** SQLite mit unveränderlichen events, Snapshots alle 100 Events, Reducer-Version 2. Alte Snapshots werden ignoriert und aus Events neu berechnet. Fork kopiert einen Stream bis inklusive Datenbank-ID in neue SQLite-Datei; erhält Original-IDs und Zeitstempel, speichert origin. Quelle read-only, Zieldatei muss neu sein. Noch kein kompletter physischer Branch.
**Ziel:** sichere Schema-Migration, WAL nach Messung, Hash für Weltrevision, integritätsgeprüfter Snapshot. Branch manifest enthält source world/revision, event ID, Pose, Bedürfnisse, exploration, RNG-Zustand, alle benötigten Controllerdaten; erst dann Live-Fork-Start erlauben. Im UI Zeitleiste mit Event-ID, Wiedergeben der Pose ohne Aktionsausführung; Branch immer eigene Mind-Verzeichnisse. Keine automatische Löschung. 
**Test:** Replay gleich Reducer, alte Snapshot-Version korrekt, Fork lässt Original unverändert und fremde Streams draußen; doppelte Zieldatei abgelehnt; reproduzierbare Weltrevision erforderlich; Fehler bei append lässt Zustand konsistent.

## Y — Mehrere eigenständige Bewohner (Labor vorhanden)
**Ist:** agent.lab simuliert getrennte Streams/Zustände, gemeinsames Terrain, unbestätigte Regionsaussagen bei Distanz <=5 m alle 20 Ticks. Keine körperliche Kollision unter Agenten und kein Mehragenten-Renderer.
**Ziel:** WorldHost besitzt statische Karte plus alle realen Posen. Sensor bekommt nur sichtbare andere Agenten. Stable agent_id getrennt von Name. Zwei-Phasen-Tick: alle beobachten alten Weltzustand, alle schlagen Aktionen vor, Host löst Konflikte deterministisch auf (Tick-Rotation der Priorität), alle erhalten Ergebnis. Mündliche Nachrichten über sicht-/hörbare Distanz, provenance mit speaker_id. Jeder Agent eigene Bedürfnisse, Ziele, Journalstream, Gedächtnis. GPU-Scheduler teilen. Renderer erst nach Headless-Abnahme.
**Test:** 2/4/8 Agenten mit gleichen Seeds wiederholbar; kein Gedankenlesen; Nachricht bleibt unbestätigt; niemand läuft durch andere, Deadlock endet mit Warte/Umweg; ein pausierter Agent zerstört keine anderen Streams.

## Z — Experimentieren, Messen, Abnehmen (Labor vorhanden)
**Ist:** CLI Labor, Replay, Biografie, Fork. Metriken Zellen, Ankunft/Abbruch, Ersatzaktionen, Kontakte, Kollisionen, ms/step und neue Revisit-Zahl.
**Ziel:** manifest JSON pro Versuch: commit, world_id/revision, seed, agents, ticks, dt, config, Plattform, Ergebnis. Kontrolllauf A–H gegen neue Kognition bei gleichen Seeds. Metriken pro Agent: eindeutige besuchte Zellen, wiederholte Besuche, echte Ankunft/Abbruch/Unterbrechung, Ruheanteil, Fragen gelöst/ungeklärt, Modellaufrufe und Token, Abstand, Kollisionen, p50/p95 Zeit, DB-Größe. Keine künstliche Optimierung auf eine Zahl. Ziel initial: 0 unerwartete Kollisionen; 100% Replay-Gleichheit; 10k Schritte pro Agent; unter 10 ms/step Headless als Benchmarkziel, nicht als Garantie. 
**Testfälle:** leere Karte, Sackgasse, dichte Stadt, Brücke entfernt/verschoben, erzwungener Schlaf, Neustart, parallel Chat, Modelltimeout, 2/4/8 Agenten. Laborresultate nicht mit Live-LLM-Ergebnissen verwechseln.

## Reihenfolge für die nächste KI

1. **I + X**: versionierte Event-Validierung, Tests kaputte Inputs und Snapshot-Kompatibilität. 
2. **J + K + R**: stabile IDs, belastbare Beobachtung, echte Fragen. Echte Brücke bei Hot-Reload prüfen.
3. **L + S**: Event-IDs für Erinnerungen und nachvollziehbare Lebensgeschichte.
4. **N + O + P + Q + M + T**: Ziele/Erwartung/Lernen/Ruhe in gemeinsamer Auswahl; Test Szenarien und Hysterese. Nur danach neue Gewichte ändern.
5. **V + W**: Scheduler-Generation und nicht blockierende Recovery. Mac-Test mit echtem Modell.
6. **U**: Original-Rig testen; vorhandene Darstellung verbessern.
7. **Y + Z**: Konfliktlösung im Labor, erst dann mehrere Bewohner im Renderer. Benchmarks und Mac-Abnahme.

**Definition fertig:** Code für Vertrag existiert, Tests rot→grün dokumentiert, alle bisherigen Tests grün. Alte Karten und Nutzerdaten kompatibel. Kein UI-Knopf ohne Funktion. Bei fehlender Originalwelt, Modell oder Mac ist Abnahme offen. Fortschritt je Buchstabe mit Beleg und Restarbeit in HANDOFF.md schreiben.
