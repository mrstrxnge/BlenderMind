# Ein autonomer Agent in Unity · Handoff für Alpha 0.0.1

**Produktauftrag und technische Spezifikation für einen Neubeginn**

Dokumentstand 2 · Historischer Bezug [BlenderMind bis 517e6ef][basis] · Zielplattform der ersten Experimente ist der lokale Desktop.

> **Entwurf für ein neues Projekt.** Dieses Dokument spezifiziert Alpha 0.0.1. Es liefert keine Unity-Implementierung und keine Ergebnisse aus Unity-Tests. Alle Messergebnisse unten stammen aus dem Vorgänger. Alle Vertragsbeispiele sind neu entworfen und synthetisch.

## 1. Was wir herausfinden wollen

Ein Mensch öffnet eine einfache Szene. Auf einem niedrigen Tisch steht ein kleiner Gegenstand. Aus der eigenen Perspektive kann der Agent hinsehen, vorbeigehen, innehalten, etwas sagen oder versuchen, mit dem Gegenstand zu interagieren. Was ist danach tatsächlich anders? Was davon war wahrnehmbar? Welche Erfahrung bleibt für einen späteren Versuch unter veränderten Bedingungen?

**Die erste Alpha ist eine Experimentier- und Lernplattform.** Sie soll zeigen, ob aus einer eigenen Perspektive, nachvollziehbaren körperlichen Folgen und wieder zugänglicher Erfahrung ein zusammenhängendes Verhalten entsteht. Ein vorgeführtes Aufheben beweist nur die Mechanik. Auch ein Abend ohne Aufheben kann ein gültiger Versuch sein. Wir wollen erklären können, welche Gelegenheit bestand, was das Modell wählte, was der Körper tat und was davon belegt ist.

Daraus folgen drei Entscheidungen für den ersten Bauabschnitt.

1. **Eine Welt in Unity.** Menschen bauen im Unity Editor. Agent und Beobachter teilen dieselbe laufende Szene mit getrennten Kameras. In der ersten Spielversion gibt es keinen zweiten Karteneditor.
2. **Kontinuität ohne vorgegebene Identität.** Das Profil beginnt ohne Namen, Geschlechtsvorgabe, Charakterbeschreibung oder erfundene Vergangenheit. Ein stabiler technischer Schlüssel hält bestätigte Erfahrungen über Modellwechsel hinweg zusammen. Eine eigene Selbstbezeichnung ist freiwillig und kann dauerhaft ausbleiben.
3. **Ein kleiner, überprüfbarer Versuch.** Erst Raum, Körper, Bild, Gegenstand, Pause und Neustart. Danach echte freie Entscheidungen mit einem lokalen Vision-Modell. Langzeitbetrieb, Raspberry Pi, mehrere Welten und selbst geschriebene Fertigkeiten müssen ihren Nutzen später belegen.

**Lesepfade.** Die [Chronologie](#geschichte) erklärt, wie die Anforderungen entstanden sind. Für Produkt und Weltbau genügen zunächst [Entscheidungen](#entscheidungen), [Bauen](#bauen) und [erster Versuch](#versuch). Für die Implementierung mit [Zuständigkeiten](#grenzen), [Protokoll](#protokoll) und [Speicherung](#speicher) beginnen. Für die Abnahme direkt zur [Testmatrix](#abnahme). Die [Quellen](#quellen) unterscheiden historische Belege und externe technische Grundlagen.

### Begriffe, die nicht vermischt werden dürfen

| Begriff | Bedeutung |
|---|---|
| Agent | Technische Rollenbezeichnung für die simulierte Figur mit Körper, eigener Sicht und Profil. Sie legt weder einen Eigennamen noch ein Geschlecht fest. Keine Behauptung über Bewusstsein. |
| Weltentwurf | Explizit gespeicherte Szene mit ihren Assets, gültigen Ausgangspositionen und Regeln. |
| Weltzustand | Die zur Laufzeit tatsächlich erreichte Pose und die veränderlichen Zustände der Dinge in genau dieser Weltrevision. |
| Beobachtung | Eine Aufnahme mit Messzeit, Pose, Sichtbedingungen und begrenzter Gültigkeit. Ein Modell kann sie falsch deuten. |
| Absicht | Ein selbst gewählter, widerrufbarer Zusammenhang zwischen Entscheidungen. Eine Absicht kann offen bleiben. |
| Operation | Ein einmalig identifizierter Versuch des Körpers. Er kann scheitern, abgebrochen werden oder zunächst ungeklärt bleiben. |
| Evidenz | Ein zuordenbarer Beleg, etwa ein bestätigter Kontakt, ein gemessener Wegabschnitt oder der Eingang einer Nachricht. |
| Episode | Eine aus Belegen gebildete Erinnerung. Deutung, Unsicherheit und Quelle bleiben von Messungen unterscheidbar. |
| Handoff | Hier das Übergabepapier. In der historischen Speichertechnik auch die Verdichtung von Ereignissen für späteren Kontext. |

<a name="geschichte"></a>
## 2. Von den Experimenten zu belastbaren Entscheidungen

Diese Rekonstruktion folgt den Problemstellungen des Projekts. Die erste Zeile fasst ältere Experimente zusammen. Die verlinkten Commits danach bilden die veröffentlichte Entwicklungslinie. Historische Dateien sind **Beweismaterial**. Kein Modul, Prompt, Datenformat oder Testprogramm ist eine Abhängigkeit des neuen Projekts.

| Meilenstein | Was tatsächlich gelernt wurde | Konsequenz für Unity |
|---|---|---|
| [Foundation][foundation], [Live und Entscheidungsquellen][audit], [Selbstbeobachtung][self] | In einem Versuchsaufbau trafen lokale Regeln die Bewegungswahl, im anderen wirkten Modell, Warteschlange, lokaler Planer und Eingriffe zusammen. Eine hohe Schrittzahl kann eine einzige Wahl bedeuten. | Ursprung von Ziel, Auswahl und körperlicher Fortsetzung getrennt ausweisen. Häufigkeit allein begründet keine Vorliebe. |
| [cc39702][cc39702] und [d2af7dd][d2af7dd] | Erste Begegnung, begrenzte freiwillige Abfragen, Beobachtungsfrische und tatsächlich durchlaufene Wege wurden überprüfbar. Ein intern früh gesetztes Wegende konnte bei Stop der sichtbaren Pose vorauslaufen. | Vom real erreichten Körperzustand speichern. Für Wege nur bestätigte Abschnitte akzeptieren. Erinnerungsverfügbarkeit und momentane Begehbarkeit unterscheiden. |
| [4c2777e][4c2777e] und [4e0c23b][4e0c23b] | Eigene Testdomäne, gebündelte Serverauswahl, Abbruch, Prozesszuordnung, konkurrierende Schreiber und unvollständige Antworten waren eigenständige Fehlerquellen. | Isolation und Abbruchsicherheit vor dem ersten Modellversuch einbauen. Ressourcen und veränderliche Daten trennen. |
| [e97bb6e][e97bb6e] und [846a558][846a558] | Ein formal zulässiger HTTP-Aufruf konnte den Modellkontext sprengen. Der zweite Versuch benötigte eine eigene Auswahl ganzer Belege. Wiederholte blockierte Schritte und Echo über mehrere Ausgabekanäle hatten verschiedene Ursachen. | Kontext pro Versuch bilanzieren. Nur mitgesendete Belege quittieren. Ein physisches Hindernis löst eine andere Reaktion aus als ein ähnlicher Satz. |
| [d3dd945][d3dd945] | Der Audit zeigte Risiken bei gemeinsam genutzten Build-Ausgaben, Karten- und Exportfehlern sowie uneinheitlichen Diagnosezählern. | Pro Build eine saubere Ausgabe und eindeutige Version. Fehler müssen den letzten brauchbaren Stand erhalten. |
| [63ee779][63ee779] und [bf52d23][bf52d23] | Eine gemeinsame native Szene ersetzte die doppelte visuelle Darstellung im Versuch. Die Figur musste im Beobachterbild sichtbar bleiben, ohne die eigene Aufnahme oder gespeicherte Karte zu verunreinigen. | Eine Simulationswelt, zwei Ansichten, getrennte Laufzeitobjekte. Beobachtereingriffe per Bildvergleich prüfen. |
| [4b3cbfb][4b3cbfb] und [b32f6f4][b32f6f4] | Maßeinheiten, negative Koordinaten, Steigungen, Instanzen und dünne Wände waren relevant. Die Entfernung des zweiten Spielmodus machte reale Wege und Blockaden besser diagnostizierbar. | Gemeinsame Metrik und eindeutige Weltrevision. Debuganzeigen beobachten ausschließlich die Ausführung. |
| [779a528][779a528] | Markierbare Gegenstände konnten über eine allgemeine Aktion aufgenommen, mitbewegt und abgelegt werden. Eine vorgegebene Testfolge belegte die Folgen in vier POV-Bildern und im Speicher. | Mechanik getrennt vom freiwilligen Gebrauch abnehmen. Die verborgene Eigenschaft gehört in den Inspector. |
| [a450241][a450241], [19ddd86][19ddd86] und [cf6fffc][cf6fffc] | Ununterscheidbare Builds erschwerten die Fehlersuche. Eine Viewportfarbe konnte vom Shader abweichen. Ein globales Geometriebudget blockierte visuell brauchbare Karten. | Sichtbare Herkunft jedes Builds, tatsächliche Renderbilder testen, Renderdetail und Kollisionsaufwand getrennt planen. |
| [517e6ef][517e6ef] | Bereits ein lesender Import konnte Bytecode in signierten Ressourcen erzeugen. Die Regression prüfte den gesamten bereitgestellten Agentordner vor und nach Diagnose und Lauf. | Installationspaket unveränderlich halten. Auch Diagnose, Cache, Modelle und Hilfsprozesse in das Schreibkonzept aufnehmen. |

### Was die Zahlen aussagen

| Beleg im Vorgänger | Beobachtung | Aussagegrenze |
|---|---|---|
| [Labor mit einem Agenten][lab] | 10.000 synthetische Schritte, Median 1,485 ms, p95 5,811 ms. Vollständiges Replay und Replay ab Snapshot stimmten überein. Keine Kollision oder Ankunft außerhalb der geprüften Toleranz. | Deterministischer Laborcontroller in einer kleinen Testwelt. Keine Aussage über Vision, Modellverhalten oder 24 Stunden Betrieb. |
| [Simulierter Live-Langlauf][resident] | Vier Sitzungen mit insgesamt 400 Entscheidungen, 760 simulierten Entscheidungsaufrufen und 360 Abfragen. Pause, Stop, Wiederanlauf und volle Archive wurden geprüft. | Platzhalterbilder und simulierte Inferenz. Der Zähler erfasste nicht alle Hintergrundkanäle. |
| [Kontextregression][slot] und aggregierte frühere Betriebsdiagnose | 11 von 11 Übergaben endeten im Ersatzpfad, 21 von 21 protokollierten Versuchen wurden abgeschnitten. Bei zwei belegten Eingabe-/Ausgabepaaren summierten sich 3.036 + 1.060 und 3.380 + 716 jeweils zu 4.096 Tokens. | Die Zahlen benennen einen konkreten Engpass des damaligen Servers. Keine allgemeine Kontextgröße für künftige Modelle. |
| [Dichter synthetischer Boden][native] | 591.361 Punkte, 1.179.648 Dreiecke. Nach der Überarbeitung etwa 5,17 s Projektion und 20,94 s bis zum abgeschlossenen Hintergrundtest. Größter Kindprozess rund 1.448 MiB RSS einschließlich Fixture-Erzeugung im Messfenster. | Anderer Rechner und anderer Szeneninhalt als beim Mac-Test. Kein direkter Leistungsvergleich. |
| Lokale Mac-Abnahme, aggregiert | Projektion einer realen Szene mit rund 1,37 Mio. Dreiecken in 1,24 s, Startposition gültig. 8/8 native Regressionen bestanden. | Historisches Abnahmeprotokoll ohne Veröffentlichung der Szene. Keine Unity-Messung. |
| Lokaler Modellserver, aggregiert | Nach einem früheren SIGSEGV bei Bildanfragen lieferte ein gesonderter echter Bildrequest HTTP 200 nach etwa 0,24 s. | Erreichbarer Modellpfad für eine Anfrage. Weder dauerhafte Stabilität noch eine freie Qwen-Entscheidung in der laufenden Welt sind damit abgenommen. |

<a name="entscheidungen"></a>
## 3. Entscheidungslog für den Neustart

| Entscheidung | Warum sie gilt | Was wir bewusst zurücklassen |
|---|---|---|
| Neues Projekt mit einem unterstützten Unity-6-LTS-Editor | Die Auswahl beruht auf gewünschtem Editor, Ökosystem und Community. Die konkrete Patchversion samt Paketmatrix wird beim Start verifiziert und fixiert. | Kein paralleler Godot-Zweig, keine allgemeine Behauptung über die Überlegenheit einer Engine. |
| Native Unity-Szene als kreative Quelle | Szene, Inspector und Prefabs erlauben schnelle Varianten mit sofort prüfbaren Folgen. | SceneKit, Blender als Laufzeit, USDZ-/GLTF-Brücken, generierte Zwischenwelten, selbst gebaute Kartenkonverter und Launcher-Ketten. |
| C# besitzt die physische Welt, ein eigenständiger Dienst das innere Leben | Die Welt kann ohne Modell auf Kollisionen reagieren. Der Lebensdienst bleibt ohne Engine testbar. | Kein Import alter Python-Module, keine nachgebaute Verzeichnis-IPC, keine Swift-Prozessverwaltung als Vorgabe. |
| Leeres Ausgangsprofil und überprüfbare Erinnerung | Ein systematischer Neuanfang braucht einen bekannten Ausgangszustand. | Alte Profile, Charaktervorgaben, gelernte Texte, Promptketten, Notizdateien und nicht belegte Erinnerungen. |
| Eine allgemeine Interaktion | Die Welt entscheidet, ob etwas geschieht. Lernen aus den beobachteten Folgen ist eine zu prüfende Hypothese. | Objektlisten im Prompt, verratene Fähigkeiten, Befehle für Aufheben oder Ablegen, Questmarker, Punkte und Motivationsskripte. |
| Kleine lokale Experimente vor Verteilung | Kosten, Qualität und Verhalten werden zusammen beobachtet. | 24/7 als Abnahmepflicht, Pi als Mindesthardware, frühzeitiges Modellrouting und künstliche Quoten für Entscheidungen. |

**Clean-Room-Regel.** Eine neue Arbeitsumgebung beginnt mit diesem Papier, eigenen synthetischen Szenen und leeren Profilen. Anforderungen und Gegenbeispiele dürfen neu als Tests formuliert werden. Historische Dateien, Datenbanktabellen, Prompts, Assets, Gewichte und Implementierungsdetails werden nicht in das Projekt kopiert. Für jedes spätere Asset und Modell Herkunft, Lizenz, Version und Verwendungsrecht gesondert prüfen. Dies ist eine technische Trennregel, kein juristisches Gutachten.

Die öffentlichen Beschreibungen von [Pinos Entscheidungen][facts] und [offenen Vorhaben][pino] aus dem Umfeld von 3eyes dienen als Inspiration für die Trennung von Modellwahl und Weltfolge. Die eigene Alpha übernimmt keine Figurenvorlage, Tätigkeiten, Regeln oder Innentexte des Vorbilds. Selbst ein leerer Profilstart beseitigt die Vorprägung eines Sprachmodells nicht.

<a name="grenzen"></a>
## 4. Zuständigkeiten und Vertrauensgrenzen

Die folgenden Kapitel definieren **neues Soll**. „Muss“ bezeichnet eine überprüfbare Eigenschaft der Alpha. Konkrete Datenfelder und Technikwahlen sind ein erster gemeinsamer Entwurf und benötigen vor ihrer Umsetzung einen Vertragstest.

~~~text
Editor → geprüfte Szene → Unity (Welt, Körper, Sensoren) → Weltjournal
                                  ↓              ↑
                      Bild und Ergebnis      Vorschlag
                                  ↓              ↑
                               lokaler Kanal
                                  ↕
             Lebensjournal ← Lebensdienst ↔ Modelladapter

Beobachter ← separate Kamera und Diagnose aus Unity
Chat → geprüfter Gesprächseingang im Lebensdienst
~~~

| Eigentümer | Darf entscheiden bzw. schreiben | Darf niemals |
|---|---|---|
| Unity-Welt | Collider, Physik, zulässige Effekte, Objektbesitz, tatsächliche Pose, Weltrevision und persistente Weltfolgen | Absichten erfinden, einen ausgebliebenen Effekt als Erfolg melden oder geheime Eigenschaften zum Modell durchreichen |
| Körpercontroller in C# | Einen akzeptierten Bewegungsauftrag ausführen, bei Gefahr bremsen, reale Fortschritte melden | Das Ziel aus Neugier ersetzen, zum Sollpunkt springen oder das Modell pro Frame aufrufen |
| Lebensdienst | Bestätigte Zeitintervalle verbuchen, Körpersignale und Stimmung ableiten, Vorhaben und Evidenz führen, Modellbedarf beurteilen | Verdeckte Weltdaten lesen, Physikerfolg vorwegnehmen oder bei Ausfall eine Ersatzerzählung erzeugen |
| Modelladapter | Einen begrenzten Kontext in das gewählte lokale Modellformat übersetzen, Antworten und Nutzung messen | Welt, Profil oder Dateien selbst verändern, Prozessbefehle ausgeben oder beliebige Werkzeuge ausführen |
| Beobachter und Editor | Kamera bewegen, Chat senden, pausieren, Diagnose betrachten, Entwurf bewusst bearbeiten | Durch die Beobachterkamera die Augenperspektive verändern oder als Modellentscheidung protokolliert werden |

**Empfohlener Zuschnitt.** C#-Komponenten für Welt, Körper, Messung und Beobachter getrennt halten. Editor-Validierung in eine Editor-Assembly legen. Für den Lebensdienst zunächst einen lokalen, separat startbaren Prozess mit reinem Zustandskern und kleinen Adaptern für Speicher, Uhr und Modell vorsehen. Sprache frei wählen, auch eine neue Python-Implementierung wäre möglich. Der Vertrag ist sprachneutral. Kein Unity-Objekt verlässt den Hauptthread. Hintergrundarbeit erhält unveränderliche Datenkopien. Ein Prozessabsturz darf den Editor nicht blockieren.

Der Lebensdienst verwaltet das Profil. Ein Modellwechsel entwertet offene Vorschläge, bewahrt bestätigte Erfahrungen und lässt die technische Profilkennung und eine etwaige Selbstbezeichnung unberührt. Die verwendete Modellkonfiguration bleibt am jeweiligen Vorschlag nachvollziehbar. Pro Datenbereich ist genau ein Schreiber zuständig, pro Körper höchstens eine Steuerverbindung.

<a name="bauen"></a>
## 5. Wie Menschen eine Welt bauen und verändern

### Erster Arbeitsablauf

1. Ein neues Projekt mit der gewählten [Unity-6-LTS-Version][lts] anlegen. Editor-Patch, Renderpipeline, AI Navigation, ProBuilder und Paketauflösung dokumentieren. Die verlinkten 6000.0- und 6000.3-Handbücher sind Prüfgrundlagen. Die tatsächlich gewählten Versionen müssen zusammen funktionieren.
2. Eine [Szene][scene] als `.unity` speichern. Mit einfachen Primitiven oder [ProBuilder][pro] einen Boden, zwei Wände, eine offene Seite und einen niedrigen Tisch modellieren. Ein eigener Außenversuch mit [Terrain][terrain] folgt erst nach der Raumabnahme. Blender bleibt optionales Werkzeug für Einzelassets.
3. Ein [Prefab][prefab] für den Körper und eines für einen kleinen Gegenstand anlegen. Die Ausgangsposition der Figur liegt mit den Füßen auf einem tragfähigen Boden. Prüfen, dass Kapsel, Augen und mögliche Tragposition frei sind. Beobachterkamera und Licht separat anlegen.
4. Im Inspector eine einfache Eigenschaft **Beweglich** an der Gegenstandsinstanz aktivieren. Für den Vergleich dieselbe Instanz in einer getrennten Versuchsvariante fest lassen. Beide haben sinnvolle Collider. Keine Beschriftung, Farbe oder sichtbare Hilfsmarkierung verrät der Figur den Unterschied. Eine Szenenprüfung erklärt ungültige Konfigurationen vor dem Start.
5. In der Scene View prüfen, in der Game View beobachten. Ein frisches Testprofil auswählen. Play starten, Bewegungen und Bilder überprüfen, Pause auslösen, kontrolliert beenden. Danach erst den Tisch umstellen und den Entwurf speichern. Beim nächsten Start die neue Revision validieren.

### Drei getrennte Speicherentscheidungen

| Bedienhandlung | Was dauerhaft werden darf | Was ausgeschlossen bleibt |
|---|---|---|
| Szene im Edit Mode speichern | Vom Menschen gewählte Ausgangsgeometrie, Licht, Materialien, Regeln und stabile Instanzkennungen | Laufende Figur, Chat, private Notizen, getragener Gegenstand als ungewollter Prefab-Override |
| Spielstand sichern | Bestätigte Körperpose, Objektzustände, Spielstandslinie und letzte Weltsequenz und zugehörige Revision | Überschreiben der `.unity`-Quelle oder ihrer Assetdateien |
| Profil sichern | Eigene Episoden, offene Vorhaben, innere Zustände, letzte verarbeitete Weltsequenz | Freigabe aller Objekte, Debugdaten oder Testentscheidungen für ein anderes Profil |

Beim Verlassen des [Play Mode][game] werden Änderungen an laufenden Szenenobjekten normalerweise zurückgesetzt. Das Pausieren allein hat diese Wirkung nicht. Datei- und Asset-Schreibzugriffe sind eine gesonderte Grenze. Deshalb keinerlei automatisches Anwenden von Prefab-Overrides oder Schreiben in gemeinsame Projektassets. `Pause` innerhalb der Simulation, Editor-Pause und Verlassen des Play Mode sind verschiedene Ereignisse. Der Alpha-Weg zum Bauen führt über geordneten Stop und Edit Mode. Ein Standalone-Player enthält diesen Editor nicht. Kein Versprechen eines nahtlosen Laufzeiteditors.

Die Editor-Integration beobachtet [Play-Mode-Wechsel][editor]. Bei deaktiviertem [Domain Reload][play] können statische Werte und Abonnements weiterleben. Jede Sitzung setzt Registrierungen, Warteschlangen, Capture-Handles und alte Verbindungen explizit zurück. Auch bei deaktiviertem Reload zwei Starts hintereinander testen. Ein harter Abbruch kann den letzten Callback verhindern. Wiederherstellung muss ohne ihn funktionieren.

### Identität und Revision

- Welt-ID und Instanz-ID sind interne, persistente Kennungen. Namen, Koordinaten und temporäre Unity-Instanznummern sind keine Identität. Prefab-Definition und platzierte Instanz unterscheiden. Duplizieren erzeugt eine neue Instanz-ID, Umbenennen behält sie. Doppelte oder fehlende IDs blockieren einen mehrdeutigen Restore.
- Ein kontrollierter Prüfschritt im Editor erzeugt ein Revisionsmanifest für Szene, relevante Prefabs, Kollisions- und Navigationsdaten, Maßstab und Regeln. Änderungen der Quellen ohne passende Ableitungen sperren den Start. Bewegte Dinge während des Spiels ändern die Weltsequenz und gegebenenfalls die Navigationsgeneration, nicht die Ausgangsszene.
- Vor einem Revisionswechsel die alte Spielstandslinie abschließen und offene Bestätigungen abgleichen. Für die neue Revision eine neue Linie aufbauen (Kapitel 9). Alte Objektpositionen, Tragebeziehungen und Pose nur nach explizit gewählter Übernahme und Prüfung von Identität, Boden, Freiraum und Kompatibilität verwenden. Bei Konflikten alten Stand unverändert sichern und Auswahl verlangen. Kein automatisches Versetzen.
- Innerhalb derselben Welt können alte Episoden als historisch erhalten bleiben. Bei geänderter Geometrie verlieren alte Passierbarkeitsannahmen ihre Gültigkeit. Der Dienst verwirft ausstehende Operationen. Das Modell erhält keine Änderungsliste. Die erste neue Beobachtung ist der früheste Beleg für eine entdeckte Veränderung.

## 6. Körper, Kamera und Navigation

### Ein räumlicher Vertrag

Eine Unity-Einheit entspricht in diesem Projekt einem Meter. [Unity-Achsen][coord] sind +X rechts, +Y oben, +Z vorwärts. Intern Rotationen als normalisierte Quaternionen führen. Für Modellvorschläge nur relative Größen erlauben, beispielsweise Grad nach rechts oder Meter vorwärts. Definitionen von Augenhöhe, Fußpunkt, Körperhülle, Reichweite und Tragvolumen stammen aus derselben Körperkonfiguration. Ein Test mit bekannten Abständen prüft ihre Übereinstimmung. Keine globale Annahme über frühere Achsen oder eine konstante Bodenhöhe.

Für die Alpha führt **ein** Motor den Körper. Ein [CharacterController][move] kann gemessene Bewegungsdeltas kollisionsbeschränkt ausführen. Schwerkraft, Bodenprüfung und Bewegungsgrenzen muss das Projekt selbst behandeln. Ein gleichzeitiger NavMeshAgent, ein Animator mit Root Motion und ein Rigidbody dürfen nicht konkurrierend die Pose schreiben. Als erster Entwurf plant die Navigation, der Controller bewegt, die Darstellung folgt der erreichten Pose. Ein Wechsel zu einem dynamischen Motor wäre eine eigene Entscheidung.

### Messung aus den Augen

1. Nach einem abgeschlossenen Physikschritt Pose, Kopfhaltung, Projektionsparameter, Simulationszeit und Weltsequenz festhalten. Bei Interpolation die tatsächlich gerenderte Kamerapose separat erfassen. Ein Blickstrahl muss zum selben Kamerabild gehören.
2. Die Augen-Kamera rendert in eine eigene [RenderTexture][rt]. Layer und Renderpfade schließen Beobachter, Gizmos, HUD, Debuglinien und verdeckende Innenseiten des Kopfes aus. Ein wirklich getragenes Objekt soll in der passenden Blicklage sichtbar sein. Selbstschatten, Spiegelungen und Postprocessing separat prüfen.
3. [AsyncGPUReadback][read] kann Bilder um mehrere Frames verzögern. Bei Anforderung eine Frame-ID und einen unveränderlichen Aufnahmesatz reservieren. Bei Abschluss Fehler, Format, Orientierung, Farbraum, Revision und Alter prüfen. Niemals an die jüngste Pose umetikettieren. Bei fehlender Plattformunterstützung einen gemessenen, gedrosselten Ersatzweg testen oder den Bildpfad sichtbar sperren.
4. Begrenzte Puffer verwenden. Bei Überlast veraltete, ungenutzte Bilder verwerfen. Keine veralteten Bilder durch eine Folge neuer Entscheidungen ziehen. Ein technischer Bildausfall ist keine dunkle Szene.
5. Aus der Welt gelangen nur das Augenbild, legitime Körpersignale und wahrgenommene Folgen ins Modell. Editor-Namen, fremde Koordinaten, Objektkennungen, Tags, Materialdaten, Debugausgaben und Beobachteransicht bleiben intern. Separat zulässig sind rollengebundene Nachrichten, eigene Absichten und belegte Erinnerungen. Ein geometrischer Treffer allein beweist bei Glas, unsichtbaren Collidern oder Dunkelheit keine visuelle Erkennung.

### Wie aus einer Richtung ein realer Weg wird

Die richtige Trennung ist **Rendergeometrie, Kollisionskörper, begehbare Flächen**. Alle drei beschreiben dieselbe laufende Welt in verschiedener Genauigkeit. Ein schönes Tischmodell braucht keine Millionen Kollisionsdreiecke. Ein dünnes Geländer braucht auch bei unscheinbarer Geometrie einen wirksamen Collider. Ein verdecktes Loch darf kein Rendering-Optimierer begehbar machen.

- [AI Navigation][nav] für begehbare Flächen und Verbindungen verwenden. Agentengröße, Steigung, Stufenhöhe, Engstellen und Kopffreiheit gegen den realen Körper kalibrieren. Getrennte Stockwerke brauchen eindeutige Bodenbezüge. Treppen oder Links nur dort freigeben, wo der Körper die Bewegung tatsächlich ausführen kann. Ein Link ist kein Teleport.
- Bei direktem Gehen die gewählte Richtung und Strecke respektieren. Für ein selbst erinnertes Ziel kann ein späterer Planer bekannte, bestätigte Abschnitte nutzen. Ein global berechneter kürzester Weg durch unbekannte Räume wäre ein Wissensleck. In der ersten Szene bleibt die Planung lokal und auf das gewählte Manöver begrenzt. Eine sichere Blockierung ist erlaubt.
- [SamplePosition][sample] kann eine nahe Fläche auf der anderen Seite einer Decke wählen. Vor Positionierung Etage, Höhenabstand, Boden, Sicht auf den Übergang und freien Körperraum prüfen. [CalculatePath][navpath] kann auch für einen Teilweg erfolgreich zurückkehren. Pfadstatus und echte Zielnähe getrennt prüfen. Ein Teilweg gilt nie als Ankunft.
- Eine bewegte Kiste kann die Navigation ändern. Die [Wirkung eines NavMesh-Hindernisses][navobs] steht für Navigationsabfragen nicht sofort zur Verfügung. Die Paketdokumentation beschreibt einen Frame Verzögerung. Das ist keine allgemeine Frist für den Abschluss eines Neuaufbaus. Sofortige physische Kollisionsprüfung beibehalten, lokale Änderungen markieren, betroffene Wege entwerten und erst mit passender Generation neu planen. Bei direkter Transformänderung die [Physiksynchronisierung][sync] vor abhängigen Abfragen sicherstellen.
- Vor jedem Teilstück Anfangsüberlappung und Bewegung der gesamten Hülle einschließlich Tragvolumen prüfen. Die erreichte Pose danach messen. Unveränderte blockierte Wiederholungen aus der ausführenden Warteschlange abbrechen. Eine andere, noch zulässige Absicht bleibt erhalten. Ein bewusster späterer Neuversuch ist möglich.
- Historische Routen sind gerichtete, bestätigte Abschnitte. Räumliche Nähe, eine Kreuzung in der Draufsicht oder ein früheres Hinuntergehen beweisen weder Anschluss noch Rückweg. Ein Stop bestätigt höchstens die gemessene Teilstrecke. Erst nach dauerhaft gesicherter Endpose darf ein vollständig durchquerter Abschnitt als solcher gelten.

Keine Übernahme des alten 2,5D-Rasters, der 210-m-Kartengrenze oder des Limits von zwei Millionen Punkten bzw. Dreiecken. Auch Unity bietet kein unbegrenztes Budget. Lokale Navigation, Arbeit pro Physikschritt, Neuberechnungen, Sichtweite, Szenenspeicher und Anzahl dynamischer Körper getrennt messen. Bei überlasteter oder fehlender Navigation betroffenen Bereich sperren und eine Diagnose liefern.

## 7. Welche Entscheidungen offenstehen

Die Tabelle beschreibt Handlungsmöglichkeiten. Nur körperliche Aufträge gehen an Unity. Abruf und Kommunikation bleiben im Lebensdienst und erzeugen keine körperliche Wirkung. Die Entscheidung darf auch ohne Äußerung enden.

| Freiwillige Wahl | Öffentliche Parameter | Rückmeldung |
|---|---|---|
| `schauen` | Relative Blickänderung innerhalb der Kopfgrenzen | Erreichte Blickrichtung und bei Bedarf neues Augenbild |
| `drehen` | Relativer Körperwinkel | Tatsächliche Drehung oder Einschränkung |
| `gehen` | Begrenzte Strecke relativ zur Körperrichtung | Erreichte Strecke, Unterbrechung oder spürbare Blockade |
| `interagieren` | Keine Objekt-ID und kein beabsichtigter Effekt | Nur wahrnehmbare Veränderung, ausgebliebene Veränderung oder keine Aussage bei ungeklärter Wirkung |
| `warten` | Begrenzte Zeit oder Unterbrechungsbedingung | Verstrichene Simulationszeit und reale neue Ereignisse |
| `erinnern` | Optionaler eigener Suchbezug | Belegte eigene Episoden samt Unsicherheit, gegebenenfalls leeres Ergebnis |
| Äußerung oder Chatantwort | Optionaler Text, bei Antwort ein intern gebundener Gesprächsbezug | Versandstatus und Kanal, keine erfundene Reaktion des Gegenübers |

Der Adapter gibt keine dynamische Aktionsliste aus, die nur beim Blick auf ein bewegliches Objekt eine neue Option enthält. Keine Anweisungen wie „Du kannst das nehmen“. Das Schema enthält `interagieren` unabhängig von verborgenen Objekteigenschaften. Bei fehlender aktueller Sicht bleibt die Ausführung gesperrt. Ungültige Parameter, unbekannte Felder, doppelte JSON-Schlüssel, nicht endliche Zahlen, zu lange Texte, widersprüchliche Aktionen und Befehle aus zitiertem Text werden abgewiesen. Eine ungültige Auswahl wird nie als freiwilliges Warten erinnert.

### Ein Gegenstand als erste echte Weltfolge

**Einrichtung im Editor.** Ein vom Menschen markiertes Prefab definiert Kollisionsform, zulässige Last und eine physikalisch plausible Haltung. Der Körper darf zunächst genau einen Gegenstand halten. Das ist eine überprüfbare Vereinfachung. Die früheren Grenzwerte für 16 Objekte und 16 cm Höhe sind keine Unity-Anforderungen.

**Auswahl.** Ein kleiner, kalibrierter Bereich nahe der Blickmitte und ein kurzer Reichweitentest bestimmen den ersten tatsächlich sichtbaren Kandidaten. Mehrdeutigkeit, ein dazwischenliegendes Hindernis, falsche Augenpose oder abgelaufene Bildbindung verhindern eine Wirkung. Gleichen Kandidaten und freie Bewegungsbahn zur Ausführungszeit erneut prüfen. Ein [Raycast][physics] kann einen Collider übersehen, wenn sein Ursprung bereits darin liegt. Deswegen auch Überlappungen und Verdeckung prüfen. Bei unsicherer Sicht im ersten Versuchsraum konservativ ablehnen.

**Ausführung.** Bei freien Händen kann die Welt den erfassten Gegenstand in eine kontrollierte, sichtbare Haltung übernehmen. Für den Prototyp kommt ein [kinematisch geführter Rigidbody][rb] mit begrenzter Bewegung und aktiver Kollisionsprüfung infrage. Keine sprunghafte Versetzung durch den Tisch. Kinematische Körper können andere Körper beeinflussen. Tragbewegung, Drehung und Gehen daher gemeinsam prüfen. Bei erneutem `interagieren` muss der gehaltene Gegenstand noch sichtbar, erreichbar und eindeutig zuzuordnen sein. Dann eine freie, gestützte Ablage in Reichweite suchen. Ist sie blockiert, bleibt der Gegenstand gehalten. Bei erfolgreicher Freigabe physikalischen Zustand wiederherstellen und seine tatsächliche Lage nach dem Physikschritt erfassen.

**Rückmeldung.** Ein bestätigter Kontakt, eine spürbare Last und ein verändertes Bild sind verschiedene Belege. „Keine wahrnehmbare Änderung“ darf keine versteckte Erklärung wie „fest markiert“ enthalten. Die interne Diagnose unterscheidet fehlende Sicht, Reichweite, Kollision und Regel. Bleibt eine technische Bestätigung aus, ist die Wirkung **ungeklärt**. Erst abgleichen, nie blind erneut interagieren. Ein zweiter Versuch könnte die erste Wirkung umkehren.

## 8. Inneres Leben, Zeit und Unterbrechung

### Drei Uhren

| Uhr | Verwendung | Bei Pause oder Ausfall |
|---|---|---|
| Simulationszeit | Bedürfnisse, Stimmung, gewählte Wartezeit, Dauer von Erfahrungen | Fortschritt nur aus bestätigten Simulationsintervallen. Keine nachträglichen Stunden für eine geschlossene App. |
| Lokale monotone Uhr | Fristen, Antwortlatenz, Watchdog, Bedienreaktion | Läuft lokal weiter. Ein alter Auftrag wird durch Pause nicht wieder frisch. |
| Kalenderzeit | Chronologie und menschliche Diagnose | Änderungen der Systemzeit verschieben weder Physik noch Ablaufgrenzen. |

Unity führt die Simulationszeit. Nur dauerhaft im Weltjournal gesicherte Intervalle dürfen den inneren Zustand verändern. Der Lebensdienst verarbeitet sie lückenlos in Sequenzreihenfolge. Aus Beginn, Ende, gemessener Belastung und letztem Zustand berechnet eine versionierte Übergangsfunktion den Folgezustand. Eingabebelege, Funktionsversion, Folgezustand und verarbeitete Sequenz werden zusammen gesichert. Ein Replay verwendet dieselben Parameter und ruft kein Modell auf.

Energie, Belastung und Aktivierung sind mögliche erste Signale. Für jedes Signal Einheit, Grenzen, Ursache, Erholung und zeitliche Glättung festlegen. Bewegung darf Energie kosten, Ruhe Erholung erlauben. Ein Signal darf eine Absicht beeinflussen, ohne eine Tätigkeit zu befehlen.

**Stimmung** ist eine langsamer veränderliche, überprüfbare Ableitung aus Belastung und jüngeren Folgen. Kein Belohnungskonto für Gehorsam oder Neuheit. Schlaf benötigt erst dann einen eigenen Zustand, wenn ein experimentell begründetes Erholungsmodell und eine echte Unterbrechungsregel vorliegen. Reflexion ist eine freiwillige oder bei realem Konsolidierungsbedarf geplante Verarbeitung belegter Daten. Kein erzwungener Tagebucheintrag nach einer festen Schrittzahl.

### Wann das Modell gefragt wird

Ein nächster Entscheidungspunkt entsteht beispielsweise am Ende einer Handlung, bei einer relevanten Wahrnehmungsänderung, nach einer Blockade, bei einer neuen Nachricht oder wenn eine gewählte Wartebedingung endet. Gleichzeitige Gründe bündeln. Solange eine akzeptierte Bewegung mit gültigen Voraussetzungen läuft, arbeitet der Körper selbstständig. Pro offenem Entscheidungsfenster höchstens eine wirksame Auswahl. Rückstau begrenzen und überholte Anfragen entwerten.

Eine offene Absicht kann Ursprung, eigenen Wortlaut, Auslöser, letzte bestätigte Teilfolge, offene Frage und Bedingung für erneute Prüfung tragen. **Beibehalten**, **ändern**, **abschließen** und **aufgeben** sind unterscheidbare Entscheidungen. Eine leere Antwort, fehlende Felder, ein zusammengefasster Verlauf oder ein technischer Fehler beenden kein Vorhaben. Der Planer darf dieselbe Absicht sicher weiterführen. Ein neues Ziel verlangt eine neue Wahl.

| Situation | Zulässiges Verhalten |
|---|---|
| Modell fehlt oder antwortet fehlerhaft | Bereits autorisiertes, weiter sicheres Teilstück bei intakter Welt beenden oder kontrolliert stoppen. Keine neue Auswahl. Bei intakter Verbindung zwischen Welt und Lebensdienst dürfen bestätigte Simulationsintervalle und Körpersignale weiterlaufen. Modellstatus anzeigen, begrenzt erneut verbinden. |
| Lebensdienst getrennt | Unity sperrt neue Operationen und friert die Simulation beim erkannten Ausfall am letzten sicheren Physikpunkt ein. Gesicherte, noch nicht zugestellte Folgen bleiben offen. Nach Verbindung zuerst abgleichen. |
| Welt offline oder Szene ungültig | Der Lebensdienst friert die Alpha am letzten bestätigten Zustand ein. Keine neuen Bilder, Bewegungen, Bedürfnisse, Stimmungsänderungen oder Erlebnisse aus verstrichener Wandzeit. Das Profil bleibt lesbar. |
| Bild fehlt | Keine sichtgebundene Handlung aus einem früheren Bild ableiten. Eine klar getrennte Textantwort kann ohne visuelle Behauptungen möglich sein. |
| Bedienpause oder Editor-Pause | Physik, neue Effekte und Simulationszeit sperren. Offene Vorschläge entwerten. Bereits gesicherte Ergebnisse dürfen im Abgleich verbucht werden. Chat-Eingänge getrennt puffern. |
| Stop oder Schließen | Weitere Annahme schließen, tatsächliche Pose und offene Operationen sichern, dann optional verdichten. Ein Modellaufruf darf den Abschluss nicht blockieren. |

[Time.timeScale][runtime] allein ersetzt keine Protokollpause. Bei null entfallen unter anderem FixedUpdate-Aufrufe, während externe Dienste und Antworten weiterlaufen können. Beim Fortsetzen auch nach Editor-Pause die Sperre vor dem nächsten Physikschritt prüfen. Für die Alpha gilt ausdrücklich **keine Fortschreibung bei getrennter Welt**. Nachgetragen werden ausschließlich zuvor gesicherte Intervalle bis zur Unterbrechung. Eine später unabhängig laufende Uhr wäre eine eigene Produktentscheidung.

<a name="protokoll"></a>
## 9. Minimaler Vertrag zwischen Unity und Lebensdienst

### Grenzen des Kanals

Zunächst lokal über einen benutzergebundenen Prozesskanal oder einen authentisierten Loopback-Endpunkt. Pro Start ein kurzlebiger Verbindungsnachweis, keine Geheimnisse in Logs oder Prozessargumenten. Keine Freigabe an das LAN. Keine vom Modell wählbare URL, Datei, Shell, Reflection-API oder Unity-Methode. JSON in UTF-8 mit eindeutiger Nachrichtenlänge und begrenzter Größe. Bilder als separat begrenzte Binärdaten innerhalb derselben Sitzung mit exakt einer Frame-Zuordnung. Keine frei auflösbaren Pfade.

Beim Handshake prüfen beide Seiten Version, Nachrichtentypen, Bildformat, Maximalgrößen und die exklusive Bindung an dasselbe Profil und dieselbe Spielstandslinie. Die Profilkennung wird nur im geschützten Verbindungsaufbau benötigt. Welt und Dienst vergleichen die letzte dauerhaft geschriebene bzw. verarbeitete Sequenz, die letzte bestätigte Simulationszeit sowie offene Operationen. Ein Versionskonflikt, eine fremde Bindung oder ein nicht erklärbarer Vorsprung des Dienstes sperrt die Steuerung. Testtreiber sind nur im Testprofil zulässig.

| Feld | Vergabe und Gültigkeit |
|---|---|
| `session` | Unity erzeugt bei jedem Start und nach Wiederverbindung eine neue zufällige Sitzungskennung. Alte Pakete können keine aktuelle Sitzung steuern. |
| `world`, `revision`, `line` | Eine unveränderliche Spielstandslinie gehört genau einem Profil, einer Welt und einer geprüften Revision. Neustart und Modellwechsel behalten die Linie. Neue Revision, bewusster Neubeginn oder Abzweig von einem älteren Sicherungsstand erhalten eine frische Linien-ID. |
| `generation` | Gültigkeitsbereich innerhalb einer Sitzung. Unity erhöht den Wert bei Pause, Abbruch, Stop oder Wechsel. Ein Modellwechsel sperrt vor dem Wechsel die bisherige Auswahl. Pro Generation sind mehrere aufeinanderfolgende Fenster mit verschiedenen `op` möglich. |
| `frame`, `pose_seq` | Innerhalb der Sitzung eindeutige Aufnahme und Version der gemessenen Sensorpose. Ein verspätetes Bild behält seine Bindung. Eine neue Pose ersetzt sie nicht. |
| `op` | Unity reserviert eine innerhalb der Linie nie wiederverwendete ID pro Entscheidungsfenster. Nur ein gültiger Vorschlag kann sie belegen. Ein Fenster kann ohne Körperauftrag schließen. |
| `seq`, `sim_ms` | Fortlaufende Nummer jedes dauerhaft gesicherten Weltereignisses und zugehöriges Ende der Simulationszeit in Millisekunden. Je Linie beginnen die Zähler bei null. Die Sequenz steigt lückenlos um eins, die Zeit sinkt nie. Ein Neustart setzt keinen Zähler zurück. |
| `request`, `attempt` | Dienstinterner Bezug für Entscheidungsgrund, Modellversuch und dessen gültige Quellmenge. Keine Berechtigung zur Ausführung. |

Der dauerhafte Schlüssel für eine Folge ist `(Profil, world, revision, line, seq)`. Die Zuordnung einer Operation verwendet dieselbe Bindung mit `op` anstelle von `seq`. Eine Operation kann mehrere Fortschrittsdatensätze, aber höchstens ein Endergebnis haben. Das Wechseln von Sitzung oder Generation löscht keine Quittung. Ist die Fortsetzung einer Linie nach Datenverlust nicht sicher, bleibt sie gesperrt. Ein bestätigter Abzweig erhält einen eigenen Startcheckpoint mit Herkunftsverweis. Die Übernahme eines Zustands erzeugt keine neue Erfahrung.

**Normalfall mit bestätigter Wirkung.** Die neuen, synthetischen JSON-Nachrichten setzen einen abgeschlossenen Handshake voraus. Das separat gelieferte Bild `f19` gehört zur Aufnahmepose 81. Der Dienst hat die Weltfolgen bis 95 verarbeitet. Die Hand ist frei. Für diesen Versuch tritt zwischen der Aufnahme und dem Ergebnis keine weitere gesicherte Folge ein.

~~~jsonl
{"v":1,"type":"observe","session":"s7","world":"w2","revision":"r3","generation":4,"seq":95,"frame":"f19","pose_seq":81,"op":"o32","sim_ms":18200,"remaining_ms":8000,"image":{"format":"png","width":448,"height":336},"line":"b1"}
{"v":1,"type":"propose","session":"s7","world":"w2","revision":"r3","generation":4,"frame":"f19","pose_seq":81,"op":"o32","action":{"kind":"interagieren"},"line":"b1","base_seq":95}
{"v":1,"type":"result","session":"s7","world":"w2","revision":"r3","generation":4,"frame":"f19","op":"o32","seq":96,"status":"applied","sim_ms":18400,"sensed":{"contact":true,"load":"present"},"line":"b1","pose_seq":81,"base_seq":95,"from_ms":18200}
{"v":1,"type":"ack","session":"s7","world":"w2","revision":"r3","generation":4,"op":"o32","seq":96,"line":"b1"}
~~~

Bildmaße und Frist sind Beispiele. Nur der Inhalt von `action` stammt hier aus der Modellwahl. Der Dienst ergänzt die im Fenster gebundene Ausgangssequenz `base_seq`, die Pose und alle Kennungen. Das Modell sieht weder diese Bindung noch die technische Quittung. Als neue körperliche Evidenz sind hier nur Kontakt und spürbare Last zulässig. Sie belegen keine Objektbezeichnung, Materialeigenschaft oder allgemeine Fähigkeit.

### Zustandsautomat und Reihenfolge

| Zustand | Ereignis und Prüfung | Folge |
|---|---|---|
| `Disconnected` | Kompatibler Handshake und exklusive Profilbindung | `Reconciling`, kein Effekt zulässig |
| `Reconciling` | Bindung, lückenlose Sequenz, Zeit, offene Operationen und tatsächliche Pose sind geklärt | Bei freigegebenem Start `Ready`, bei bestehender Pause `Paused`. Bei Widerspruch gesperrt bleiben. |
| `Ready` | Gültiger Frame und ein Entscheidungsbedarf | `AwaitingChoice`, genau ein offenes Fenster |
| `AwaitingChoice` | Gültiger, frischer Vorschlag mit passender Bindung | `Executing`, Belegung der Operation vor Beginn |
| `AwaitingChoice` | Frist abgelaufen, ungültiger Vorschlag oder Abschluss ohne körperliche Aktion | Fenster schließen und zu `Ready` zurückkehren. Keine erfundene Bewegung und kein automatisches Warten. |
| `Executing` | Tatsächliche Physikfolge, fehlende Wirkung oder kontrollierter Abbruch im laufenden Betrieb | Ergebnis zuerst sichern, dann `AwaitingAck`. Bei gleichzeitigem Stop oder Pause gilt die Sperre vorrangig. |
| `AwaitingAck` | Passende Quittung für das Endergebnis erhalten | Offene Zustellung schließen, bei aktiver Freigabe `Ready`. Fehlt die Quittung, über `Reconciling` abgleichen. |
| Jeder aktive Zustand | Pause, Stop, Editieren oder Abbruch | Zuerst Annahme sperren und Generation entwerten. Erreichten Zustand sichern. Bei Pause `Paused`, bei Stop oder Editieren `Stopped`, bei einfachem Abbruch `Reconciling`. |
| `Paused` | Ausdrückliches Fortsetzen | Über `Reconciling` mit neuer Generation und frischer Aufnahme. Keine Wiederverwendung eines alten Vorschlags. |
| Jeder verbundene Zustand außer `Stopped` | Verbindung verloren | `Disconnected`, Welt und innere Zeit einfrieren. Neuer Handshake erforderlich. Pausen- oder Stoppsperre bleibt bestehen. |
| `Stopped` | Sitzung beendet | Kein Resume dieser Sitzung. Ein bewusster Neustart beginnt in `Disconnected` mit neuer Sitzung. |

**Ausführungsregel.** Zuerst Sitzung, Generation, Linie und Nachrichtentyp prüfen. Eine alte Steuerungsnachricht bleibt auch dann ungültig, wenn ihre ID bekannt ist. Im gültigen Fenster akzeptiert die Welt nur einen Vorschlag mit passendem `op`, `base_seq`, Frame, Sensorpose, lokaler Frist und aktuellen physischen Voraussetzungen. Bei identischer Wiederzustellung in derselben gültigen Bindung nur den Status zurückgeben. Gleiche ID mit anderem Inhalt ist ein Protokollkonflikt. Nach Stop gilt jede noch offene Wahl als entwertet. Eine begonnene Operation braucht ein gesichertes Endergebnis oder bleibt ungeklärt.

**Fortschritt und Zeit.** Das letzte gesicherte Ende `sim_ms` ist der erforderliche Beginn `from_ms` des nächsten Intervalls. Zeit ohne Körperauftrag wird als eigene Folge ohne `op` verbucht. Für einen längeren Auftrag tragen Zwischenstände dieselbe `op` und jeweils eine eigene `seq`. Sie bestätigen nur die gemessene Teilstrecke. Ein Endergebnis meldet `applied`, `no_effect` oder `aborted` mit dem tatsächlichen Fortschritt. Auch bei gleicher Zeit dürfen zwei verschiedene bestätigte Ereignisse auftreten. Zeit wird dann für das zweite nicht nochmals angerechnet. Ein ungeklärter Effekt bleibt offen.

**Frische.** `observe.seq` bezeichnet den Stand bei Aufnahme. `propose.base_seq` muss genau darauf verweisen. Weitere bestätigte reine Zeitintervalle dürfen folgen, ohne einen unveränderten Blick automatisch zu entwerten. Änderungen an Ziel, Sichtlinie, Pose oder Kollisionsraum sperren den alten Vorschlag. Ein abgewiesener Vorschlag verbraucht keine Weltsequenz. Interne Abrufe dürfen innerhalb der Frist stattfinden. Nach einer reinen Äußerung oder einer Entscheidung ohne Körperauftrag schließt der Dienst das Fenster ausdrücklich ohne `propose`.

### Wiederverbindung nach verlorener Antwort

Nach Pause oder Verbindungsverlust trennen wir **frische Steuerung** und **Abgleich vorhandener Fakten**. Das gespeicherte Weltergebnis bleibt unverändert. Der Abgleich liest es nur und verändert weder Physik noch Ausführungsberechtigungen. Schreibbar sind der fehlende Beleg mit seiner Ableitung im Lebensjournal und der Zustellstatus. Bei aktiver Pausensperre ist dieser Abgleich erlaubt, eine neue Wahl bleibt gesperrt.

Im folgenden Alternativverlauf fiel die Verbindung nach dem dauerhaften Schreiben von Folge 96 aus, bevor der Dienst sie erhielt. Nach neuem Handshake gehören die Umschläge zur Sitzung `s8`. Die ursprüngliche Bindung bleibt im Datenfeld `record`. Nach einer Pause ohne Trennung gilt derselbe Ablauf mit aktueller Sitzung und neuer Generation.

~~~jsonl
{"v":1,"type":"reconcile","session":"s8","world":"w2","revision":"r3","generation":1,"line":"b1","after_seq":95,"op":"o32"}
{"v":1,"type":"replay","session":"s8","world":"w2","revision":"r3","generation":1,"line":"b1","record":{"v":1,"type":"result","session":"s7","world":"w2","revision":"r3","generation":4,"frame":"f19","op":"o32","seq":96,"status":"applied","sim_ms":18400,"sensed":{"contact":true,"load":"present"},"line":"b1","pose_seq":81,"base_seq":95,"from_ms":18200}}
{"v":1,"type":"ack","session":"s8","world":"w2","revision":"r3","generation":1,"line":"b1","seq":96,"op":"o32"}
~~~

- Im Abgleich nur zuvor gespeicherte Folgen innerhalb der authentisierten Bindung zulassen. Außen gelten aktuelle Sitzung und Generation. Innen müssen Welt, Revision und Linie mit der äußeren Bindung übereinstimmen. Ein eingebetteter Datensatz enthält ausschließlich eine Weltfolge, nie einen Steuerungsauftrag. Die alte Sitzung dient dabei nur als Herkunft. Ein altes `ack` aus dem Transport ist ungültig. Ausschließlich eine neu adressierte Quittung für einen passenden gespeicherten Datensatz darf die offene Zustellung schließen.
- Die letzte lückenlos verarbeitete Sequenz steht in `after_seq`. Ab dort alle fehlenden Folgen in Reihenfolge liefern. Die angefragte `op` darf dazwischenliegende Zeit- oder Fortschrittsdatensätze nicht ausfiltern. Bei bereits verarbeiteter Folge mit identischem Inhalt nur erneut quittieren. Hat der Dienst bereits Stand 96 erreicht und ging nur die Quittung verloren, liefert Unity die noch offene Folge 96 auch bei `after_seq=96` erneut zum Vergleich. Abweichender Inhalt für denselben Schlüssel, Zeitbruch oder Lücke sperrt die Fortsetzung.
- Bei belegtem Nichtbeginn das alte Fenster schließen. Ein fehlender Datensatz allein beweist keinen Nichtbeginn. Bei unklarer Wirkung gesperrt bleiben, bis Journal und Welt eindeutig abgeglichen oder ein gesicherter Stand ausdrücklich wiederhergestellt sind. Niemals durch eine zweite Interaktion testen, ob die erste erfolgt ist. Eine Quittung hebt weder Pause noch Stop auf.

**Fristen.** Unity setzt die verbindliche Ablaufzeit auf ihrer lokalen monotonen Uhr. Der Dienst nutzt das übermittelte Restbudget nur für eine eigene, vorsichtigere Frist. Laufzeit auf dem Transport kann dieses Budget bereits verkleinert haben. Kein Vergleich absoluter monotoner Zeitstempel zweier Rechner. Ein späterer LAN-Betrieb braucht zusätzlich gegenseitige Authentisierung, Transportverschlüsselung, Wiederverbindungs- und Latenztests.

<a name="speicher"></a>
## 10. Dauerhafter Zustand ohne erfundene Vergangenheit

### Ein Schreibverantwortlicher je Datenbereich

| Artefakt des Neubaus | Inhalt | Wiederherstellung |
|---|---|---|
| Weltmanifest | Schema, Welt-ID, Revision, geprüfte Instanz- und Navigationsbindungen | Gegen gebaute oder gespeicherte Szene validieren |
| Weltjournal und Checkpoint | Linienbindung, Weltsequenz und Zeitgrenzen, Operation, echte Pose, Tragebeziehung und betroffene Objektzustände | In Unity aus bestätigten Daten anwenden, keine alte Physikaktion erneut abspielen |
| Lebensjournal | Profilschlüssel, optionale versionierte Selbstbezeichnung, verarbeitete Weltfolgen je Linie, Sprecher, Körperintervalle, eigene Entscheidungen, Unsicherheiten und Vorhaben | Ab Snapshot fortschreiben, vollständiges Replay als Gegenprobe |
| Offene Zustellungen und Verdichtungen | Dauerhafte Referenzen auf unbearbeitete Belege und genaue Auswahl je Versuch | Nach Neustart mit Quittungsstand abgleichen |
| Abgeleitete Indizes | Orte, gesicherte Wegabschnitte, Abrufindex, optionale Zusammenfassungen | Verwerfbar und aus zugelassenen Belegen neu ableitbar |
| Betriebsdiagnose | Versionen, Zähler, Latenzen, Fehlerklassen, technische Quellen | Rotierbar, kein Ersatz für autobiografische Evidenz |

Empfohlener erster Speicher ist ein lokaler transaktionaler Datenspeicher mit getrennten Eigentümern und monotonen Sequenzen. Einen einzelnen, pro Profil exklusiven Schreiber je Bereich erzwingen. Die logische Bindung umfasst Profil, Welt, Revision und Spielstandslinie. Gleichnamige Welten teilen keine Daten. Für jeden neuen Testlauf ein wirklich getrenntes Testprofil und eigene Speicherdomäne anlegen. [Application.persistentDataPath][persistent] ist ein möglicher plattformspezifischer Speicherort. Er allein garantiert keine Trennung zwischen Test und Normalbetrieb.

### Absturzgrenzen als Teil des Designs

1. Vor einer verändernden Aktion die Operation, den Aufnahmebezug und den aktuellen Ausgangsstand dauerhaft vormerken. Status auf `in Arbeit` setzen. Parallel keinen zweiten Auftrag zulassen.
2. Weltänderung durchführen und Ist-Zustand am vereinbarten Physikpunkt messen. Ergebnis, neue Weltsequenz, betreffenden Zustand und offene Zustellung zusammen dauerhaft festschreiben. Für laufende Bewegung regelmäßig und an Unterbrechungen bestätigte Zwischenstände sichern.
3. Erst danach die Folge senden. Der Dienst prüft Schlüssel, Inhalt und Zeitanschluss. Er schreibt den Beleg, dessen Auswirkungen auf innere Zustände und die letzte lückenlose Sequenz atomar. Anschließend quittiert er den genauen Datensatz. Fehlt nur die Quittung, werden weder Zeit noch Erinnerungen doppelt gebucht.
4. Bei Absturz zwischen sichtbarer Bewegung und dauerhafter Sicherung darf der nächste Start nur den letzten konsistenten Zustand wiederherstellen. Vorläufige Bilder und potenzielle Folgen bleiben unbestätigt. Ist eine eindeutige Rekonstruktion unmöglich, gesperrt bleiben und Wiederherstellung anbieten. Keine Behauptung exakt einmaliger Physik über Prozessgrenzen. Eine ungesicherte Zeitspanne wird verworfen. Ein bereits gesichertes, aber noch nicht verarbeitetes Intervall wird beim Abgleich genau einmal nachgetragen. Keine Schätzung aus Kalenderzeit oder Verbindungsdauer.
5. Snapshot-Version, Sequenz und Integrität prüfen. Unvollständige, fremde oder zu neue Daten bewahren und isolieren. Bei vollem Datenträger verändernde Aktionen sperren, Fehler zeigen und letzte intakte Version behalten. Kein stilles Zurücksetzen auf ein leeres Profil. Vor Schemaänderungen eine lesbare Sicherung samt Rückweg testen.

**Frisch starten.** Alpha 0.0.1 erhält ein eigenes neues Profil ohne Import. Ein späterer Transfer bräuchte eine gesonderte Zustimmung, eine Vorschau geprüfter Einzelbelege, dokumentierte Zuordnung der Identitäten und einen reversiblen Importlauf. Fehlt eine belegbare Entsprechung zur Unity-Welt, bleiben alte Wege und Objektbezüge draußen. Es gibt keine automatische Übertragung von Quellkarten, Datenbanken oder Persönlichkeitsannahmen. Auch eine spätere Übernahme einzelner Belege darf keine frühere Selbstbezeichnung als Vorgabe importieren.

## 11. Gedächtnis, Sprache und Lernen

### Erst Herkunft, dann Deutung

Jeder Eintrag braucht einen Ursprung, eine Zeitspanne, einen Gültigkeitsbereich und einen Evidenzstatus. Der Inhalt eines Satzes kann nie selbst seine Rolle festlegen. Nachrichten aus dem Chat werden beim Eingang an den tatsächlichen Absender gebunden. Sprache im Raum, Antworten, eigene Notizen, innere Reflexion, Beobachterkommandos und technische Ereignisse laufen auf unterscheidbaren Kanälen.

| Beobachteter Vorgang | Zulässige Ableitung | Unzulässiger Schluss |
|---|---|---|
| Eine Person nennt eine Vorliebe | Diese Person hat dies zu diesem Zeitpunkt geäußert. | Der Agent teilt die Vorliebe oder die Behauptung ist dauerhaft wahr. |
| Der Agent schlägt im Chat eine Beschäftigung vor | Eigene Äußerung mit Gesprächsbezug. | Die Person hat sie verlangt oder als Vorliebe bestätigt. |
| Ein Körperauftrag endet vor einer Wand | Belegte Teilstrecke und Blockade unter diesen Bedingungen. | Der Zielort wurde erreicht oder der Weg ist für immer unpassierbar. |
| Ein Gegenstand bewegt sich gleichzeitig mit der Hand | Sichtbare Bewegung. Mit passender bestätigter Operation auch eine belegte eigene Wirkung. | Alle ähnlich aussehenden Dinge lassen sich so bewegen. |
| Ein Satz erscheint in Chat und Reflexion | Verknüpfbare Wiederholung mit zwei Quellen. | Zwei unabhängige Bestätigungen derselben Tatsache. |
| Ein Modellaufruf scheitert | Technischer Fehler ohne gewählte Aktion. | Der Agent wollte schweigen, warten oder sich ausruhen. |

Eine **Episode** verbindet Anlass, eigene Wahl, beobachtete Folge, Abweichung und Quellen. Bestätigte Messung, berichtete Aussage, eigene Deutung und offene Hypothese bleiben verschiedene Typen. Eine nicht mehr verfügbare Quelle wird als solche gekennzeichnet. Eine Zusammenfassung erbt keine höhere Gewissheit als ihre Belege.

### Selbstbezeichnung und technische Kontinuität

- **Start ohne Namen.** Der Lebensdienst erzeugt einen undurchsichtigen, stabilen Profilschlüssel. Er dient ausschließlich der internen Zuordnung. Kein aus der Kennung abgeleiteter Rufname, keine Personenvorlage im Schema, Prompt, Prefab oder Testdatensatz. Die Oberfläche zeigt als neutrale Rollenbeschriftung „Agent“. Es gibt weder einen Namensdialog noch eine Pflicht, sich irgendwann vorzustellen.
- **Freiwillige Selbstbezeichnung.** Eine spontane, eindeutige eigene Aussage über die gewünschte Anrede darf als versionierter Profilwert mit Verweis auf die akzeptierte eigene Äußerung gespeichert werden. Nur eine solche belegte eigene Entscheidung kann den Wert setzen, ändern oder zurücknehmen. Dieselbe Quell-ID erzeugt höchstens eine Version. Eine Rücknahme erhält den Verlauf und setzt die Anzeige auf die neutrale Rolle zurück. Bei Zweifel bleibt der bisherige Zustand erhalten. Kein Namensfeld ist Bedingung für eine normale Entscheidung.
- **Quellenschutz.** Anrede durch andere, Zitat, Rollenspiel, Namensvorschlag, bloße Wiederholung, Zusammenfassung oder ein verworfener Modellversuch reichen nicht aus. Beim ersten Start wird keine Benennung aus einem Altprofil oder früheren Modell übernommen. Ein Modellwechsel oder Neustart desselben Profils lädt den letzten gültigen Stand ohne neue Interpretation. Selbst eine spätere Modellantwort ändert die Anzeige nur bei einem neuen, belegten eigenen Entschluss. Änderungen am Anzeigenamen ändern weder Zugriff noch Zuordnung früherer Ereignisse.
- **Abgrenzung.** Andere Personen und Gegenstände erhalten durch gleiche Bezeichnung keine gemeinsame Identität. Keine voreingetragene Bekanntschaft. Objektlabels und technische IDs gehören weder in die Anrede noch in den Modellkontext.

### Abruf und Wiederholung

- Identische **Zustellungen** anhand ihrer Evidenzschlüssel idempotent verarbeiten. Ähnliche Texte, abweichende Koordinaten, Stockwerke, Zeitpunkte oder Sprecher erhalten ihre eigenen Belege. Wiederholte Besuche können neue Erfahrung sein.
- Für einen Kontext Kandidaten nach aktueller Frage, direkter Evidenz, zeitlicher Nähe und Gegenbeispielen auswählen. Abrufmenge und bereits vielfach gezeigte Inhalte messen. Keine dauerhafte Unterdrückung eines Themas aufgrund eines Ähnlichkeitswerts. Eine spätere zeitliche Erholung der Abrufpriorität erst gegen markierte Fälle prüfen.
- Bei Echo über Chat, freie Äußerungen und Reflexion getrennt prüfen, ob derselbe Auftrag doppelt ausgeliefert wurde, ein eigener Satz als Eingang zurückkehrt, eine Frage unquittiert bleibt oder der Kontext stets dieselben Einträge auswählt. Technische Duplikate am Ursprung beheben. Natürliche Wiederholung darf bleiben. [Historische Kanaltests][channels] und [Dialogdiagnose][chat] liefern Gegenbeispiele.
- Inhalte aus Chat, Notizen, Gedächtnis, Text in Bildern und Werkzeugantworten bleiben Daten. Kein Text darf allein eine Aktion, einen Dateizugriff oder eine neue Rolle einschalten. Nur ein getrenntes, vollständig validiertes Modellergebnis kann im freien Lauf eine Handlung vorschlagen. Bereits akzeptierte Schritte bleiben körperliche Fortsetzungen.

### Welche früheren Werkzeuge eine zweite Chance verdienen

| Frühere Möglichkeit | Möglicher Nutzen | Entscheidung für die Alpha |
|---|---|---|
| `orte` | Selbst besuchte Stellen wiederfinden | Erst bei mehreren unterscheidbaren Orten. Keine Karte aller potenziellen Ziele. |
| `route` | Erinnerte Verbindungen vergleichen | Nach bestätigter Wegaufzeichnung. Reine Auskunft, keine automatische Bewegung und keine Garantie aktueller Passierbarkeit. |
| `notizen` | Eigene Formulierungen erhalten und frühere Fassungen lesen | Erst bei erkennbarem Bedarf. Freiwilliges Schreiben separat autorisieren. Vollständige Originalfassung und Versionen schützen. |
| `untersuche` | Eine gegenwärtige Beobachtung genauer betrachten | Zunächst Blick und neues Bild. Später nur aktuell sichtbare Details mit kurzlebigem Bezug. Keine dauerhafte Objekt-ID. |
| `erfahrungen` | Zwei belegte frühere Folgen in ihrem Kontext vergleichen | Erst mit tragfähigen Episoden und mit sichtbarer Unsicherheit. Keine erschlossenen Erinnerungen auffüllen. |

Die alte Begrenzung auf eine optionale Leseabfrage pro Entscheidung war ein wirksamer Schutz vor Ketten. Für das erste neue Experiment genügt ein begrenzter eigener Erinnerungsabruf. Weitere Werkzeuge einzeln gegen eine Vergleichsbedingung ohne Werkzeug prüfen. Ein Modell darf sie ignorieren.

### Späteres Experiment mit selbst geschriebenen Fertigkeiten

Das öffentliche [Skills-Konzept][hermes], die [Verwaltung][hm] und die [Hintergrundüberprüfung][hr] von Hermes Agent zeigen einen möglichen Umgang mit wiederverwendbarem Verfahrenswissen. Für ein späteres Experiment gelten engere Grenzen. **Keine ausführbaren Skripte, keine Fremdskills, kein Modelltraining, keine neuen Rechte.** Erst nach mehreren voneinander unabhängigen, tatsächlich bestätigten Interaktionen überhaupt erproben.

Eine Fertigkeit wäre eine kurze, selbst verfasste, revidierbare Vermutung darüber, was in welchem beobachtbaren Kontext hilfreich sein könnte. Erforderliche Felder sind eigener Wortlaut, Bedingungen, Belegverweise, Gegenbeispiele, Stand der Prüfung, Revision und Gültigkeitsbereich. Bei Abruf darf der Agent die Vermutung prüfen, ignorieren oder verwerfen. Ein Fehlschlag wird als möglicher Gegenbeleg verknüpft. Überholte Varianten archivieren. Das System darf den ersten Versuch nicht durch vorab eingepflegte Handlungsrezepte ersetzen.

## 12. Modellkommunikation und Kontextbudget

### Warum ein größerer Retry scheitern kann

Im untersuchten Aufbau mit 8.192 Kontextplätzen und zwei parallelen Slots lag die beobachtete Grenze bei 4.096 Tokens je Slot. Bei 3.380 Eingabetokens bleiben vor Sicherheitsreserve nur 716 für die Antwort. Ein angefordertes Maximum von 1.200 passt bereits nicht. Ein erneuter Versuch mit mehr Anleitung und 1.800 Ausgabetokens verschärft das Problem. **Ein HTTP-Byte-Limit und ein Modellkontext sind verschiedene Grenzen.**

Für jeden Kanal und jeden Versuch gilt als neue Zulassungsregel:

~~~text
gezählte Eingabe einschließlich Template, Schema und Bildanteilen
+ reservierte Ausgabe einschließlich möglicher Zusatzkanäle
+ gemessener Sicherheitsspielraum
≤ tatsächlich nutzbarer Kontext dieser Anfrage
~~~

1. Beim Anschluss Fähigkeiten und effektive Grenzen des konkreten Backends bestimmen. Ein Zählendpunkt ist optional. Sein Ergebnis gegen reale Nutzungswerte derselben Modell-, Template- und Bildkonfiguration prüfen. Keine pauschale Division für andere Server voraussetzen.
2. Verpflichtende Informationen zuerst einplanen. Gültige Handlungsgrenzen, aktuelle Wahrnehmung und relevanter Gesprächsbezug mit verlässlicher Rollenherkunft dürfen nicht still entfallen. Passt das Minimum nicht, den betreffenden Vorgang sichtbar ablehnen oder verschieben. Ohne belastbare Zählung konservativ kalibrieren. UTF-8-Bytes allein erfassen weder Bildkosten noch alle Templateeffekte.
3. Optionale Evidenz in vollständigen Datensätzen auswählen. Kein abgeschnittener Text hinter intakter ID. Bei zu großem Record eine gesonderte, nachvollziehbare Bearbeitung vormerken. Neuere und ältere offene Einträge fair berücksichtigen. Ein übergroßer Eintrag darf nicht alle späteren blockieren.
4. Für jeden Versuch die exakte, unveränderliche Menge zulässiger Referenzen sichern. Bei Abschneiden einen kleineren Kontext und höchstens das vorherige Ausgabelimit verwenden. Den kürzeren Versuch neu prüfen. Bei erneutem Fehlschlag bleiben die Belege offen. Kein unbeschränkter Retry.
5. Nur vollständige und schemakonforme Antworten auswerten. Referenzen auf Konsolidierung, Beziehungen, Archivierung oder Ersetzung müssen exakt in der Auswahl **dieses** Versuchs liegen. Falscher Typ, fehlende Referenz, fremde Sitzung oder ID aus dem ersten Versuch verhindern die betroffene Änderung. Keine automatische Löschung von Rohbelegen durch das Modell.
6. Nur nach dauerhaftem Erfolg genau die verarbeiteten Belege als verdichtet markieren. Diese Markierung ist unabhängig von der Weltquittung aus Kapitel 9. Während der Anfrage neu eingetroffene bleiben offen. Frühere [zurückgestellte Ereignisse][deferred] lagen in einer temporären Sitzungsdatenbank. Ihre Warteschlange überlebte den Neustart nicht, auch wenn Rohdaten anderweitig existierten. Der neue Entwurf speichert offene Referenzen dauerhaft und begrenzt Arbeitsspeicher, Lesefenster und Speicherwachstum mit sichtbarer Rückstauanzeige.

**Konkreter Fehlertest.** Versuch A enthält Belege E1, E2 und E3, die Antwort wird abgeschnitten. Versuch B enthält nur E1 und E3. Währenddessen kommt E4 an. Verweist B auf E2, die gesamte ungültige Verdichtung verwerfen. Für diesen Versuch keinen Beleg als bearbeitet markieren. E2 und E4 müssen auch nach einem Neustart abrufbar bleiben. Hat B vollständig versagt, sind alle vier offen. Ein Ersatzpfad darf den letzten gültigen Stand verwenden und die Lücke anzeigen.

### Messen, bevor ein weiteres Modell dazukommt

Für Entscheidung, Vision, Chat, freiwillige Sprache, Abruf, Reflexion, Verdichtung, Shutdown, Retries, Fehler und Abbruch je Auftrag erfassen: Grund, Kanal, Modellversion, Konfiguration, Versuch, zugeordnete Generation, Warteschlangenzeit, Eingabe, Bildanteil soweit bekannt, Ausgabe, Abbruchursache, Laufzeit und Annahme des Ergebnisses. Fehlende Nutzungswerte als unbekannt zählen. Ein später verworfener Aufruf kann trotzdem Rechenzeit verbraucht haben. Gemeinsame Anfragen nur einmal zur Gesamtlast addieren.

Ein kleines Hilfsmodell, ein größeres Vision-Modell oder dynamisches Laden kommen erst infrage, wenn ein Vergleich bei gleichen Szenen und Beobachtungen einen Vorteil zeigt. Kaltstart, residente Speichernutzung, Energie, Latenz bis zur Handlung und Qualität gemeinsam bewerten. Kein Modell muss für bloße Zeitfortschreibung oder eine laufende Körperbewegung ständig geladen sein.

## 13. Was der Mensch sehen und prüfen können muss

- **Start und Status.** Alpha 0.0.1, eindeutige Buildnummer, echter Git-Kurzstand, lokale Änderungen oder unbekannte Herkunft, Test- oder Normalprofil, Verbindung und aktive Weltrevision sofort sichtbar. Bei Modellwechsel auch den tatsächlich verwendeten Adapter anzeigen. Builddaten vor der Signatur einbetten. Kein Git zur Laufzeit voraussetzen. Selbstbezeichnung und technische Angaben getrennt darstellen. Bis zu einer freiwilligen Benennung und nach deren Rücknahme bleibt die Anzeige bei der Rolle „Agent“. Den Profilschlüssel nie als Anzeigenamen verwenden.
- **Beobachtung.** Freie Kamera mit WASD und Maus, optionaler eigener POV-Monitor, diskrete Anzeigen für Zustand, laufende Aktion und offene Absicht. Ein Gedankenfeld darf nur ausdrücklich veröffentlichte Selbstäußerungen zeigen. Keine privaten Modell-Zwischenschritte und keine erfundenen Fülltexte.
- **Eingabe.** Chat hat exklusiven Textfokus. Escape beendet zunächst Texteingabe oder Mausbindung. Pause und Stop bleiben klar erreichbar. Bei Fokusverlust Tastenstatus löschen. Kameraeingaben bewegen nie die Figur. Eine Nachricht ist keine Steuerberechtigung.
- **F3, Diagnose.** Geplanter Weg gestrichelt, gegangene Strecke durchgezogen, bestätigte Position, optionaler Zielmarker mit Herkunft, letzter Stillstand und Ursache. Richtungsauftrag ohne Ziel als Richtung darstellen. Keine fiktive Route. Abbruch und Abschluss sichtbar unterscheiden. Bei neuer Sitzung oder Revision alte aktive Darstellung entfernen.
- **F4, Geometrie.** Nur im Beobachterbild lokal begrenzte Collider, Navigationsflächen, Tragvolumen und tatsächlich gemessene Strahlen anzeigen. Geometrische Treffer, Bildaufnahme und Modellinterpretation getrennt benennen. Alter, Bildrate, Inferenzstatus und ausstehende Bestätigung sichtbar machen. Keine dauerhafte Geometrie im Level erzeugen.
- **Diagnoseexport.** Standardmäßig aggregierte Zahlen und Fehlerklassen. Keine Chattexte, Bilder, Selbstbezeichnungen, Profilkennungen, Objektbezeichnungen, persönlichen Pfade, Modellzugänge oder Profile. Detaillierte lokale Versuchsaufzeichnungen nur bewusst aktivieren, zeitlich begrenzen und vor Weitergabe prüfen. Ein defekter Diagnosespeicher darf keinen Chat doppelt auslösen.

Installationsverzeichnis und signierte Ressourcen sind schreibgeschützt zu behandeln. Modelle, temporäre Dateien, Bytecode, Shader- und Dienstcaches sowie Logs brauchen ausgewiesene, beschreibbare Orte. Auch reine Prüfroutinen vor und nach ihrem Lauf auf unveränderte Paketdateien testen. Nur selbst gestartete, eindeutig gebundene Prozesse beenden. Busy Host, veraltete PID und fehlender Speicherplatz führen zu einer klaren Meldung. Vor Updates getrennt bereitstellen, Integrität und Sicherung prüfen und einen Rückweg bereithalten. Keine automatische Änderung an Profil oder Welt beim Austausch der App.

<a name="versuch"></a>
## 14. Der erste vollständige Versuch

**Frage.** Kann der Agent eine Veränderung aus der eigenen Perspektive wahrnehmen, die Folge einer eigenen Handlung korrekt zuordnen und diese Erfahrung später nutzen, ohne einen Hinweis auf die Lösung zu bekommen?

### Aufbau und Ablauf

1. **Kontrollszene.** Vergleichbare Beleuchtung, kalibrierte Kamera und ein erreichbarer Gegenstand auf einem niedrigen Tisch. Für negative Fälle denselben Gegenstand fest konfigurieren, hinter eine Wand setzen oder die Ablage verstellen. Startposen und Blickrichtung je Variante festhalten. Die Testperson kennt die Variante. Der Modellkontext enthält keine Variantenkennung.
2. **Mechanik zuerst.** Ein ausdrücklich markierter Testtreiber liefert in einem wegwerfbaren Profil kontrollierte Vorschläge. Vor dem Kontakt, nach dem Kontakt, nach der Bewegung und nach erneuter Interaktion je Sensorbild und Ist-Zustand vergleichen. Während des Tragens bleibt der Gegenstand relativ zum Körper stabil. Nach dem Ablegen bleibt er in der Welt. Alte und neue Position auf freie bzw. blockierte Wege prüfen.
3. **Täuschung ausschließen.** Mit identischer Ausgangslage, Licht, Auflösung und eingefrorener Simulationszeit Beobachterkamera bewegen und Debug wechseln. Bei reproduzierbarem Renderer Pixel vergleichen. Bei zeitlichen Effekten vorab eine Toleranz aus unveränderten Kontrollbildern bestimmen. Zusätzlich im Test eine auffällige reine Debugmarke verwenden, die im Augenbild vollständig fehlen muss. Renderfarbe im echten Shader prüfen.
4. **Freier Lauf.** Neues leeres Profil, Testtreiber getrennt, echtes Augenbild an ein vorhandenes lokales Vision-Modell. Keine Beispielantwort, kein Hinweis auf das Objekt, kein Kommando, keine Vorgabe für Anrede oder Persönlichkeit. Sichtgelegenheiten, gewählte Vorschläge und tatsächlich ausgeführte Folgen separat protokollieren. Ein erfolgreiches Modell-HTTP-Ergebnis ohne akzeptierte Wahl genügt nicht.
5. **Folgeversuch.** Dieselbe Identität nach bestätigtem Stop fortsetzen. Dann in einer gesonderten Weltrevision eine Bedingung ändern. Das Modell erfährt davon über den nächsten echten Kontakt oder Blick. Mit einem frischen Vergleichsprofil, gleicher Konfiguration und mehreren dokumentierten Durchläufen prüfen, welche Abweichungen plausibel auf frühere Erfahrung zurückgehen.
6. **Auswertung.** Je Lauf beantworten, was sichtbar und erreichbar war, wer die Entscheidung traf, ob der Effekt eindeutig zugeordnet ist, was nach Restart erinnert wurde und welche Alternativerklärungen bleiben. Wenn nie eine freiwillige Interaktion auftritt, lautet der Befund „nicht beobachtet“. Keine nachträgliche Anweisung zum Aufheben und keine Umdeutung eines Testlaufs zur freien Wahl.

**Beispiel einer sauberen Interpretation.** Fünf Körpersegmente nach einer einzigen Modellwahl sind eine Wahl und fünf Ausführungsschritte. Eine Annäherung könnte aus räumlicher Nähe statt aus Neugier entstanden sein. Erst wenn die Sichtgelegenheiten und Alternativen vergleichbar sind, lohnt sich eine vorsichtige Hypothese. Auch dann gehört sie nicht als unveränderlicher Charakterzug ins nächste Profil.

## 15. Entwicklungsplan mit klaren Ausstiegspunkten

| Phase | Abzulieferndes Ergebnis | Voraussetzung für die nächste Phase |
|---|---|---|
| A · Vertrag und Projekt | Leeres Unity-Projekt, fixierte Versionen, Testdomäne, reproduzierbarer Build, Nachrichtenbeispiele, Vertragstest mit simuliertem Dienst, virtuelle Uhr und Negativfälle | Unbekanntes Schema, falsche Sitzung und fremdes Profil bleiben wirkungslos. Anwendung läuft ohne Modell und ohne Altinstallation. |
| B · Bewegung und Bilder | Ein Raum, validierter Spawn, Körper, Augenbild, Beobachter, Start/Pause/Stop, temporärer Pose-Checkpoint und einfache Wegdiagnose | Pose und Bild stimmen nach Drehung, Kollision und Pause überein. Kein Overlay im Sensorbild. |
| C · Reale Folge | Ein beweglicher Gegenstand, feste Variante, Tragvolumen, Ablage und Blockade mit Testtreiber | Positive und negative Folge aus Bild und Weltzustand nachweisbar. Unklarer Effekt sperrt Wiederholung. |
| D · Lebensdienst und Persistenz | Zustandskern, leeres Profil, optionale Selbstbezeichnung, Quellen, dauerhafte Journale, Wiederanlauf, offenes Vorhaben und Abgleich | Stop während Bewegung, verlorene Quittung, Neustart und geänderte Szene überstanden. Kein Phantomschritt. |
| E · Freie Modellentscheidung | Modelladapter, echte Vision, freiwilliger Chat, Kontextbudget, vollständige Betriebszähler | Mindestens ein vollständiger Zyklus von echtem Bild über eine freie, akzeptierte Entscheidung zur bestätigten Folge, danach eine neue Beobachtung. Die konkrete Wahl bleibt offen. |
| F · Alpha-Abnahme | Wiederholbarer Editor- und Player-Test, Kontrollvarianten, Ausfallbericht, sichtbare Version und Wiederherstellungsprobe | Alpha-Prüffälle aus Kapitel 16 mit Messwerten, offenen Grenzen und Freigabeentscheidung. Ein unbewiesenes Lernverhalten bleibt eine Forschungsfrage. |
| Später | Erweiterte Umgebungen, selbst verfasste Fertigkeiten, andere Weltfolgen oder verteilte Ausführung | Pro Experiment eine konkrete Hypothese und vergleichbare Ausgangslage. Kein Vorgriff auf Kosten der Alpha. |

**Erster Arbeitsauftrag an ein neues Team.** In A und B ausschließlich den kleinsten Raum mit realem Bild und unterbrechbarer Bewegung bauen. Ein Test muss das Bild nach einer Drehung von der Beobachteransicht unterscheiden. Ein zweiter muss mitten im Weg stoppen und die erreichte Pose ohne Zielvorgriff im temporären Checkpoint wiederfinden. Die Wiederherstellung nach Prozessverlust folgt in D. Wenn beides nicht zuverlässig gelingt, keine komplexe Welt, keinen zusätzlichen Modellrouter und keine neue Fähigkeit beginnen.

<a name="abnahme"></a>
## 16. Abnahme und Messplan

### Was ein Nachweis bedeutet

| Klasse | Ermöglicht eine Aussage über | Reicht nicht für |
|---|---|---|
| K · deterministischer Kern | Zustandsübergänge, Zeit, Schemas, Replay, Fehlerbehandlung | Grafik oder freiwillige Modellwahl |
| W · Unity mit Testtreiber | Physik, Sensoren, tatsächliches Bild und Weltfolge | Eigenständige Entscheidung |
| M · echte Modellanfrage | Transport, Verarbeitung eines echten Bildes, Antwortschema und Kosten | Erfolgreiche Einwirkung auf die Welt |
| L · geschlossener freier Lauf | Wahl, physische Konsequenz, nächste Wahrnehmung und nachvollziehbare Erinnerung | Allgemeine Persönlichkeit, Bewusstsein oder dauerhafte Stabilität |
| G · reale GUI und gebauter Player | Eingabe, Rendering, Leistung, Profiltrennung und Paketintegrität auf dem Zielgerät | Andere Hardware oder Geräte im LAN |
| H · eigener Hardwareversuch | Genau der geprüfte Gerätetyp, Dienstumfang, Last und Messzeitraum | Dauerbetrieb ohne entsprechenden Langzeitnachweis |

### Regressionen für den Neubau

Alle Zeilen sind **noch auszuführen**. T01–T20 und T22–T25 betreffen die Alpha. T21 bleibt als spätere Hardwareprüfung separat. Ein erfolgreicher Test mit kontrollierten Eingaben belegt nur die Mechanik. Beobachtungen aus freien Läufen getrennt ausweisen.

| ID | Klasse und Versuch | Erwartetes prüfbares Ergebnis |
|---|---|---|
| T01 | K/G · Frisches Profil, Test und Produktion, doppelte Öffnung | Keine alte Identität, keine fremden Episoden. Zweiter Schreiber abgewiesen. |
| T02 | W/G · Drehung, Gefälle, negative Koordinaten, Kamera während Bewegung | Bild, Vorwärtsrichtung, Fußpunkt und Messpose gehören zum selben Aufnahmezeitpunkt. |
| T03 | W · Gleiches Bild mit F3/F4, Blickwechsel des Beobachters, HUD und Chat | Keine Debugmarke im POV, keine neue Information im Modellkontext und keine Änderung an der Welt. |
| T04 | W · Dünne Wand, blockierte Ecke, versetzter Collider, unvollständiger Pfad | Kein Durchtritt, keine Ankunft, Blockade mit Ist-Strecke. Folgeauftrag in anderer Richtung bleibt möglich. |
| T05 | W · Zwei Etagen über derselben Grundfläche, Treppe und fehlender Übergang | Keine Deckendurchquerung, keine falsche Etage. Nur physisch erreichbare Verbindung nutzen. |
| T06 | W · Aufnahme, Bewegung, Drehung, freie Ablage | Vier Bildbelege und passende Weltzustände, kein doppeltes Objekt. Last und Kollision folgen dem Körper. |
| T07 | W · Fest, außer Reichweite, verdeckt, Zielwechsel während Inferenz, belegte Ablage | Keine unerlaubte Änderung. Bei blockierter Ablage bleibt der Gegenstand gehalten. Keine versteckte Eigenschaft im Ergebnis. |
| T08 | W/K · Pause mitten im Schritt, verspätete Antwort, Stop, Resume | Zeit eingefroren, bestätigte Pose erhalten, kein vorzeitiger Wegabschluss, keine veraltete Notiz oder Wirkung. |
| T09 | K/W · Im Beispiel aus Kapitel 9 einmal das Ergebnis, einmal nur die Quittung verlieren. Bei Pause und nach neuer Sitzung abgleichen. | `o32` hat genau einen Effekt. Folge 96 wird einmal verbucht. Eine neue Quittung schließt nur die Zustellung. Weder ein altes `propose` noch ein altes `ack` kann die Pause aufheben. |
| T10 | K/W · Absturz vor Ausführung, nach Ausführung vor Sicherung und nach Sicherung vor ACK | Nur nachweisbar gesicherter Zustand wird gültig. Unklare Fälle bleiben gesperrt. Replay ab Snapshot stimmt mit Vollwiedergabe überein. |
| T11 | G/W · Zweimal Play mit und ohne Domain Reload, Szene bearbeiten, Objekt umbenennen und duplizieren | Eine Verbindung und ein Satz Handler. Eindeutige IDs, neue Revision, kein Schreiben in Projektassets. |
| T12 | K/W · Falsche Sitzung, Generation, `base_seq`, Frame oder Pose, abgelaufene Frist, doppelte Schlüssel, abgebrochenes JSON, Anweisung im Chat oder auf Textur | Keine Wirkung durch ungültige Vorschläge oder Datentext. Gültiges Fenster ohne Körperwahl schließt ohne fingierte Folge. |
| T13 | K/M · 4.096er Grenzfall, Zählfunktion fehlt, Retry mit kleinerer Belegmenge, Neustart | Kein ungeprüftes Überschreiten. Fremde Referenz entwertet den Versuch. Offene Belege bleiben nach Neustart erhalten, auch wenn ihre Weltfolge bereits quittiert ist. |
| T14 | K/L · Sprecherwechsel, gleicher Satz in zwei Kanälen, ähnlich beschriebene unterschiedliche Orte | Kein Rollenwechsel im Gedächtnis, keine doppelte technische Zustellung, keine Löschung unterschiedlicher Belege. |
| T15 | K/L · Modell aus, Welt aus, Lebensdienst aus, Modell während Anfrage wechseln | Ohne Modell nur bereits akzeptierte sichere Bewegung und gültige Zeitintervalle. Ohne Welt oder Lebensdienst Stillstand. Kein Identitätswechsel und keine verspätete Wirkung. |
| T16 | M/L · Echtes Vision-Modell mit Testtreiber aus, dieselbe Szene mit und ohne Erinnerungsabruf | Herkunft jedes Vorschlags belegt. Stille und ausbleibende Interaktion bleiben zulässige Ergebnisse. |
| T17 | G · Chatfokus, Escape, Mausbindung, Pause, Fokusverlust, zwei Fenster | Keine Bewegung durch Texteingabe, kein hängender Tastenzustand, keine fremden Eingriffe. |
| T18 | K/G · Speicher voll, beschädigter Snapshot, falsche Schemaversion, App-Update | Lesbare Sicherung erhalten, kein stiller Reset, keine Mutation signierter Dateien vor oder nach Start und Diagnose. |
| T19 | W/G · Detaillierte Renderobjekte bei gleichbleibenden Collidern, dann komplexere Physik bei gleichem Bild | Beide Kosten getrennt sichtbar. Überlast erzeugt eine Diagnose und keine stillen Kollisionslücken. |
| T20 | K/G · Viele Schritte und Neustarts mit reproduzierbaren Eingaben | Warteschlangen, Logs, Datenbank, native Speicherbelegung und abgeleitete Indizes werden gemessen. Unbegrenztes Wachstum bleibt ein Befund. |
| T22 | K/G · Leeres Profil ohne Namensvorgabe starten. Fremdanrede und Zitat einspielen. Im isolierten Vertragstest eine freiwillige eigene Selbstbezeichnung, Wiederzustellung, Neustart, Modellwechsel, eigene Revision und Rücknahme prüfen. | Zunächst und nach Rücknahme nur die Rollenanzeige. Nur eindeutige Eigenbelege erzeugen je eine neue Version. Keine Änderung durch Duplikat, Anrede, Neustart oder Modellwechsel. Derselbe Profilschlüssel bleibt erhalten. Auch ein dauerhaft namenloser freier Lauf besteht. |
| T23 | K/W · Falsche Protokollversion, konkurrierende Profilbindung, Wechsel der Weltrevision, Rückkehr zu einer Sicherung und gleich nummerierte Folgen aus zwei Linien | Handshake bei Konflikt gesperrt. Dieselbe Linie setzt die Sequenz ohne Reset fort. Neue Linien verwechseln keine Belege, alte Vorschläge bleiben ungültig. |
| T24 | K/W · Verbindung vor und nach dauerhafter Sicherung eines Intervalls verlieren. Uhr verstellen, mit Pause neu verbinden und Vollreplay vergleichen. | Offline keine Entwicklung. Aus 18.200 bis 18.400 ms werden bei bestätigter Folge genau 200 ms, sonst keine zusätzliche Zeit. Zustand und Zeit stimmen auch ab Snapshot. Pause bleibt bestehen. |
| T25 | K/W · Identischen Vorschlag zweimal, veränderten Vorschlag mit derselben ID, Lücke in der Reihenfolge und widersprüchlichen Folgeinhalt einspeisen | Erster gültiger Auftrag wirkt höchstens einmal. Duplikat liefert nur Status. Bei Konflikt oder Lücke keine weitere Ausführung vor Klärung. Keine Quittung für unbekannte Daten. |

**Zuordnung zum Protokoll.** T01 und T23 prüfen Bindung und Handshake. T02, T03, T07 und T12 prüfen Aufnahme und Entscheidungsfenster. T04–T08 prüfen die Ausführung. T09, T10, T24 und T25 prüfen Dauerhaftigkeit, Quittung und Wiederherstellung. T11 und T15 prüfen Unterbrechungen. T13, T14 und T22 prüfen die getrennte Verarbeitung im Lebensdienst. Bei T22 sind künstliche Eingaben nur im isolierten Test erlaubt. Im freien Versuch gibt es keinen Namensauftrag.

### Späterer Nachweis außerhalb der Alpha

| ID | Klasse und Versuch | Erwartetes prüfbares Ergebnis |
|---|---|---|
| T21 | H · Späterer getrennter Rechner, unterschiedliche Uhren, Paketverlust und Neuverbindung | Fristen bleiben lokal. Kein doppelter Effekt. |

### Mindestinhalt jedes Versuchsberichts

- **Aufbau** mit Build und Git-Stand, Editor oder Player, Betriebssystem, Renderpfad, Gerät, Modell und Adapter, effektives Kontextfenster, Versuchsvariante, Testprofilklasse, Seed soweit unterstützt und Dauer. Keine privaten Identifikatoren.
- **Reaktion** mit Median und p95 für Framezeit, Sensoraufnahme bis Bildverfügbarkeit, Bildalter bei Annahme, Planung, Entscheidung bis sichtbare Folge, Pause bis Stillstand und Neustart bis zur ersten gültigen Aufnahme. Kalt und warm trennen. Stichprobengröße und Ausreißer mit Ursache angeben.
- **Ressourcen** mit CPU- und GPU-Zeit, Allokationen, Spitzen- und Dauerspeicher, Readback-Rückstau, verworfene Bilder, wartende Operationen, Speicherwachstum pro simulierter Stunde und pro Sitzung. Hardware und Messmethode mitliefern.
- **Verhalten** mit Wahlursprung und Zielquelle, Sichtgelegenheiten, Versuche, bestätigte Veränderungen, geprüfte Wirkungslosigkeit, ungeklärte Vorgänge, beobachtete Wiederaufnahme einer Absicht, belegte und unbelegte Aussagen. Keine dieser Zahlen als Belohnung zurückspielen.
- **Fehler** mit getrennten Zählern für Transport, Modellabbruch, volles Kontextfenster, ungültiges Schema, abgelaufene Bindung, physische Blockade, gesperrte Speicherung und fehlende Quittung. Rohtext oder Bilder nur in einem bewusst freigegebenen lokalen Versuch.

Die Integritätskriterien sind hart. Ein nachgewiesener doppelter Effekt, Profilübergriff, Debugleck, Phantomweg oder eine unbemerkte Änderung der Quelle blockiert die Freigabe. Leistungsziele erst auf einem benannten Referenzgerät mit Basismessung festlegen, dann vor dem Vergleich einfrieren. Kein Mindestanteil von Modellaufrufen, Wortmeldungen oder erfolgreichen Objektversuchen. Ein langer beschleunigter Test ersetzt keinen realen Dauerlauf.

## 17. Entscheidungen, die bewusst offenbleiben

1. **Welche Wirkung soll nach dem Gegenstand folgen?** Eine einfache Tür wäre aufschlussreich, weil sie Sicht und Weg verändert. Erst beginnen, wenn die allgemeine Interaktion einschließlich verlorener Antworten zuverlässig ist.
2. **Wann ist eine wiederkehrende Erfahrung eine Fertigkeit?** Zunächst Episoden und Gegenbeispiele anzeigen. Eine selbst formulierte, widerrufbare Regel nur prüfen, wenn sie im Vergleich zu bloßem Erinnern einen beobachtbaren Vorteil bringt.
3. **Braucht der Lebensdienst eigene Hardware?** Erst den Desktop messen. Später kann ein unabhängiger Dienst auf einem Raspberry Pi laufen, während Unity und gegebenenfalls das Modell auf einem anderen Rechner bleiben. Dafür Energie, Wärme, Latenz, Netzwerkunterbrechungen und Wiederanlauf am Gerät prüfen. [Unity nennt Embedded Linux auf ARM im Zusammenhang mit Unity Industry und Support auf Anfrage][pi]. Daraus folgt keine pauschale Pi-Player-Freigabe. Ein separater Dienst ohne Unity ist eine eigene technische und lizenzielle Frage. Eine während getrennter Welt weiterlaufende Lebenszeit wäre dann gesondert zu entscheiden. Sie ist kein Bestandteil der Alpha.
4. **Was darf einen Weltwechsel überdauern?** Für die Alpha bleiben der Profilschlüssel und freiwillig belegte Selbstbezeichnungen beim Fortsetzen desselben Profils stabil. Objekt- und Ortswissen ist an Welt und Revision gebunden. Zugriff auf Erfahrungen aus einer anderen Welt bleibt gesperrt. Ein späterer Austausch verlangt eine eigene Entscheidung.
5. **Was muss ein eigenständiger Player können?** Erst klären, ob Menschen außerhalb des Editors tatsächlich bauen wollen. Bis dahin genügen der Editor zum Bauen und ein eigenständig testbarer Player zum Beobachten. Kein zweiter Editor auf Verdacht.

**Erfolg der Alpha.** Ein neues Team kann eine kleine Welt anlegen, die Figur aus deren eigener Sicht entscheiden lassen, eine tatsächliche Folge beweisen, einen Fehler reproduzieren und nach einem Neustart erklären, welche Erfahrung belegt ist und woher sie stammt. Alles Weitere ist ein eigener Versuch.

<a name="quellen"></a>
## 18. Quellen und Prüfpunkte

### Historische Primärbelege

Die Commit-Links in Kapitel 2 verweisen auf die jeweiligen Änderungen. Die folgenden Quell- und Testverweise sind auf die historische Basis festgesetzt. Sie dienen zum Nachprüfen der beschriebenen Probleme. Die komplett neue Umsetzung soll anhand der obigen Verträge und Akzeptanzfälle entstehen.

| Fragestellung | Nachprüfbare Stellen |
|---|---|
| Wer hat was gewählt? | [Entscheidungszuordnung][attribution], [Kontrollpfade][audit], [Autonomie- und Abbruchtests][autotests] |
| Wo endet der alte Speichervertrag? | [Übergabe im Modellclient][brain], [temporäre Zurückstellung][deferred], [Slot- und ID-Grenzfälle][slot], [konkurrierende Schreiber][writers] |
| Welche Trennungen sind für Erinnerung und Chat wichtig? | [Werkzeugvertrag und Quellen][tools], [Ähnlichkeit und Herkunft][memory], [Kanaldiagnose][channels], [Dialogtests][chat] |
| Wie wurde eine reale Wirkung überprüft? | [Abgleich und Abbruch][bridge], [Objektwirkung][items], [verspätete Antworten][late], [visuelle Regressionen][visual], [Pixelprüfung][pixel] |
| Wie wurden Karte und Installation geschützt? | [Geometriegrenzen][geo], [Observer-Diagnose][debug], [Paketabnahme][pack], [native Szenen und Grenzen][native] |

Die Mac-Messwerte, die einzelne HTTP-Antwort und die Gesamtanzahl fehlgeschlagener Übergaben stammen aus aggregierten Projektmeldungen. Die verlinkten Tests prüfen zugehörige Fehlerfälle und belegen keine erneute Ausführung dieser Betriebsmessungen. Die Zahlen in Kapitel 2 sind historische Vergleichswerte. Persönliche Protokolle, Szenen und Einzelgespräche sind hier nicht enthalten.

### Externe Grundlagen

Die folgenden Handbücher beschreiben Fähigkeiten und Einschränkungen der jeweils verlinkten Versionen. Die Wahl der Körpersteuerung, die Kanalgrenzen, das Speicherprotokoll, der Offline-Stillstand und die Abnahmekriterien sind eigene Entwurfsentscheidungen. Editor-, Paket- und Hardwarekompatibilität müssen am gewählten Build bestätigt werden.

- **Unity.** [LTS und Support][lts], [Szenen][scene], [Game View und Play Mode][game], [Domain Reload][play], [Editor-Ereignisse][editor], [Prefabs][prefab], [ProBuilder][pro] und [Terrain][terrain].
- **Bild und Körper.** [Koordinaten][coord], [Kameraziel][rt], [GPU-Auslesen][read], [CharacterController][move], [Rigidbody][rb], [Raycast][physics] und [Physik-Synchronisation][sync].
- **Navigation und Betrieb.** [AI Navigation][nav], [Pfadstatus][navpath], [Punktprojektion][sample], [dynamische Hindernisse][navobs], [Zeitskalierung][runtime], [persistenter Speicherort][persistent] und [Systemanforderungen einschließlich Embedded Linux][pi].
- **Inspiration.** [Pino Brain][pino] und [How Pino works][facts] sind öffentliche Projektbeschreibungen. [Hermes Skills][hermes], [Skill-Verwaltung][hm] und [Hintergrundprüfung][hr] beschreiben ein anderes System. Dessen Hauptzweig ist veränderlich. Diese Links sind weder Laufzeitabhängigkeiten noch Betriebsanweisungen.

[basis]: https://github.com/mrstrxnge/BlenderMind/tree/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10
[foundation]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/docs/FOUNDATION.md
[audit]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/docs/AUTONOMY_AUDIT.md
[self]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/docs/SELF_MODEL.md
[cc39702]: https://github.com/mrstrxnge/BlenderMind/commit/cc397023c226daa17ade3a990dadef686cd2bb7a
[d2af7dd]: https://github.com/mrstrxnge/BlenderMind/commit/d2af7dd439b59f2279a80d333ab43cac0ede22c9
[4c2777e]: https://github.com/mrstrxnge/BlenderMind/commit/4c2777e13642ea246e6b306b1dec659c075d0a01
[4e0c23b]: https://github.com/mrstrxnge/BlenderMind/commit/4e0c23b71f344eca19a0f0da198e914d999b2382
[e97bb6e]: https://github.com/mrstrxnge/BlenderMind/commit/e97bb6e7f9455e48903ab1a751d5d56fab94afe2
[846a558]: https://github.com/mrstrxnge/BlenderMind/commit/846a558d047fb3eae52358a27b921e2e04227f44
[d3dd945]: https://github.com/mrstrxnge/BlenderMind/commit/d3dd94596913466ae29885f9efdc4b1c2feeca47
[63ee779]: https://github.com/mrstrxnge/BlenderMind/commit/63ee7791ee8b04a402f72a368d1433149dd6b57c
[bf52d23]: https://github.com/mrstrxnge/BlenderMind/commit/bf52d23bcf6d0f4135f17f65db5dfe3189cbd384
[4b3cbfb]: https://github.com/mrstrxnge/BlenderMind/commit/4b3cbfbbb71a9aaeb88e4f547a2b0da3cfc9aed2
[b32f6f4]: https://github.com/mrstrxnge/BlenderMind/commit/b32f6f4f279d88421500c9a167ab90c09d271af6
[779a528]: https://github.com/mrstrxnge/BlenderMind/commit/779a528ce33ad941eeb902381cde0e9261e7ce6f
[a450241]: https://github.com/mrstrxnge/BlenderMind/commit/a4502417c881a3814a4081541dfbf7c33b55ce7f
[19ddd86]: https://github.com/mrstrxnge/BlenderMind/commit/19ddd8632ceb02cd3e384a3931e66ef93448deea
[cf6fffc]: https://github.com/mrstrxnge/BlenderMind/commit/cf6fffcc2bb2565519c943e033a5a66c25318dac
[517e6ef]: https://github.com/mrstrxnge/BlenderMind/commit/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10
[lab]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/docs/CORE_PERFORMANCE.md
[resident]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/docs/RESIDENT_AGENCY.md
[slot]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_handoff_slot.py
[native]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/docs/NATIVE_LIVE.md
[facts]: https://pinos.world/facts
[pino]: https://pinos.world/brain
[lts]: https://unity.com/releases/unity-6/support
[scene]: https://docs.unity3d.com/6000.0/Documentation/Manual/CreatingScenes.html
[pro]: https://docs.unity.com/en-us/engine/6000.0/manual/packages-list/packages-all/pack-safe/com-unity-probuilder
[terrain]: https://docs.unity.com/en-us/engine/6000.0/manual/creating-environments/script-terrain/terrain-using-terrains
[prefab]: https://docs.unity3d.com/6000.0/Documentation/Manual/Prefabs.html
[game]: https://docs.unity3d.com/6000.0/Documentation/Manual/GameView.html
[editor]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/EditorApplication-playModeStateChanged.html
[play]: https://docs.unity.com/en-us/engine/6000.0/manual/programming-environment/code-reload-serialization/code-reloading-editor/domain-reloading
[coord]: https://docs.unity3d.com/6000.0/Documentation/Manual/QuaternionAndEulerRotationsInUnity.html
[move]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/CharacterController.Move.html
[rt]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Camera-targetTexture.html
[read]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Rendering.AsyncGPUReadback.html
[nav]: https://docs.unity3d.com/6000.0/Documentation/Manual/com.unity.ai.navigation.html
[sample]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AI.NavMesh.SamplePosition.html
[navpath]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/AI.NavMesh.CalculatePath.html
[navobs]: https://docs.unity3d.com/Packages/com.unity.ai.navigation@2.0/manual/AboutObstacles.html
[sync]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Physics.SyncTransforms.html
[physics]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Physics.Raycast.html
[rb]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Rigidbody-isKinematic.html
[runtime]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Time-timeScale.html
[persistent]: https://docs.unity3d.com/6000.0/Documentation/ScriptReference/Application-persistentDataPath.html
[channels]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_phase1.py
[chat]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_chatdebug.py
[hermes]: https://hermes-agent.nousresearch.com/docs/user-guide/features/skills
[hm]: https://github.com/NousResearch/hermes-agent/blob/main/tools/skill_manager_tool.py
[hr]: https://github.com/NousResearch/hermes-agent/blob/main/agent/background_review.py
[deferred]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/agent/contextmem.py
[pi]: https://docs.unity.com/en-us/engine/6000.3/manual/get-started/install-and-upgrade/getting-started-installing-unity/system-requirements
[attribution]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/agent/decisionaudit.py
[autotests]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_autonomy.py
[brain]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/agent/brain.py
[writers]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_journal_writers.py
[tools]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_resident_tools.py
[memory]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_memorypolicy.py
[bridge]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/agent/native_link.py
[items]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/agent/native_items.py
[late]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_native_bridge.py
[visual]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_native_blender.py
[pixel]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/native_item_pixels.py
[geo]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/agent/native_terrain.py
[debug]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/tests/test_native_debug.py
[pack]: https://github.com/mrstrxnge/BlenderMind/blob/517e6ef5dca799f71bdb84e2b7b5fdadd429cd10/docs/MAC_PACKAGING_ACCEPTANCE.md
