# BlenderMind · native Karten und Beobachterdiagnose

Die Mac-App startet ausschließlich den nativen Blender-Spielmodus. Modell auswählen, **Karte öffnen …** drücken und eine vertrauenswürdige .blend auswählen. Für den Start ist kein Schalter erforderlich. Ein bisher verwendetes --native ändert nichts. Es gibt keinen eingebauten Kartenbestand, keine Umwandlung und keine SceneKit-Ansicht mehr. Bestehende Pakete und Profile werden weder gelöscht noch übernommen. Bei alten Paketen gegebenenfalls eine gesicherte Kopie der eigentlichen Quelle mit ihren Abhängigkeiten verwenden.

Unter dem App-Titel, im Spiel links oben und beim Bauen im Kopf der 3D-Ansicht steht die App-Version mit Build, Git-Kurzstand und **TEST** oder **PRODUKTION**. Die Anzeige ist unabhängig von F3. Ein Start über das Blender-Skript ohne Launcher meldet „Direktstart“. Die Anzeige gehört nur zur Bedienoberfläche. Sie wird weder an den Live-Worker weitergereicht noch in die Karte geschrieben.

Die separate Foundation-Entwicklungsumgebung und historische Exportwerkzeuge im Checkout gehören nicht zum Spiel. Das Paket enthält die native Live-Logik, das Modell, Blender und den lokalen Server. [Bau und isolierte Abnahme](MAC_PACKAGING_ACCEPTANCE.md).

## Dichte Karten prüfen

Für die Navigation werden sichtbare Geometrieinstanzen einzeln gezählt und ihre ausgewerteten Koordinaten in Meter umgerechnet. Der Adapter liest Mesh-Daten aus dem Dependency Graph mit dem in Blender enthaltenen NumPy. Er packt Koordinaten und Dreiecksindizes in zwei begrenzte 32-Bit-Puffer mit zusammen höchstens 48 MB. Einzeldaten, temporäre Arrays, Blender, die Beschleunigungsstruktur für Strahltests und das Rendern brauchen zusätzlich Speicher. Es gibt keine Dezimierung, kein automatisches Ausblenden von Details und keine Änderung des Sichtmeshes.

Bei Überschreitung stehen in der Fehlermeldung Objekt und kumulative Anzahl bis zum Abbruch einschließlich des auslösenden Objekts. Eine Instanz zählt auch bei gemeinsamem Mesh erneut. In einer **Kopie** die Unterteilungsstufe im Viewport, Instanzen und überlappende Flächen prüfen. Hohe Werte beim Bodenbudget können auch durch lange, schmale Dreiecke entstehen. Die Schätzung begrenzt die möglichen Treffer anhand der XY-Ausdehnung je Dreieck für Rasterecken und Mittelpunkte mit je bis zu zwei Abfragen. Sie misst keine Zeit. Bei uneindeutigem Boden bleibt die Fläche gesperrt. Die Projektion läuft beim Spielstart synchron.

~~~sh
python3 -B -m unittest -v tests.test_native_blender.NativeTests.test_dense_terrain_live
~~~

Der Test erzeugt eine ebene 8 × 8 m große Karte. Auf der alten Grenze brach der native Einstieg mit 591.361 Punkten und 1.179.648 Dreiecken ab. Im Cloud-Test mit Blender 4.3.2 brauchte dieselbe Karte rund 5,17 s für die Projektion und 20,94 s für den vollständigen Hintergrundlauf einschließlich Bild und synthetischem 0,48-m-Schritt. Das größte Kindprozess-RSS seit Testbeginn lag bei 1.448 MiB (einschließlich Fixture-Erzeugung, kein Summenwert). Für einen eigenen Vergleich den Test separat starten. Die Grenzwerte sind Schutzschranken, keine Leistungszusage für reale Karten oder den Mac.

Der getrennte Test `test_movable_live` definiert auch die Shader-Basisfarbe der Testbox ausdrücklich. Bei aktiven Material-Nodes konnte trotz orangener Viewport-Farbe der Shader grau bleiben. Der Test prüft unverändert vier POV-Bilder, Pixelanzahl und Positionsänderung. Auf dem Ziel-Mac mit der gebündelten Blender-Version wiederholen.

## Bewegliche Gegenstände · erste Version

1. Mit **B** in den Baumodus wechseln und das Ende des Workers abwarten. Im Objektmodus ein kleines, freistehendes Mesh auswählen. Mit **N** die Seitenleiste öffnen. Unter **BlenderMind → BlenderMind · Objekteigenschaften** die Schaltfläche **Beweglich** einschalten. Ein weiterer Klick entfernt die Markierung.
2. Als einfaches Beispiel einen Würfel mit 14 cm Kantenlänge mittig 90 cm vor der Startposition platzieren. Bei Standardstart und flachem Boden auf Höhe 0 liegt sein Mittelpunkt in Metern bei (0, 0,90, 0,07). Kein Skript, kein Name und kein bestimmtes Material erforderlich. Die Markierung ausdrücklich über **Version speichern** in einer eigenen Karte sichern.
3. **BlenderMind · Spielen** startet mit der aktuellen Bearbeitung. Bei ungültiger Geometrie bleibt der Editor offen. Die neu gespeicherte Datei beim nächsten Start separat auswählen. Ein anderer Dateipfad beginnt mit eigenem Profil.
4. **F3** zeigt den Tragezustand und das letzte Ergebnis. **F4** zeigt die Sperrflächen. Lila kann die allgemeine Aktion `interagieren` selbst wählen. Eine ausbleibende Interaktion ist kein Fehler. Es gibt keinen Befehl zum Erzwingen, keine Belohnung, keine Objektliste und keine Information über die Markierung im Modellkontext.

### Zulässige Gegenstände

Die Funktion ist für einfache, geschlossene, undurchsichtige lokale Meshes auf statischen Karten mit ebener Bodenprojektion gedacht. Maximal 16 markierte Gegenstände pro Szene, jeweils mindestens 3 cm Ausdehnung pro Achse, maximal 16 cm hoch, höchstens 22 cm Diagonale in XY, 2.048 Punkte und 12.288 Flächenecken. Die Grenzen beziehen sich auf den transformierten Begrenzungskasten. Keine Eltern oder Kinder, Instanzen, Verknüpfungen, Rigid Bodies, gesperrten Positionen, Modifier, Shape Keys oder Objektanimationen. Platzierung und Unterstützung am Boden werden vor dem Spiel geprüft. Karten ohne Markierungen unterstützen weiterhin das bestehende Terrain.

Die Schaltfläche erzeugt ausschließlich am gewählten Objekt die Eigenschaft `blendermind_movable_v1` mit eigener zufälliger ID. Umbenennen behält sie bei. Nach Duplizieren die Markierung an der Kopie aus- und wieder einschalten. Doppelte oder unbrauchbare IDs sperren den Start. Keine automatische Bearbeitung alter Karten.

### Sicht und Wirkung

Es zählt nur der erste geometrische Treffer eines festen Strahls im unteren mittleren Blickfeld des aktuellen Kamerabildes. Die Bodenposition des Gegenstands muss 0,75–1,12 m entfernt sein, der Strahl höchstens 1,35 m lang. Ein Hindernis, ein anderer erster Treffer, ein veraltetes Bild oder fehlender Platz verhindern die Änderung. Eine geometrische Sichtprüfung kann Shadertransparenz oder tatsächliche Erkennbarkeit bei Dunkelheit nicht beurteilen.

Der Blender-Hauptthread prüft denselben Treffer bei der Ausführung erneut. Bildtoken, Pose, Worker-PID, Revision und Zeitfenster gehören zusammen. Eine Sichtprobe gilt höchstens 55 s, der Auftrag höchstens 3 s bis zur verbleibenden Entscheidungsfrist. Jede Probe ist einmal verwendbar. Pause und Wechsel verwerfen offene Proben. Bei ausbleibender Bestätigung stoppt der Worker, bevor er mit möglicherweise falschen Kollisionen weiterläuft. Die Aktion ist nur als aktueller Zug erlaubt, auch nach einer optionalen Abfrage. Sie ist kein weiterer Werkzeugaufruf und kein automatischer Planzug.

Bei Erfolg bewegt sich das reale Mesh in eine feste Position vor der Figur und bleibt in der eigenen Kamera sichtbar. Genau ein Gegenstand kann mitgehen. Die erneute Interaktion versucht eine Ablage 90 cm vor der aktuellen Position. Beide Übergänge sind diskret und prüfen den Weg mit einem konservativen Kollisionsradius. Es gibt keine Greifanimation, Schwerkraft oder Wurfphysik. Beim Tragen gilt ein Freiraum von 65 cm Radius um Lila einschließlich Drehungen. Dadurch können enge Wege gesperrt sein. Ablage und Aufnahme aktualisieren den Kollisionsindex und verwerfen das Navigationsraster. Nur bestätigte Wirkungen werden als belegte Erlebnisse gespeichert. Fehlversuche berichten keine Änderung und verraten keine verborgenen Eigenschaften.

### Karte und Spielstand

Beim Verlassen des Spiels erhalten die Objekte ihre Editorpositionen zurück. Die bestätigte Kartenkopie enthält die Markierungen und die im Editor gewählten Positionen. Der Laufzeitstand wird mit Lilas Pose atomar in `mind/world.json` im kartenspezifischen Profil gespeichert. Beim nächsten Start gelten Positionen und Tragezustand nur für passende Kennungen und passende Geometrie-, Maßstabs- und Kollisionssignatur. Bei geändertem Layout startet die Objektgruppe an den Editorpositionen. Ein blockierter Standort oder ungültiger passender Spielstand führt zum Abbruch. Eine Versionskopie übernimmt keinen Spielstand. Bei hartem Abbruch gilt der letzte vollständige Checkpoint. Szene, Protokoll und Speicher bilden keine gemeinsame Datenbanktransaktion. Blender-eigene Wiederherstellungsdateien sind keine bestätigten Kartenkopien.

### Reproduzierbarer Test

```sh
python3 -B -m unittest -v tests.test_native_items tests.test_native_bridge tests.test_resident_tools tests.test_native_blender
```

Die Abnahme mit simulierten Entscheidungen prüft unter anderem die Bildposition der farbigen Testbox in vier POV-Aufnahmen, die belegten Ergebnisse, Neustarts, einen erfolglosen Versuch, Verdeckung, Wiederholungen, gesperrte Ablage und die Trennung von Kartenkopie und Laufzeit. Für eine manuelle Probe im isolierten Mac-Testbuild kann nach der [Paketprüfung](MAC_PACKAGING_ACCEPTANCE.md) mit dem dort gesetzten app und work ein neues Beispiel erzeugt werden.

```sh
"$app/Contents/Resources/Blender.app/Contents/MacOS/Blender" -b --factory-startup -Y --python-exit-code 1 -P "$PWD/tests/native_items_fixture.py" -- "$work/Objekte.blend"
```

Die Testdatei muss neu sein. Sie enthält eine markierte Testbox. Nach dem Öffnen B drücken, die Markierung und eine Umbenennung testen und im Objektmodus weiterspielen. Sicht im Fenster, echte Modellwahl und Stabilität des Modellservers separat prüfen.

## F3 und F4 im Spiel

Oben rechts **F3 Diagnose** anklicken oder F3 drücken. F4 schaltet innerhalb der Diagnose die Geometrie hinzu. Auf Mac-Tastaturen ggf. Fn dazunehmen. Beide Anzeigen beginnen ausgeschaltet. Beim Schreiben verarbeitet der Chat die Eingaben. B oder Esc beendet außerhalb der Eingabe die laufende Revision. Nach Rückkehr ins Spiel sind beide Anzeigen wieder aus.

| Anzeige | Bedeutung |
|---|---|
| Grün | Bereits abgespielte Strecke der aktuellen oder zuletzt beendeten Aktion. Die Trennung liegt auf der sichtbaren Pose einschließlich der zeitlichen Glättung. |
| Gelb | Noch ausstehende, vom Controller akzeptierte Abschnitte dieses Schritts. ◆ bezeichnet das Schrittende, ◎ den tatsächlichen Zielwunsch, falls vorhanden und auf gemessenem Boden projizierbar. Ein entferntes Ziel ist keine Zusage eines vollständigen Wegs. |
| Quelle | Modell, Modellabsicht mit lokaler Umsetzung, Plan, Kommando, Autopilot oder lokale Prüfung. Bei Modellfehlern ist das Ersatzwarten markiert. Die Anzeige deutet keine Motive. |
| Rot | Geprüfte Begrenzung des aktuellen Schritts und letzter abgeschlossener blockierter Versuch mit Schritt und Endpose. F4 zeigt zusätzlich bis zu 32 nahe Sperrrechtecke, auf ±8 m beschnitten und auf die aktuelle Fußhöhe projiziert. Die Auswahl wird maximal zweimal pro Sekunde erneuert. |
| Blau | Blickrichtung. Mit F4 zusätzlich höchstens 15 tatsächlich gemessene Trefferstrahlen aus der passenden Augenanfrage bei passender Pose. Die Strahlen zeigen geometrische Stichproben vor Gruppierung, keine Objekterkennung und kein Wissen des Modells. Ohne Werkzeugmessung entfallen sie. |
| Status | Revisionskürzel, konfigurierte Modellkennung, letzter Healthcheck oder Testbetrieb, Entscheidungsstatus, mittlere Timerfrequenz und letzte Bildzeit. Die Timerfrequenz entspricht nicht der Renderbildrate. |

Die Linien sind eine Bildschirmeinblendung ohne Tiefentest. Sie können auch hinter Wänden erscheinen. Bei reiner Richtung gibt es nur den tatsächlich berechneten Schritt. Warten, reines Drehen und Nullbewegung erzeugen keine Strecke. Bei mehr als 64 Segmenten entfällt die Linie vollständig. Pause friert die Aufteilung ein, Abbruch verwirft das Ziel. Live gibt nur begrenzte Diagnosedaten im aktuellen live.json an die Ansicht. Die Ansicht prüft Revision und Worker-PID. Trefferkoordinaten bleiben im Blender-Prozess. Die Schalter verändern weder die Anfrage an Live noch die Szene. Während der Offscreen-Aufnahme ist der HUD-Callback gesperrt.

### Funktionsprüfung

1. Im Testprofil eine synthetische Karte starten. Ohne Taste darf kein Pfad erscheinen. Während der Eingabe müssen F3 und F4 den Modus unverändert lassen. Chat mit Esc abbrechen.
2. Bei einer freiwilligen Bewegung F3 aktivieren, den gelben und grünen Abschnitt an der Figur prüfen, pausieren und fortsetzen. Fehlt eine Bewegung, keinen Erfolg für diesen Fall vermerken. F4 mit und ohne Geometrietreffer überprüfen.
3. Während eines Wegs B drücken, den Worker abwarten, ein Hindernis verschieben und wieder spielen. Neuer Revisionscode, keine alte Linie. Bei belegtem Standort muss der Editor offen bleiben. Eine bestätigte Kartenkopie erneut öffnen und auf zusätzliche Objekte prüfen.
4. Ein identisches statisches Bild mit Diagnose aus und an im interaktiven Renderer vergleichen. Im privaten Testlauf Modellanfrage, Welt, Speicher und Kartenkopie auf Diagnosedaten kontrollieren. Timerabstände und GPU-Zeit getrennt messen.

## Historischer Ausgangspunkt vor dem Umbau (d3dd945)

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
5. **App.** Eigene Auswahl direkt für .blend ohne Aufruf des Konverters. Bestehende Ressourcen und Modellpfade verwenden. Kein gleichzeitiger Start von Legacy und nativem Controller auf demselben Profil. Kein stiller Fallback bei Fehlern. Bestehende Modelle und Profile nicht migrieren oder löschen.
6. **Messungen vor Freigabe.** Zeit pro Timer, Geometrieaufbau und Bild getrennt erfassen. Ziel: 95 % der Bedienzyklen unter 50 ms außerhalb von Lade-, Shader- und Editphasen. Unter künstlich langsamem Server weiter tippen, pausieren, bearbeiten und schließen. 20 Wechsel mit Pause in Bewegung und verspäteter Entscheidung, 2 Neustarts und Wechsel A/B/A. Keine Antwort der alten Revision, keine zusätzliche Welt, keine falsche Wegekante, keine Orphan-Prozesse. Bildvergleich mit Blender-Referenz bei gleicher Perspektive und Farbverwaltung, Material, Beleuchtung, verdeckten und verknüpften Objekten. Modifier anwenden, verschieben, Undo, ungültigen Boden und sichere Wiederaufnahme testen. Gespeicherte Kopie erneut ohne Runtime öffnen. Auf Mac Eingabefokus, Vollbild, Retina, Esc, Dateidialog, externe Abhängigkeiten und Swift-Start prüfen. Abschließend kontrollierter Qwen3.5-4B-Vergleich mit und ohne Tools, gleiche Szene und isolierte Profile, keine vorgeschriebene Toolwahl. Der bekannte SIGSEGV des Bundle-Servers bei echten Live-Bildern bleibt ein separater Releaseblocker.

## Risiken

GPU-Readback und Shaderkompilierung können den UI-Thread belasten. Rendered View und finale Renderausgabe können sich unterscheiden. Wechsel von Blender-Version, deaktivierte Treiber und fehlende Bibliotheken können die Szene verändern. Der Renderer braucht eine gültige Grafikoberfläche. Keine automatischen Downloads. Vor einem produktiven Wechsel sind realer Mac-Test, Profilstrategie, Abbruch unter Last, Wiederherstellung bei Prozessabsturz und Speicherverbrauch größerer Karten zu prüfen.

## Umgesetzte Vorschau v1

**Erprobungsstand.** Eine statische, ebene, selbst erstellte Testkarte verwenden. Der native Pfad braucht Blender und dessen ausführbaren Python-Interpreter sowie einen lokalen Vision-Server. Er erzeugt kein USDZ, GLTF, world.blend oder live.blend. Das dateibasierte city.json enthält nur physikalische Daten und die Revisionskennung. Es entsteht kein zweites visuelles Modell. Die im Quellbestand bereits enthaltenen Szenen werden nicht zusammengeführt. Nur die aktive Szene und der aktive View Layer sind für das Spiel maßgeblich.

### Start und Steuerung

Die App mit `open -n "/Pfad/BlenderMind.app"` starten. Ohne lokales Modellpaar bleibt der Start gesperrt. Fehlende Programme und Startfehler werden im Launcher angezeigt. Der Launcher bleibt geöffnet, während Blender läuft.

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

Das HUD zeigt Bedürfnisse, letzte Dialogzeilen, Gedanken und die aktuelle Äußerung. Die Beobachterkamera fliegt frei und sieht die dreidimensionale Lila-Figur. Beim Tippen ist die Maussteuerung aus. Esc verwirft zuerst die Eingabe. Außerhalb der Eingabe führen B und Esc in den Baumodus. Fokusverlust setzt die Bewegungstasten und den Mausblick zurück. Vollbild ist Blenders maximierter Editor ohne Panels, kein erzwungener macOS-Space. Nur ein Fenster, keine laufende Timeline, keine lokale oder viergeteilte Ansicht. Während **Wechsel** warten. Laufende HTTP-Anfragen können bis zum Timeout nachlaufen. Die Eingabe bleibt im modalen Operator und die übliche Bearbeitung wird erst nach Prozessende freigegeben. Während einer Bewegung liest Live Steuerbefehle, Chat wird anschließend verarbeitet. Die Pause behält den Weg nur innerhalb derselben Revision. Abbruch speichert die interpolierte Pose und verbucht weder Ankunft noch einen vollständigen Schritt.

### Figur im nativen Spiel

Der [gemeinsame Modellgenerator](../agent/lila_model.py) baut die vorhandene Lila mit 30 Teilen und 1.728 Dreiecken in einer eigenen Collection. Dieselbe Geometrie verwendet der optionale Figurenexport in `world/build_lila.py`. Das Spiel benötigt diesen Export nicht. Der mitgelieferte Python-Code reicht auch bei älteren Blender-Versionen, die die neuere Figuren-Datei nicht einlesen können. Weder die Vorschau-Bühne noch deren Beleuchtung werden übernommen. Kann der Modellbau nicht abgeschlossen werden, räumt der Adapter seine eigenen Daten auf und kennzeichnet den Rückfall auf die Positionsmarke im HUD.

* Nur die Instanz hängt in der aktiven Szene. Ihre Fußposition, Ausrichtung und Körperneigung kommen aus Live. Es gibt kein zusätzliches Rig und keine neue Aktionslogik. Der Kollisionsradius von 22 cm bleibt unverändert. Flügel, Schnabel oder Schwanz können deshalb nahe an Wänden hineinragen.
* Der Spielmodus erzeugt die Instanz erst nach dem Aufbau der Kollisionsdaten. Der Timer entfernt die Verknüpfung vor jeder Augenaufnahme. Bild und geometrische Sichtproben verwenden dieselbe Höhe von 0,802 m über dem Boden anstelle der bisherigen 1,60 m. Kopfneigung und Vorversatz der Augen werden nicht simuliert. Die Instanz kehrt nach der Abfrage im nächsten Timerzyklus zurück. Ob dieser Wechsel im interaktiven Viewport kurz sichtbar ist, muss am Mac geprüft werden.
* Die Versionskopie und der Neuaufbau der Navigation bleiben gesperrt, solange die Figurendaten existieren. Das gilt auch zwischen Ausblenden und Wiederanzeigen. Beim Verlassen werden ausschließlich die beim Modellbau erfassten Blender-IDs entfernt. Gleichnamige Materialien, Objekte und Collections der Karte bleiben erhalten. Die Schutzprüfung gilt für **Version speichern**. Sie ersetzt keinen Schutz vor unabhängigen Blender-Befehlen, automatischen Wiederherstellungsdateien oder externen Skripten.
* Zum Weiterspielen nach dem Sichern im selben Dokument **BlenderMind · Spielen** wählen. Dadurch bleiben Profil und letzte gültige Pose erhalten. Eine separat geöffnete Kopie nutzt ein neues Profil.

### Kartengrenzen und Daten

* Die Simulation rechnet in Metern. Bei metrischen und imperialen Szenen wird Blenders Längenmaßstab berücksichtigt, ohne eingestellte Einheiten gilt 1 BU = 1 m. +Y ist vorwärts, Z nach oben. Start bei XY = (0, 0) auf der gemessenen Oberfläche oder über ein Empty namens `BM_Spawn` auf Fußhöhe. Bei weit versetzten Karten das Empty auf eine freie Stelle setzen. Die Szene wird weder neu zentriert noch skaliert.
* Bis 100 m Ausdehnung beträgt die Zellbreite 25 cm, darüber 50 cm. Obergrenze nach Ausrichtung am Raster sind 420 Zellen je Achse, also bis etwa 210 m. Der Adapter begrenzt außerdem ausgewertete Geometrie auf 20.000 Instanzen, 2.000.000 Punkte und 2.000.000 Dreiecke. Die Bodenprüfung begrenzt die konservativ geschätzten möglichen Strahltests auf zwölf Millionen. Für die Projektion steiler Flächen gelten höchstens drei Millionen Zellbesuche. Maximal 30.000 zusammengefasste Sperrrechtecke und ein zusätzlich begrenzter Index verhindern unkontrolliertes Wachstum. Grenzen gelten nach Auswertung der Modifier. Die Kosten der Blender-Auswertung selbst bleiben vom Asset abhängig.
* Der Adapter misst eine tragende Oberfläche je XY-Position (2,5D). Stützpunkte sind Zellenecken und Mitte. Die Flächennormale muss mindestens 0,9 nach oben zeigen. Abweichungen der Mitte um mehr als 35 mm von der interpolierten Höhe, ungestützte Proben und erkannte übereinanderliegende Böden sperren eine Zelle. Die Höhe wird zwischen den vier Eckwerten interpoliert. Verdeckte Vertiefungen, schmale Spalten zwischen Messpunkten, Brücken, Innenräume unter Dächern, Treppen und dynamische Geometrie sind damit nicht zuverlässig abgedeckt. Achsenparallele Sperrrechtecke können schräge oder schmale Durchgänge sperren. Falsch ausgerichtete Bodennormalen in der Testkopie korrigieren. Keine automatische Reparatur an der Quelle.
* Neue Spielstände enthalten Metermaßstab und Bodenhöhe. Bei geändertem Maßstab oder mehr als 15 cm Höhenversatz am gespeicherten Punkt bleibt der Editor offen. Für absichtlich umskalierte Karten eine neue Version unter eigenem Pfad öffnen. Frühere native Spielstände ohne Maßstab werden als 1 BU = 1 m gelesen. Ohne alte Höhenangabe ist nur die heutige Begehbarkeit prüfbar.
* Native Live-Bilder kommen im Fenster aus GPUOffScreen. Headless verwendet nur der Test eine vorübergehende Kamera und entfernt sie nach dem Bild. Die Sichtabfrage liefert höchstens acht anonyme Oberflächen aus 15 geometrischen Ersttreffern bis 12 m, keine Blender-Namen, Materialien oder versteckten Eigenschaften. Das belegt Strahlentreffer, keine pixelgenaue Erkennbarkeit bei Transparenz, Dunkelheit oder Render-/Viewport-Unterschieden. Die übrigen Abfragen, Chat und Entscheidungen bleiben bei Live. Der Modellkontext erhält keine Änderungslisten. Wege sind historische Erfahrungen, keine Garantie nach Umbau.
* Der Launcher verwendet `Application Support/BlenderMind/native-v1` unter dem jeweiligen Support-Verzeichnis des Kontos bzw. das bestehende isolierte Testbundle. Bei der CLI bestimmt `--root` das Stammverzeichnis. Darunter liegen `maps/<SHA256 des aufgelösten Quellpfads>/mind` und die getrennten Revisionsverzeichnisse. `--test-ticks` verwendet stattdessen `test/`. Kein automatischer Import der bisherigen Persönlichkeit. Ein neuer Pfad beginnt ein eigenes Profil. Ersetzen einer Datei unter demselben Pfad behält das zugehörige Profil. Deshalb andere Karten unter eigenem Pfad öffnen. Ein Prozess-Lock verhindert doppelte Belegung desselben Profils im selben Stamm. Revisionsdaten, Bilder und Chatlogs können privat sein und wachsen auf der Platte. Keine automatische Löschung.
* Die Quelle wird als unbenanntes Dokument mit deaktivierter Skriptausführung geöffnet. Übliche relative Bild-, Bibliotheks-, Ton-, Font-, Video- und Cachepfade werden soweit möglich an der Quelle aufgelöst. Vor Spielbeginn und Versionsexport werden benutzte externe Pfade auf vorhandene Dateien und häufige fehlende Blender-IDs geprüft. Bei Fehlern den angezeigten Dateinamen im Editor neu verknüpfen. Gepackte Daten bleiben eingebettet. Einfache relative Pfade werden absolut, die Kopie ist dadurch nicht automatisch portabel. Keine vollständige Prüfung verschachtelter Links, Filmsequenzen, UDIM-Varianten, eigener Nodes, Simulationen oder Treiber. Nur vertrauenswürdige Karten öffnen. Kein automatischer externer Reload. Blender-Befehle zum manuellen Überschreiben, externen Bearbeiten oder Backen bleiben in Nutzerhand. Keine Originale als Testdateien verwenden.
* Die bestätigte Versionskopie nutzt eine neue Datei mit Zufallssuffix und einen exklusiven Hardlink. Ein schreibgeschützter Ordner oder fehlende Hardlink-Unterstützung verhindert die Veröffentlichung. Das laufende Dokument bleibt unbenannt und dem bisherigen Profil zugeordnet. Gewünschte Änderungen vor dem Schließen sichern. Für Reload oder Kartenwechsel Live beenden, Blender schließen, dann Datei erneut auswählen. Ohne Sicherung gehen Änderungen verloren. Nach zurückgenommenen Änderungen kann die gespeicherte Pose blockiert sein. Dann im Editor den Boden oder das Hindernis korrigieren. Keine automatische Versetzung.

### Nachweis und offene Freigaben

```sh
python3 -B -m unittest -v tests.test_native_debug tests.test_native_bridge tests.test_native_terrain tests.test_native_blender
```

Der verspätete lokale HTTP-Mock wird erst nach einem passenden Bild freigegeben. Beim Wechsel wird seine Antwort weder als Schritt noch als Dialog übernommen. Blender 4.3.2 hat den neuen Einstieg mit echter Renderausgabe und synthetischer Entscheidung ausgeführt. Ein 0,4-s-Schritt endete bei y=0,48 m. Ein einzelner Cloud-Smoke maß 9,22 ms Projektion und etwa 6,6 s für das erste Headless-Bild einschließlich Initialisierung. Diese Werte sagen nichts über die interaktive Bildrate aus. Geprüft wurden außerdem Operatorregistrierung, simulierte Tasten, Pause in Bewegung, Abbruch, Revisionswechsel, gesperrter Standort, bearbeitete Wand, Modifier, Licht, Material, Sichtbarkeit, Kopie und Reload, unveränderte Quellbytes, Profilsperre und Trennung. Die früheren Swift-Dateien vor Entfernen von SceneKit bestanden die isolierte macOS-Typprüfung für arm64, macOS 14 und Swift-Sprachmodus 5.

Der Figurentest rendert die synthetische Szene mit und ohne Instanz aus einer Beobachterkamera. Er verlangt einen sichtbaren Unterschied sowie pixelgleiche Ich-Bilder bei abgetrennter und vollständig entfernter Figur. Er vergleicht Sichttreffer und Kollisionen, simuliert einen Fehler nach Teilaufbau und öffnet eine bestätigte Kopie mit absichtlich gleichnamigen Kartendaten erneut. Das ist ein Headless-Rendervergleich. Der Test prüft keine GPUOffScreen-Ausgabe im interaktiven Fenster.

**Noch offen** sind die interaktive GPU-Ausgabe einschließlich möglicher leerer erster Frames, Material- und Farbvergleich, UI-Fokus, tatsächliche Latenz, Undo, lange Wechselserien, Asset-Sonderfälle, der Start aus dem gebauten App-Bundle und die Modellabnahme. In der Cloud kam keine interaktive X-Anzeige zustande. Auf dem Mac wurde kein Fenster gestartet. Im Spiel schreibt der reguläre Wechsel `viewport.json` mit Projektionszeit, letzter POV-Zeit und p95 der letzten maximal 300 Timerabstände. Diese Werte und den Bildvergleich vor Freigabe des neuen Launchers auf dem Mac prüfen. Der frühere Serverabsturz und reale freiwillige Werkzeugwahl sind durch FakeBrain oder HTTP-Mocks nicht geprüft.

## Kartenkompatibilität · zweite Ausbaustufe

Ausgangspunkt ist bf52d23. Der Adapter dieser Basis arbeitete mit einer 25-cm-Ebene und einer globalen Höhe. Beim Nachstellen scheiterten 200-m-Karten und ein um 0,1 rad geneigter Boden sperrte seinen gesamten Umriss. Eine abweichende Blender-Längenskala veränderte Schrittweite und Sichtdistanz. Kamera, Figur, Beobachter und Navigation müssen dieselbe Umrechnung verwenden.

### Abnahme vor der Veröffentlichung

1. Eine synthetische Karte mit 200 m Kantenlänge und negativen Koordinaten muss mit begrenztem Raster starten. Projektionszeit, Datenmenge und Sperrflächen messen. Übergröße und übermäßige Indexarbeit explizit abweisen.
2. Auf einer einfachen Steigung müssen Fußpunkt, Kamera, Sicht und Bewegung zusammenpassen. Abgründe, steile Wände, fehlender Boden und mehrdeutige übereinanderliegende Laufebenen dürfen keinen freien Pfad ergeben. Keine stillen Versetzungen beim Wiederaufnehmen.
3. Dasselbe metrische Ergebnis mit abweichenden Blender-Einheiten, Transformationshierarchie, Instanzen und Modifier prüfen. Fehlende externe Ressourcen kenntlich machen. Original- und Asset-Hashes vor und nach der Versionierung vergleichen.
4. Live-Einstieg, Pause, Wiedereinstieg, verspätete Antwort, getrennte Profile, Editor und Sichtisolation mit den bestehenden Tests absichern. UI und reale Hardware getrennt von Hintergrundtests bewerten.

### Nachweise und noch nötige Mac-Abnahme

| Bereich | Reproduzierbarer Nachweis |
|---|---|
| Große Karte | `test_scaled_terrain_live` startet über `agent/native.py` mit echter Blender-Ausgabe, synthetischer Entscheidung und einer 200 × 200 m großen 10-%-Steigung. Testposition (−10, −10, −60) m, 1 BU = 1 cm. Nach 0,48 m in +Y ergibt sich −59,952 m Höhe. |
| Grenzfälle | Dasselbe Fixture prüft Ablehnung von 220 m, überlappende Ebenen, falsche Startmarkenhöhe, Lücke, dünne Wand, verborgenes Hindernis und steile Fläche. `test_native_terrain` prüft Höhen unter −50 m, Fragmentierung, Rundungen und den Weg von der realen Pose bis zum ersten Rasterpunkt. |
| Ressourcen | `test_linked_assets_and_version` verwendet eine externe Bibliothek mit skalierter Collection-Instanz und eine relative PNG-Textur. Hashvergleich nach Reload, abgewiesene Versionierung bei absichtlich fehlender Textur oder Bibliothek. |
| Wechsel | `test_in_place_edit_and_version` prüft zusätzlich abgesenkten Boden und Maßstabswechsel bei gespeichertem Standort. Die Tests für verspätete Antworten und Figurenisolation bleiben Teil der Abnahme. |

Ein einzelner Cloud-Durchlauf mit Blender 4.3.2 benötigte rund 1,60 s für die große Projektion und 7,54 s für das erste Hintergrundbild. Das Raster umfasste 400 × 400 Zellen. Die numerische Projektion der Testkarte benötigte rund 1,29 MB als JSON. Die Zahlen gelten für diese einfache Geometrie. Die Geometrieprüfung läuft synchron beim Eintritt ins Spiel, auch nach Änderungen.

Für eine echte Karte zuerst Quelle, Bibliotheken und externe Dateien getrennt sichern und in einem neuen Arbeitsverzeichnis dieselbe relative Struktur herstellen. Vorher Größe und Hash prüfen. Absolute Verweise und externe Caches vor dem Bearbeiten in der Kopie prüfen. Mit isolierter Test-App und neuem Profil öffnen. Auf dem Mac Material und Verdeckung, Höhenübergänge, Abstand der Figur zum Boden, Eingabefokus und Timerwerte prüfen. Beim Umbau während einer Bewegung darf die alte Entscheidung nach Rückkehr nicht ausgeführt werden. Erst nach Abschluss der Wechseltests eine separate Version sichern und mit der Ausgangssicherung vergleichen. Keine alten Profile löschen oder automatisch übernehmen.
