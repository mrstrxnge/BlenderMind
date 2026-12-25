# BlenderMind nach v6.13 | Betrieb und Abnahme

## Verbindliche Kernvision A–Z

Nur ein autonomes Wesen ist Produktziel. Mehragentenbetrieb ist deaktiviert; alte Streams bleiben lesbar. Fork und separater Mind-Prozess sind historische optionale Werkzeuge, keine Ausbauziele. Die folgenden Betriebsbefehle dokumentieren vorhandene Funktionen, nicht den gewünschten Produktumfang.

Der verbindliche Ausbauplan steht in [VISION_I_Z.md](VISION_I_Z.md). Der episodische Index speichert bis zu 256 aus Ereignissen abgeleitete Erinnerungen; die vollständige Historie bleibt im Journal. Freie Wiederbesuche bekannter Orte werden getrennt von Erkundung gezählt. Ab .85 Müdigkeit hat freie Ruhe Vorrang, bis .45 erreicht ist. Chat und explizite Aufgaben behalten Vorrang.

## Was automatisch läuft

1. Starte die App wie bisher. Im Selbst-Fenster öffne „Mind Inspector“. Die Werte stammen aus dem letzten verarbeiteten Tick. Fehlen Gewichte, war die Aktion kein neuer Vergleich zwischen Ruhe und Erkundung.
2. Prüfe im Mind-Ordner `life.sqlite`. Pro Weltname und Agent gibt es einen Ereignisstrom. Verwende eindeutige Kartennamen. Nur ein Live-Prozess darf denselben Mind-Ordner schreiben. Die vier alten Dateien self.json, world.json, memory.jsonl und chat.jsonl bleiben in Gebrauch. Bei erstmaligem Vorhandensein legt das Journal zusätzlich eine Kopie ab. Es übernimmt noch keine vollständige Migration.
3. Das Journal enthält lokale Chattexte, Modellantworten und Positionen. Nicht in Git einchecken. Vor einem Update den gesamten Mind-Ordner bei gestoppter App sichern. Bei einem Rollback den gesicherten Ordner mit der passenden App-Version wiederherstellen.
4. Eine Entscheidung zählt als Ereignis. Offline-Ruhe erzeugt ein eigenes Ereignis. Alle 100 Ereignisse wird der Zustand der Kognition gespeichert. Ein Replay liest ab dem letzten passenden Snapshot bis zur angegebenen **Datenbank-ID**. IDs laufen über alle Agenten. Alte Antworten werden dabei nicht neu angefragt. Das Replay rekonstruiert den kognitiven Zustand, keine Blender-Frames.
5. Die körperliche Simulation bleibt im bestehenden Controller. Das Wahrnehmungsmodul prüft den simulierten Endpunkt einer Aktion. Die sichtbare Figur holt ihn über Playback ein. Blickvorschau und Beschleunigung verändern keine Kollision oder Zielankunft.

## Start außerhalb der App

Im Repo-Stamm mit Python 3.11 oder neuer. Für Versuche immer einen separaten Mind-Ordner angeben.

```bash
python3 -m agent.live --background --mind-dir runs/demo/mind --run-dir runs/demo/live --test-ticks 10
python3 -m agent.lab runs/demo/mind/life.sqlite --replay local --biography
python3 -m agent.lab runs/demo/mind/life.sqlite --replay local --until 5
python3 -m agent.lab runs/experiment.sqlite --ticks 5000 --seconds 3
python3 -m agent.lab runs/experiment.sqlite --replay local --until 100
python3 -m agent.lab runs/experiment.sqlite --replay local --until 100 --fork runs/branch.sqlite
```

- `--background` startet die normale Schleife ohne bpy, Rendering und Sprachmodell. Freie Gespräche sind deaktiviert. Laufende Bewegungen nutzen das gleiche Raster. Ohne Ticklimit mit CONTROL stoppen.
- `--offline-rest` beim Start optional ergänzen. Verstrichene Zeit seit letztem Ereignis wird als höchstens zwölf Stunden Ruhe verrechnet. Keine Bewegung, kein Gespräch, keine erfundenen Sichtungen. Standardmäßig aus.
- `--mind-python /absoluter/pfad/python3` startet Journal, Kognitionszustand und Bewertung in einem Kindprozess. Diese Option braucht eine Python-Installation, die das Paket agent laden kann. Kommunikation über stdin/stdout mit Protokollversion und Anfrage-ID. Der Prozess endet mit dem Controller. Navigation, Modellzugriffe und Chat bleiben im Controller.
- Mit BM_WORLD_DIR ein anderes Kartenpaket wählen. Beim Replay einer fremden Karte `--world` mit dem Namen aus city.json setzen. Alte Datenbanken sind im Labor nur lesbar. Ein neuer Versuch benötigt einen freien Dateinamen. --fork erzeugt eine getrennte Datenbank mit den Originalereignissen eines Streams bis zur ID; die Quelle bleibt unverändert. Kein Fortsetzen der physischen Simulation aus dem Fork. Snapshot-Version 3 rekonstruiert alte Snapshots aus den Originalereignissen.
- Das Labor erlaubt exakt einen Stream (local). Frühere nummerierte Streams können weiterhin gelesen werden. Im Labor bedeutet idle eine Ersatzaktion (Warten oder Drehen) ohne Modell. Es ist kein Maß für die Aktivität des LLM im Live-Betrieb.

## Test für eine verschwundene Brücke

1. Exportiere eine Karte mit `build_flatmap.py` oder die Objektliste mit `build_objekte.py`. Sorge für stabile, eindeutige bm_uuid-Eigenschaften in der Quelldatei. Fehlt die Eigenschaft, erzeugt der Export sie aus dem vollständigen Namen. Eine ungespeicherte Änderung wird nicht in die Quelldatei zurückgeschrieben. Umbenennung ohne gespeicherte UUID kann als Austausch erscheinen.
2. Nutze ein Objekt mit Mittelpunkt innerhalb 12 m. Die Sichtprüfung ist zweidimensional. Sie berücksichtigt höchstens die 80 nächsten Kandidaten innerhalb der Blickrichtung ±60°. Große Objekte über 12 m Radius bleiben draußen. Vorhandensein hinter einer Wand reicht nicht aus.
3. Prüfe per Replay, ob die UUID in objects steht. Lösche oder verschiebe das Objekt, exportiere unter gleichem Kartennamen neu und lade die Welt neu. Leere oder fehlende Sicht darf nicht automatisch als Verschwinden gelten. Nur eine geladene Objektliste plus freie Sicht zum alten Ort können eine Abwesenheit auslösen.
4. Prüfe questions und changes. Die Untersuchung berechnet Annäherung, Drehung oder Sichtprüfung bei jedem Schritt neu. Spätestens nach fünf Versuchen endet sie als ungeklärt. Ein Kommando darf die Untersuchung unterbrechen. Ein früheres Erkundungsziel erzwingt nach einem Neustart keine Bewegung.
5. Alte Objektlisten ohne UUID unterstützen keine verlässliche Identitätsverfolgung nach Verschieben. Ein geometrisch erkannter Objektname ist eine Kartenangabe und keine semantische Bilderkennung.

## Restarbeiten und Grenzen

- Die App zeigt einen Agenten. Ein zweites Wesen kann nicht gestartet werden. Kein automatisch weiterlaufender Dienst nach dem Beenden der App.
- Bewegung folgt weiterhin der kollisionsgeprüften Polylinie. Die Blender-Live-Ansicht unterstützt vorhandene, übergeordnete freie IK-Ziele namens bm_foot_L und bm_foot_R ohne Parent. Optionale Eigenschaft ankle_height in Metern. Noch keine automatische Einrichtung des Worker-Rigs, keine vollwertige Fußhaftung, keine garantierte Bodenanpassung an beliebige Meshes.
- Planer für Ortsänderungen, begrenzte Vorhersagen und numerische Interessen sind erste Ausbaustufen. Kein allgemeiner GOAP-Solver. Gespeicherte Fragen sind strukturierte Datensätze. Ruhe erzeugt keine Träume. Die Biografie gruppiert belegte Ereignisse nach Tagen und Wochen.
- Der Mind Inspector zeigt Zustand und Scores. Kartenoverlay und interaktiver Zeitstrahl fehlen. Alternative Lebensverläufe sind kein Ziel. Die gesamte App und der Modellserver müssen auf dem Mac separat abgenommen werden.
- Weiter testen: Wachstum und Laufzeit von life.sqlite bei Langzeitbetrieb, Sensorfehler an großen Blockern, Abbruch während GPU-Anfrage, Kartenwechsel mit gleichnamigen Welten, echte IK-Ziele. Kein automatisches Löschen der Ereignishistorie.
