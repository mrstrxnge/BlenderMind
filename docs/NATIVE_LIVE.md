# Native Karten und eine laufende Szene · Entwurf 1

Basis d3dd945. Ziel ist ein optionaler Blender-Spielmodus mit direktem Wechsel in die Bearbeitung. Der bisherige Modus bleibt bis zur Abnahme verfügbar. Der Plan ist keine Freigabe.

## Ist-Zustand

* ContentView.library und Engine wählen Kartenpakete. Engine.rebuildStaleMaps und rebuildAndReloadMap verwenden build_flatmap.py. Die Bearbeitung der Quelle und die laufende Darstellung erfolgen getrennt. USDZ und city.json speisen GameScene. Lila läuft in Blender im Hintergrund auf world.blend. Ein weiteres Blender-Fenster kann eine Liveansicht zeigen. Geänderte Materialien, Sichtbarkeit und Geometrie können zwischen diesen Kopien auseinanderlaufen.
* agent/live.py ist die laufende Simulation. Sie importiert worlddata mit statischen Modulwerten, benutzt act, Playback, Pilot, ChatGate, die Modellwarteschlange, freiwillige Tools, Notizen, Wege, Journal und MindStore. Sie liest CONTROL und observer.json, schreibt live.json und Logs. scene.py setzt benannte Figuren und Kamera voraus. observe.render_pov verändert Rendereinstellungen. Live.main hat eine blockierende Schleife, Healthchecks, Dateioperationen, Schlafzeiten und Abschlussinferenz. Diese Schleife direkt im Blender-Timer würde die Oberfläche blockieren.
* Foundation kann Quellen öffnen, hat aber einen anderen Controller. Ein Wechsel zu dessen Entscheidungen würde das Verhalten ändern. Ein Produktionsprofil darf nie als Testfixture dienen. Playback.start berechnet das logische Ziel vor der Animation. Stop muss die tatsächlich erreichte Pose sichern.

## Soll und Verträge

Ein interaktiver Blender-Prozess besitzt die einzige aktive Szene und den Dependency Graph. Zwei Blickrichtungen sehen dieselbe Szene. Geometrie, Welt, Licht, Material, Sichtbarkeit, Instanzen und Transformationshierarchie stammen aus der gewählten .blend. Keine visuelle Konvertierung und kein zweiter Renderer-Prozess. Keine pauschale Lichtkorrektur, kein Einblenden verborgener Objekte. Autoausführung bleibt gesperrt. Nur selbst vertrauenswürdige Dateien öffnen, Blender ist keine Sandbox.

Der Blender-Hauptthread verarbeitet Eingaben und kleine Timer-Schritte. Der separate Python-Worker besitzt genau eine Live-Schleife, ohne bpy und ohne weitere Szene. Er übernimmt Modell, Chat, Körper, Entscheidungen, Werkzeuge und Speicher. Bilder kommen über versionierte, atomare Anfragen aus dem Blender-Viewport. Zeitüberschreitung und fehlende Bilder müssen die betroffene Entscheidung verhindern. Keine UI-Texte, Bearbeitungsnachrichten oder Objektlisten als Lila-Wissen. Keine neuen Befehle oder Objektinteraktionen. Ein fehlender sicherer Objektnachweis liefert keine Treffer.

Der erste Navigationsadapter unterstützt eine begrenzte begehbare Ebene in Metern. Eine explizite Startmarke oder der Ursprung gibt die Bodenhöhe vor. Aus ausgewerteter sichtbarer Geometrie entstehen pro Revision ausschließlich numerische Boden- und Sperrdaten. Die Szene selbst bleibt die visuelle Quelle. Grenzen bei Treppen, schrägen Flächen, mehreren Geschossen, dünnen Wänden, dynamischen Meshes und großen Welten benennen. Bei ungültigem Boden oder blockierter gespeicherter Pose keine Versetzung. Große Arbeit beim Start und bei Revisionen vermessen und begrenzen.

## Phasen und Abnahme

1. **Verträge und Isolation.** Frisches Laufverzeichnis, getrenntes natives Profil pro Welt, eindeutige Revisionen, nur lokale Modellverbindung. Pfade und Versionen vor Start prüfen. Originalhash vor und nach Öffnen, Edit und Speichern gleich. Relative Abhängigkeiten gegen die Quellposition prüfen. Keine aktiven Nutzerprozesse übernehmen.
2. **Eine Szene, reale Live-Logik.** Native Quelle ohne gespeicherten Zielpfad laden. Hauptthread erzeugt die fachlichen Ableitungen und liefert die Ich-Perspektive. Keine Kamera oder Figur in den Kartenbestand speichern. Erst nach validierter Revision den Live-Worker starten. Abnahme mit synthetischer Szene, Licht, Material, verdeckten Objekten, Modifier, verschobener Wand, PNG und FakeBrain über den echten Einstieg. Keine Aussagen über echte Modellpräferenzen ableiten.
3. **Sicherer Wechsel.** Spiel → Stoppanforderung → bestätigtes Ende des alten Workers → Baumodus. Keine Geometrieänderung vor der Bestätigung. Ein noch laufender HTTP-Aufruf darf auslaufen, sein Ergebnis nicht als neue Aktion übernehmen. Kein alter Pfad, Plan oder Frame in der nächsten Revision. Beim Rückweg Objektmodus prüfen, neu auswerten, Pose validieren und denselben Profilpfad verwenden. Fehler halten die Bearbeitung offen. Eine Pause im Spiel darf die laufende Bewegung nur in unveränderter Geometrie fortsetzen. Ein Kartenwechsel erfolgt zunächst über vollständiges Beenden und eine frische Sitzung.
4. **Viewport und Bedienung.** Vollbild mit eigenem HUD für Chat, Gedanken, Bedürfnisse, Status, Pause, Fortsetzen, Beobachter und Maus. Der Baumodus gibt die reguläre Bedienung zurück. Die Rückkehr darf nicht von einer erhaltenen Auswahl oder einem fragilen Objektnamen abhängen. Spielanzeige und Debug-Ausgaben gehören nicht ins POV. Nur explizites Speichern einer neuen nativen Version nach Bestätigung. Kein automatisches Zurückschreiben. Blender-eigene manuelle Befehle im Editor sind außerhalb der Kontrolle des Modus.
5. **App und Rückfall.** Eigene Auswahl direkt für .blend ohne Aufruf des Konverters. Bestehende Ressourcen und Modellpfade verwenden. Kein gleichzeitiger Start von Legacy und nativem Controller auf demselben Profil. Kein stiller Fallback bei Fehlern. Bestehende Modelle und Profile nicht migrieren oder löschen.
6. **Messungen vor Freigabe.** Zeit pro Timer, Geometrieaufbau und Bild getrennt erfassen. Ziel: 95 % der Bedienzyklen unter 50 ms außerhalb von Lade-, Shader- und Editphasen. Unter künstlich langsamem Server weiter tippen, pausieren, bearbeiten und schließen. 20 Wechsel mit Pause in Bewegung und verspäteter Entscheidung, 2 Neustarts und Wechsel A/B/A. Keine Antwort der alten Revision, keine zusätzliche Welt, keine falsche Wegekante, keine Orphan-Prozesse. Bildvergleich mit Blender-Referenz bei gleicher Perspektive und Farbverwaltung, Material, Beleuchtung, verdeckten und verknüpften Objekten. Modifier anwenden, verschieben, Undo, ungültigen Boden und sichere Wiederaufnahme testen. Gespeicherte Kopie erneut ohne Runtime öffnen. Auf Mac Eingabefokus, Vollbild, Retina, Esc, Dateidialog, externe Abhängigkeiten und Swift-Start prüfen. Abschließend kontrollierter Qwen3.5-4B-Vergleich mit und ohne Tools, gleiche Szene und isolierte Profile, keine vorgeschriebene Toolwahl. Der bekannte SIGSEGV des Bundle-Servers bei echten Live-Bildern bleibt ein separater Releaseblocker.

## Risiken

GPU-Readback und Shaderkompilierung können den UI-Thread belasten. Rendered View und finale Renderausgabe können sich unterscheiden. Wechsel von Blender-Version, deaktivierte Treiber und fehlende Bibliotheken können die Szene verändern. Der Renderer braucht eine gültige Grafikoberfläche. Keine automatischen Downloads. Vor einem produktiven Wechsel sind realer Mac-Test, Profilstrategie, Abbruch unter Last, Wiederherstellung bei Prozessabsturz und Speicherverbrauch größerer Karten zu prüfen.

## Umgesetzte Vorschau v1

**Erprobungsstand.** Eine statische, ebene, selbst erstellte Testkarte verwenden. Der native Pfad braucht Blender und dessen ausführbaren Python-Interpreter sowie einen lokalen Vision-Server. Er erzeugt kein USDZ, GLTF, world.blend oder live.blend. Das dateibasierte city.json enthält nur physikalische Daten und die Revisionskennung. Es entsteht kein zweites visuelles Modell. Die im Quellbestand bereits enthaltenen Szenen werden nicht zusammengeführt. Nur die aktive Szene und der aktive View Layer sind für das Spiel maßgeblich.

### Start und Steuerung

In einer aus diesem Stand gebauten Test-App direkt mit `open -n "/Pfad/BlenderMind.app" --args --native` starten. Das überspringt die Legacy-Kartenvorbereitung. Vorhandenes Vision-Modell wählen, dann **Native .blend öffnen**. Der alternative Einstieg **Native .blend · Vorschau** im Kartenmenü ist erst nach der normalen Legacy-Initialisierung verfügbar. Der Build nimmt die neuen Module über `agent/*.py` auf. Der native Launcher verwendet den vorhandenen Serverstart und öffnet Blender als eigenes Fenster. Er installiert nichts. Ohne Modellpaar bleibt der Start gesperrt.

Direkt aus dem Checkout mit einem eigenen, bereits laufenden lokalen Testserver, dessen Port und Alias bekannt sind, beispielsweise so starten.

```sh
state=$(mktemp -d)
BLENDER_USER_RESOURCES="$state/blender" blender --factory-startup -Y --python-exit-code 1 \
  -P "$PWD/agent/native.py" -- --map "/absoluter/Pfad/Test.blend" --root "$state" \
  --server http://127.0.0.1:18083 --model-label test-4b
```

Für den Vergleich ohne Abfragen `--no-resident-tools` und ein neues Testverzeichnis verwenden. Die CLI beendet den separat gestarteten Modellserver nicht. Die App besitzt nur ihren eigenen Server. Blender zuerst kontrolliert verlassen, damit der Launcher den Server freigibt. Bei Serverfehler bleibt das Blender-Dokument für die Sicherung offen.

| Bedienung | Wirkung |
|---|---|
| WASD, Q/E, Linksklick und Maus | Beobachtung frei bewegen, Höhe ändern, Umsehen ein- und ausschalten |
| Enter, Text, Enter oder Esc | Chat senden oder Eingabe verwerfen |
| Leertaste | Lauf pausieren oder fortsetzen |
| B oder Esc außerhalb der Eingabe | Wechsel zur Bearbeitung anfordern, ausstehende Entscheidung verwerfen, Ende des Workers abwarten |
| X | Live regulär mit Abschlussverarbeitung stoppen und zum Editor zurückkehren |
| BlenderMind · Spielen im 3D-Header | Im Objektmodus die Geometrie neu prüfen und am letzten gültigen Stand fortsetzen |
| Version speichern | Nach Bestätigung neue .blend neben der Quelle anlegen |

Das HUD zeigt Bedarf, letzte Dialogzeilen, Gedanken, aktuelle Äußerung und eine sichtgeprüfte Positionsmarke für Lila. Die Beobachterkamera fliegt frei. Es gibt noch keine animierte 3D-Figur als Teil der Darstellung. Vollbild ist Blenders maximierter Editor ohne Panels, kein erzwungener macOS-Space. Nur ein Fenster, keine laufende Timeline, keine lokale oder viergeteilte Ansicht. Während **Wechsel** warten. Laufende HTTP-Anfragen können bis zum Timeout nachlaufen. Die Eingabe bleibt im modalen Operator und die übliche Bearbeitung wird erst nach Prozessende freigegeben. Während einer Bewegung liest Live Steuerbefehle, Chat wird anschließend verarbeitet. Die Pause behält den Weg nur innerhalb derselben Revision. Abbruch speichert die interpolierte Pose und verbucht weder Ankunft noch einen vollständigen Schritt.

### Kartengrenzen und Daten

* Meter, +Y vorwärts, Z nach oben. Start am Ursprung oder über ein Empty namens `BM_Spawn` auf Fußhöhe. Maximal 100 × 100 m, 500.000 ausgewertete Punkte und 500.000 Polygone, 30.000 Sperrflächen vor Ergänzung der Bodenlücken und ein begrenzter räumlicher Index. Ein 25-cm-Raster prüft tragenden Boden innerhalb etwa 6 cm der Ebene. Konservative achsenparallele Flächenrechtecke können schräge Durchgänge versperren. Kleine Löcher, dynamische Objekte, deformierte oder mehrstöckige Wege sind nicht zuverlässig abgedeckt.
* Native Live-Bilder kommen im Fenster aus GPUOffScreen. Headless verwendet nur der Test eine vorübergehende Kamera und entfernt sie nach dem Bild. Die Sichtabfrage liefert höchstens acht anonyme Oberflächen aus 15 geometrischen Ersttreffern bis 12 m, keine Blender-Namen, Materialien oder versteckten Eigenschaften. Das belegt Strahlentreffer, keine pixelgenaue Erkennbarkeit bei Transparenz, Dunkelheit oder Render-/Viewport-Unterschieden. Die übrigen Abfragen, Chat und Entscheidungen bleiben bei Live. Der Modellkontext erhält keine Änderungslisten. Wege sind historische Erfahrungen, keine Garantie nach Umbau.
* Der Launcher verwendet `Application Support/BlenderMind/native-v1` unter dem jeweiligen Support-Verzeichnis des Kontos bzw. das bestehende isolierte Testbundle. Bei der CLI bestimmt `--root` das Stammverzeichnis. Darunter liegen `maps/<SHA256 des aufgelösten Quellpfads>/mind` und die getrennten Revisionsverzeichnisse. `--test-ticks` verwendet stattdessen `test/`. Kein automatischer Import der bisherigen Persönlichkeit. Ein neuer Pfad beginnt ein eigenes Profil. Ersetzen einer Datei unter demselben Pfad behält das zugehörige Profil. Deshalb andere Karten unter eigenem Pfad öffnen. Ein Prozess-Lock verhindert doppelte Belegung desselben Profils im selben Stamm. Revisionsdaten, Bilder und Chatlogs können privat sein und wachsen auf der Platte. Keine automatische Löschung.
* Die Quelle wird als unbenanntes Dokument mit deaktivierter Skriptausführung geöffnet. Übliche relative Bild-, Bibliotheks-, Ton-, Font-, Video- und Cachepfade werden soweit möglich an der Quelle aufgelöst. Keine Garantie für verschachtelte Links, eigene Nodes, Simulationen, Treiber oder fehlende Abhängigkeiten. Nur vertrauenswürdige Karten öffnen. Kein automatischer externer Reload. Blender-Befehle zum manuellen Überschreiben, externen Bearbeiten oder Backen bleiben in Nutzerhand. Keine Originale als Testdateien verwenden.
* Die bestätigte Versionskopie nutzt eine neue Datei mit Zufallssuffix und einen exklusiven Hardlink. Ein schreibgeschützter Ordner oder fehlende Hardlink-Unterstützung verhindert die Veröffentlichung. Das laufende Dokument bleibt unbenannt und dem bisherigen Profil zugeordnet. Gewünschte Änderungen vor dem Schließen sichern. Für Reload oder Kartenwechsel Live beenden, Blender schließen, dann Datei erneut auswählen. Ohne Sicherung gehen Änderungen verloren. Nach zurückgenommenen Änderungen kann die gespeicherte Pose blockiert sein. Dann im Editor den Boden oder das Hindernis korrigieren. Keine automatische Versetzung.

### Nachweis und offene Freigaben

```sh
python3 -B -m unittest -v tests.test_native_bridge tests.test_native_blender
```

Der verspätete lokale HTTP-Mock wird erst nach einem passenden Bild freigegeben. Beim Wechsel wird seine Antwort weder als Schritt noch als Dialog übernommen. Blender 4.3.2 hat den neuen Einstieg mit echter Renderausgabe und synthetischer Entscheidung ausgeführt. Ein 0,4-s-Schritt endete bei y=0,48 m. Ein einzelner Cloud-Smoke maß 9,22 ms Projektion und etwa 6,6 s für das erste Headless-Bild einschließlich Initialisierung. Diese Werte sagen nichts über die interaktive Bildrate aus. Geprüft wurden außerdem Operatorregistrierung, simulierte Tasten, Pause in Bewegung, Abbruch, Revisionswechsel, gesperrter Standort, bearbeitete Wand, Modifier, Licht, Material, Sichtbarkeit, Kopie und Reload, unveränderte Quellbytes, Profilsperre und Trennung. Die Swift-Dateien bestanden die isolierte macOS-Typprüfung für arm64, macOS 14 und Swift-Sprachmodus 5.

**Noch offen** sind die interaktive GPU-Ausgabe einschließlich möglicher leerer erster Frames, Material- und Farbvergleich, UI-Fokus, tatsächliche Latenz, Undo, lange Wechselserien, Asset-Sonderfälle, der Start aus dem gebauten App-Bundle und die Modellabnahme. In der Cloud kam keine interaktive X-Anzeige zustande. Auf dem Mac wurde kein Fenster gestartet. Im Spiel schreibt der reguläre Wechsel `viewport.json` mit Projektionszeit, letzter POV-Zeit und p95 der letzten maximal 300 Timerabstände. Diese Werte und den Bildvergleich vor Ablösung des bisherigen Modus auf dem Mac prüfen. Der frühere Serverabsturz und reale freiwillige Werkzeugwahl sind durch FakeBrain oder HTTP-Mocks nicht geprüft.
