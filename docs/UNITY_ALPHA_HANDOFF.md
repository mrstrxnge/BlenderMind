# Lila in Unity · Handoff für Alpha 0.0.1

**Produktauftrag und technische Spezifikation für einen Neubeginn**

Dokumentstand 1 · Historischer Bezug [BlenderMind bis 517e6ef][basis] · Zielplattform der ersten Experimente ist der lokale Desktop.

> **Entwurf für ein neues Projekt.** In diesem Stand existieren weder ein Unity-Prototyp noch ein Unity-Spielstand. Alle Messergebnisse unten stammen aus dem Vorgänger. Alle Vertragsbeispiele sind neu entworfen und synthetisch.

## 1. Was wir herausfinden wollen

Ein Mensch öffnet eine einfache Szene, sieht Lila und kann die Welt aus einer anderen Perspektive betrachten. Auf einem niedrigen Tisch steht ein kleiner Gegenstand. Lila mag hinsehen, vorbeigehen, innehalten, etwas sagen oder versuchen, mit dem Gegenstand zu interagieren. Der interessanteste Moment ist der danach. Was hat sich für sie tatsächlich verändert? Woran kann sie sich später erinnern? Wie verhält sie sich, wenn dieselbe Handlung unter anderen Umständen nicht mehr gelingt?

**Die erste Alpha ist eine Experimentier- und Lernplattform.** Sie soll zeigen, ob aus einer eigenen Perspektive, nachvollziehbaren körperlichen Folgen und wieder zugänglicher Erfahrung ein zusammenhängendes Verhalten entsteht. Ein vorgeführtes Aufheben beweist nur die Mechanik. Auch ein Abend ohne Aufheben kann ein gültiger Versuch sein. Wir wollen erklären können, welche Gelegenheit Lila hatte, was das Modell wählte, was der Körper tat und was davon belegt ist.

Daraus folgen drei Entscheidungen für den ersten Bauabschnitt.

1. **Eine Welt in Unity.** Menschen bauen im Unity Editor. Lila und Beobachter teilen dieselbe laufende Szene mit getrennten Kameras. In der ersten Spielversion gibt es keinen zweiten Karteneditor.
2. **Eine fortsetzbare Identität.** Ein neu geschriebener Lebensdienst führt innere Zustände, Absichten und Erinnerungen. Modelle liefern begrenzte Vorschläge. Ein Modellwechsel erzeugt keine neue Lila. Während eines Ausfalls entstehen keine erfundenen Erfahrungen.
3. **Ein kleiner, überprüfbarer Versuch.** Erst Raum, Körper, Bild, Gegenstand, Pause und Neustart. Danach echte freie Entscheidungen mit einem lokalen Vision-Modell. Langzeitbetrieb, Raspberry Pi, mehrere Welten und selbst geschriebene Fertigkeiten müssen ihren Nutzen später belegen.

**Lesepfade.** Die [Chronologie](#geschichte) erklärt, wie die Anforderungen entstanden sind. Für Produkt und Weltbau genügen zunächst [Entscheidungen](#entscheidungen), [Bauen](#bauen) und [erster Versuch](#versuch). Für die Implementierung mit [Zuständigkeiten](#grenzen), [Protokoll](#protokoll) und [Speicherung](#speicher) beginnen. Für die Abnahme direkt zur [Testmatrix](#abnahme). Die [Quellen](#quellen) unterscheiden historische Belege und externe technische Grundlagen.

### Begriffe, die nicht vermischt werden dürfen

| Begriff | Bedeutung |
|---|---|
| Lila | Eine fortlaufende, simulierte Bewohnerin mit Körper, begrenzter Sicht und einem eigenen Profil. Keine Behauptung über Bewusstsein. |
| Weltentwurf | Explizit gespeicherte Szene mit ihren Assets, gültigen Ausgangspositionen und Regeln. |
| Weltzustand | Die zur Laufzeit tatsächlich erreichte Pose und die veränderlichen Zustände der Dinge in genau dieser Weltrevision. |
| Beobachtung | Eine Aufnahme mit Messzeit, Pose, Sichtbedingungen und begrenzter Gültigkeit. Ein Modell kann sie falsch deuten. |
| Absicht | Ein von Lila gewählter, widerrufbarer Zusammenhang zwischen Entscheidungen. Eine Absicht kann offen bleiben. |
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
| [Labor mit einer Bewohnerin][lab] | 10.000 synthetische Schritte, Median 1,485 ms, p95 5,811 ms. Vollständiges Replay und Replay ab Snapshot stimmten überein. Keine Kollision oder Ankunft außerhalb der geprüften Toleranz. | Deterministischer Laborcontroller in einer kleinen Testwelt. Keine Aussage über Vision, Modellverhalten oder 24 Stunden Betrieb. |
| [Simulierter Live-Langlauf][resident] | Vier Sitzungen mit insgesamt 400 Entscheidungen, 760 simulierten Entscheidungsaufrufen und 360 Abfragen. Pause, Stop, Wiederanlauf und volle Archive wurden geprüft. | Platzhalterbilder und simulierte Inferenz. Der Zähler erfasste nicht alle Hintergrundkanäle. |
| [Kontextregression][slot] und aggregierte frühere Betriebsdiagnose | 11 von 11 Übergaben endeten im Ersatzpfad, 21 von 21 protokollierten Versuchen wurden abgeschnitten. 3.036 + 1.060 und 3.380 + 716 ergeben jeweils 4.096 Tokens. | Die Zahlen benennen einen konkreten Engpass des damaligen Servers. Keine allgemeine Kontextgröße für künftige Modelle. |
| [Dichter synthetischer Boden][native] | 591.361 Punkte, 1.179.648 Dreiecke. Nach der Überarbeitung etwa 5,17 s Projektion und 20,94 s bis zum abgeschlossenen Hintergrundtest. Größter Kindprozess rund 1.448 MiB RSS einschließlich Fixture-Erzeugung im Messfenster. | Anderer Rechner und anderer Szeneninhalt als beim Mac-Test. Kein direkter Leistungsvergleich. |
| Lokale Mac-Abnahme, aggregiert | Projektion einer realen Szene mit rund 1,37 Mio. Dreiecken in 1,24 s, Startposition gültig. 8/8 native Regressionen bestanden. Die vorherige App wurde gesichert und ersetzt. | Historisches Abnahmeprotokoll ohne Veröffentlichung der Szene. Keine Unity-Messung. |
| Lokaler Modellserver, aggregiert | Nach einem früheren SIGSEGV bei Bildanfragen lieferte ein gesonderter echter Bildrequest HTTP 200 nach etwa 0,24 s. | Erreichbarer Modellpfad für eine Anfrage. Weder dauerhafte Stabilität noch eine freie Qwen-Entscheidung in der laufenden Welt sind damit abgenommen. |

<a name="entscheidungen"></a>
## 3. Entscheidungslog für den Neustart

| Entscheidung | Warum sie gilt | Was wir bewusst zurücklassen |
|---|---|---|
| Neues Projekt mit einem unterstützten Unity-6-LTS-Editor | Die Auswahl beruht auf gewünschtem Editor, Ökosystem und Community. Die konkrete Patchversion samt Paketmatrix wird beim Start verifiziert und fixiert. | Kein paralleler Godot-Zweig, keine allgemeine Behauptung über die Überlegenheit einer Engine. |
| Native Unity-Szene als kreative Quelle | Szene, Inspector und Prefabs erlauben schnelle Varianten mit sofort prüfbaren Folgen. | SceneKit, Blender als Laufzeit, USDZ-/GLTF-Brücken, generierte Zwischenwelten, selbst gebaute Kartenkonverter und Launcher-Ketten. |
| C# besitzt die physische Welt, ein eigenständiger Dienst das innere Leben | Die Welt kann ohne Modell auf Kollisionen reagieren. Der Lebensdienst bleibt ohne Engine testbar. | Kein Import alter Python-Module, keine nachgebaute Verzeichnis-IPC, keine Swift-Prozessverwaltung als Vorgabe. |
| Frische Identität und überprüfbare Erinnerung | Ein systematischer Neuanfang braucht einen bekannten Ausgangszustand. | Alte Profile, Charaktervorgaben, gelernte Texte, Promptketten, Notizdateien und nicht belegte Erinnerungen. |
| Eine allgemeine Interaktion | Die Welt entscheidet, ob etwas geschieht. Lila lernt die Wirkung über reale Folgen kennen. | Objektlisten im Prompt, verratene Fähigkeiten, Befehle für Aufheben oder Ablegen, Questmarker, Punkte und Motivationsskripte. |
| Kleine lokale Experimente vor Verteilung | Kosten, Qualität und Verhalten werden zusammen beobachtet. | 24/7 als Abnahmepflicht, Pi als Mindesthardware, frühzeitiges Modellrouting und künstliche Quoten für Entscheidungen. |

**Clean-Room-Regel.** Eine neue Arbeitsumgebung beginnt mit diesem Papier, eigenen synthetischen Szenen und leeren Profilen. Anforderungen und Gegenbeispiele dürfen neu als Tests formuliert werden. Historische Dateien, Datenbanktabellen, Prompts, Assets, Gewichte und Implementierungsdetails werden nicht in das Projekt kopiert. Für jedes spätere Asset und Modell Herkunft, Lizenz, Version und Verwendungsrecht gesondert prüfen. Dies ist eine technische Trennregel, kein juristisches Gutachten.

Die öffentlichen Beschreibungen von [Pinos Entscheidungen][facts] und [offenen Vorhaben][pino] aus dem Umfeld von 3eyes dienen als Inspiration für die Trennung von Modellwahl und Weltfolge. Die eigene Alpha übernimmt weder eine Figurenbeschreibung noch Pinos Tätigkeiten, Regeln oder Innentexte. Selbst ein leerer Profilstart beseitigt die Vorprägung eines Sprachmodells nicht.

<a name="grenzen"></a>
## 4. Zuständigkeiten und Vertrauensgrenzen

Die folgenden Kapitel definieren **neues Soll**. „Muss“ bezeichnet eine überprüfbare Eigenschaft der Alpha. Konkrete Datenfelder und Technikwahlen sind ein erster gemeinsamer Entwurf und benötigen vor ihrer Umsetzung einen Vertragstest.

~~~text
Editor und Szenenprüfung  →  gespeicherte Weltrevision
                                    ↓
Beobachter ← Diagnose ← Unity / Welt und Körper ← begrenzte Operation
                              ↓                           ↑
                     POV und Ergebnis            Prüfung der Absicht
                              ↓                           ↑
                       lokaler Kanal ↔ Lebensdienst ↔ Modelladapter
                              ↓             ↓
                    Weltjournal       Episoden und offene Vorhaben
~~~

| Eigentümer | Darf entscheiden bzw. schreiben | Darf niemals |
|---|---|---|
| Unity-Welt | Collider, Physik, zulässige Effekte, Objektbesitz, tatsächliche Pose, Weltrevision und persistente Weltfolgen | Absichten erfinden, einen ausgebliebenen Effekt als Erfolg melden oder geheime Eigenschaften zum Modell durchreichen |
| Körpercontroller in C# | Einen akzeptierten Bewegungsauftrag ausführen, bei Gefahr bremsen, reale Fortschritte melden | Das Ziel aus Neugier ersetzen, zum Sollpunkt springen oder das Modell pro Frame aufrufen |
| Lebensdienst | Simulationszeit fortschreiben, Körpersignale und Stimmung ableiten, Vorhaben und Evidenz führen, Modellbedarf beurteilen | Verdeckte Weltdaten lesen, Physikerfolg vorwegnehmen oder bei Ausfall eine Ersatzerzählung erzeugen |
| Modelladapter | Einen begrenzten Kontext in das gewählte lokale Modellformat übersetzen, Antworten und Nutzung messen | Welt, Profil oder Dateien selbst verändern, Prozessbefehle ausgeben oder beliebige Werkzeuge ausführen |
| Beobachter und Editor | Kamera bewegen, Chat senden, pausieren, Diagnose betrachten, Entwurf bewusst bearbeiten | Sich durch Kamerabewegung in Lilas Sicht einschreiben oder als Modellentscheidung protokolliert werden |

**Empfohlener Zuschnitt.** C#-Komponenten für Welt, Körper, Messung und Beobachter getrennt halten. Editor-Validierung in eine Editor-Assembly legen. Für den Lebensdienst zunächst einen lokalen, separat startbaren Prozess mit reinem Zustandskern und kleinen Adaptern für Speicher, Uhr und Modell vorsehen. Sprache frei wählen, auch eine neue Python-Implementierung wäre möglich. Der Vertrag ist sprachneutral. Kein Unity-Objekt verlässt den Hauptthread. Hintergrundarbeit erhält unveränderliche Datenkopien. Ein Prozessabsturz darf den Editor nicht blockieren.

Der Lebensdienst besitzt die Identität. Ein Modellwechsel beendet die alte Anfragegeneration, zeichnet Modell und Konfiguration am jeweiligen Vorschlag auf und verwendet denselben bestätigten Zustand. Wiederholte Startversuche dürfen pro Profil nur einen aktiven Schreiber und pro Körper nur eine aktive Steuerverbindung ergeben.

<a name="bauen"></a>
## 5. Wie Menschen eine Welt bauen und verändern

### Erster Arbeitsablauf

1. Ein neues Projekt mit der gewählten [Unity-6-LTS-Version][lts] anlegen. Editor-Patch, Renderpipeline, AI Navigation, ProBuilder und Paketauflösung dokumentieren. Die verlinkten 6000.0- und 6000.3-Handbücher sind Prüfgrundlagen. Die tatsächlich gewählten Versionen müssen zusammen funktionieren.
2. Eine [Szene][scene] als `.unity` speichern. Mit einfachen Primitiven oder [ProBuilder][pro] einen Boden, zwei Wände, eine offene Seite und einen niedrigen Tisch modellieren. Ein eigener Außenversuch mit [Terrain][terrain] folgt erst nach der Raumabnahme. Blender bleibt optionales Werkzeug für Einzelassets.
3. Ein [Prefab][prefab] für den Körper und eines für einen kleinen Gegenstand anlegen. Die Ausgangsposition der Figur liegt mit den Füßen auf einem tragfähigen Boden. Prüfen, dass Kapsel, Augen und mögliche Tragposition frei sind. Beobachterkamera und Licht separat anlegen.
4. Im Inspector eine einfache Eigenschaft **Beweglich** an der Gegenstandsinstanz aktivieren. Eine zweite, visuell gleiche Instanz fest lassen. Beide haben sinnvolle Collider. Keine Beschriftung, Farbe oder sichtbare Hilfsmarkierung verrät der Figur den Unterschied. Eine Szenenprüfung erklärt ungültige Konfigurationen vor dem Start.
5. In der Scene View prüfen, in der Game View beobachten. Ein frisches Testprofil auswählen. Play starten, Bewegungen und Bilder überprüfen, Pause auslösen, kontrolliert beenden. Danach erst den Tisch umstellen und den Entwurf speichern. Beim nächsten Start die neue Revision validieren.

### Drei getrennte Speicherentscheidungen

| Bedienhandlung | Was dauerhaft werden darf | Was ausgeschlossen bleibt |
|---|---|---|
| Szene im Edit Mode speichern | Vom Menschen gewählte Ausgangsgeometrie, Licht, Materialien, Regeln und stabile Instanzkennungen | Laufende Figur, Chat, private Notizen, getragener Gegenstand als ungewollter Prefab-Override |
| Spielstand sichern | Bestätigte Körperpose, Objektzustände, gemeinsame Sequenz und zugehörige Revision | Überschreiben der `.unity`-Quelle oder ihrer Assetdateien |
| Profil sichern | Eigene Episoden, offene Vorhaben, innere Zustände, letzte verarbeitete Weltsequenz | Freigabe aller Objekte, Debugdaten oder Testentscheidungen für ein anderes Profil |

Im [Play Mode][game] sind Änderungen an laufenden Szenenobjekten normalerweise temporär. Datei- und Asset-Schreibzugriffe sind eine gesonderte Grenze. Deshalb keinerlei automatisches Anwenden von Prefab-Overrides oder Schreiben in gemeinsame Projektassets. `Pause` innerhalb der Simulation, Editor-Pause und Verlassen des Play Mode sind verschiedene Ereignisse. Der Alpha-Weg zum Bauen führt über geordneten Stop und Edit Mode. Ein Standalone-Player enthält diesen Editor nicht. Kein Versprechen eines nahtlosen Laufzeiteditors.

Die Editor-Integration beobachtet [Play-Mode-Wechsel][editor]. Bei deaktiviertem [Domain Reload][play] können statische Werte und Abonnements weiterleben. Jede Sitzung setzt Registrierungen, Warteschlangen, Capture-Handles und alte Verbindungen explizit zurück. Auch bei deaktiviertem Reload zwei Starts hintereinander testen. Ein harter Abbruch kann den letzten Callback verhindern. Wiederherstellung muss ohne ihn funktionieren.

### Identität und Revision

- Welt-ID und Instanz-ID sind interne, persistente Kennungen. Namen, Koordinaten und temporäre Unity-Instanznummern sind keine Identität. Prefab-Definition und platzierte Instanz unterscheiden. Duplizieren erzeugt eine neue Instanz-ID, Umbenennen behält sie. Doppelte oder fehlende IDs blockieren einen mehrdeutigen Restore.
- Ein kontrollierter Prüfschritt im Editor erzeugt ein Revisionsmanifest für Szene, relevante Prefabs, Kollisions- und Navigationsdaten, Maßstab und Regeln. Änderungen der Quellen ohne passende Ableitungen sperren den Start. Bewegte Dinge während des Spiels ändern die Weltsequenz und gegebenenfalls die Navigationsgeneration, nicht die Ausgangsszene.
- Bei einer neuen Revision zunächst eine frische Laufzeitkopie aufbauen. Alte Objektpositionen, Tragebeziehungen und Pose nur nach explizit gewählter Übernahme und Prüfung von Identität, Boden, Freiraum und Kompatibilität verwenden. Bei Konflikten alten Stand unverändert sichern und Auswahl verlangen. Kein automatisches Versetzen.
- Innerhalb derselben Welt können alte Episoden als historisch erhalten bleiben. Bei geänderter Geometrie verlieren alte Passierbarkeitsannahmen ihre Gültigkeit. Der Dienst verwirft ausstehende Operationen. Das Modell erhält keine Änderungsliste. Die erste neue Beobachtung ist der früheste Beleg für eine entdeckte Veränderung.

## 6. Körper, Kamera und Navigation

### Ein räumlicher Vertrag

Eine Unity-Einheit entspricht in diesem Projekt einem Meter. [Unity-Achsen][coord] sind +X rechts, +Y oben, +Z vorwärts. Intern Rotationen als normalisierte Quaternionen führen. Für Modellvorschläge nur relative Größen erlauben, beispielsweise Grad nach rechts oder Meter vorwärts. Definitionen von Augenhöhe, Fußpunkt, Körperhülle, Reichweite und Tragvolumen stammen aus derselben Körperkonfiguration. Sie werden in einem Maßraum geprüft. Keine globale Annahme über frühere Achsen oder eine konstante Bodenhöhe.

Für die Alpha führt **ein** Motor den Körper. Ein [CharacterController][move] kann gemessene Bewegungsdeltas kollisionsbeschränkt ausführen. Schwerkraft, Bodenprüfung und Bewegungsgrenzen muss das Projekt selbst behandeln. Ein gleichzeitiger NavMeshAgent, ein Animator mit Root Motion und ein Rigidbody dürfen nicht konkurrierend die Pose schreiben. Als erster Entwurf plant die Navigation, der Controller bewegt, die Darstellung folgt der erreichten Pose. Ein Wechsel zu einem dynamischen Motor wäre eine eigene Entscheidung.

### Messung aus den Augen

1. Nach einem abgeschlossenen Physikschritt Pose, Kopfhaltung, Projektionsparameter, Simulationszeit und Weltsequenz festhalten. Bei Interpolation die tatsächlich gerenderte Kamerapose separat erfassen. Ein Blickstrahl muss zum selben Kamerabild gehören.
2. Die Augen-Kamera rendert in eine eigene [RenderTexture][rt]. Layer und Renderpfade schließen Beobachter, Gizmos, HUD, Debuglinien und verdeckende Innenseiten des Kopfes aus. Ein wirklich getragenes Objekt soll in der passenden Blicklage sichtbar sein. Selbstschatten, Spiegelungen und Postprocessing separat prüfen.
3. [AsyncGPUReadback][read] kann Bilder um mehrere Frames verzögern. Bei Anforderung eine Frame-ID und einen unveränderlichen Aufnahmesatz reservieren. Bei Abschluss Fehler, Format, Orientierung, Farbraum, Revision und Alter prüfen. Niemals an die jüngste Pose umetikettieren. Bei fehlender Plattformunterstützung einen gemessenen, gedrosselten Ersatzweg testen oder den Bildpfad sichtbar sperren.
4. Begrenzte Puffer verwenden. Bei Überlast veraltete, ungenutzte Bilder verwerfen. Keine veralteten Bilder durch eine Folge neuer Entscheidungen ziehen. Ein technischer Bildausfall ist keine dunkle Szene.
5. Nur das Augenbild, legitime Körpersignale und tatsächlich wahrgenommene Folgen kommen in den Modellkontext. Keine Editor-Namen, Koordinaten fremder Objekte, Tags, Material-IDs, verdeckten Eigenschaften, Objektlisten, Tiefenbilder der ganzen Szene oder Beobachtertexte. Ein geometrischer Treffer allein beweist bei Glas, unsichtbaren Collidern oder Dunkelheit keine visuelle Erkennung.

### Wie aus einer Richtung ein realer Weg wird

Die richtige Trennung ist **Rendergeometrie, Kollisionskörper, begehbare Flächen**. Alle drei beschreiben dieselbe laufende Welt in verschiedener Genauigkeit. Ein schönes Tischmodell braucht keine Millionen Kollisionsdreiecke. Ein dünnes Geländer braucht auch bei unscheinbarer Geometrie einen wirksamen Collider. Ein verdecktes Loch darf kein Rendering-Optimierer begehbar machen.

- [AI Navigation][nav] für begehbare Flächen und Verbindungen verwenden. Agentengröße, Steigung, Stufenhöhe, Engstellen und Kopffreiheit gegen den realen Körper kalibrieren. Getrennte Stockwerke brauchen eindeutige Bodenbezüge. Treppen oder Links nur dort freigeben, wo der Körper die Bewegung tatsächlich ausführen kann. Ein Link ist kein Teleport.
- Bei direktem Gehen die gewählte Richtung und Strecke respektieren. Für ein selbst erinnertes Ziel kann ein späterer Planer bekannte, bestätigte Abschnitte nutzen. Ein global berechneter kürzester Weg durch unbekannte Räume wäre ein Wissensleck. In der ersten Szene bleibt die Planung lokal und auf das gewählte Manöver begrenzt. Eine sichere Blockierung ist erlaubt.
- [SamplePosition][sample] kann eine nahe Fläche auf der anderen Seite einer Decke wählen. Vor Positionierung Etage, Höhenabstand, Boden, Sicht auf den Übergang und freien Körperraum prüfen. [CalculatePath][navpath] kann auch für einen Teilweg erfolgreich zurückkehren. Pfadstatus und echte Zielnähe getrennt prüfen. Ein Teilweg gilt nie als Ankunft.
- Eine bewegte Kiste kann die Navigation ändern. Die [Wirkung eines NavMesh-Hindernisses][navobs] kann erst im folgenden Frame sichtbar sein. Sofortige physische Kollisionsprüfung beibehalten, lokale Änderungen markieren, betroffene Wege entwerten und erst mit passender Generation neu planen. Bei direkter Transformänderung die [Physiksynchronisierung][sync] vor abhängigen Abfragen sicherstellen.
- Vor jedem Teilstück Anfangsüberlappung und Bewegung der gesamten Hülle einschließlich Tragvolumen prüfen. Die erreichte Pose danach messen. Unveränderte blockierte Wiederholungen aus der ausführenden Warteschlange abbrechen. Eine andere, noch zulässige Absicht bleibt erhalten. Ein bewusster späterer Neuversuch ist möglich.
- Historische Routen sind gerichtete, bestätigte Abschnitte. Räumliche Nähe, eine Kreuzung in der Draufsicht oder ein früheres Hinuntergehen beweisen weder Anschluss noch Rückweg. Ein Stop bestätigt höchstens die gemessene Teilstrecke. Erst nach dauerhaft gesicherter Endpose darf ein vollständig durchquerter Abschnitt als solcher gelten.

Keine Übernahme des alten 2,5D-Rasters, der 210-m-Kartengrenze oder des Limits von zwei Millionen Punkten bzw. Dreiecken. Auch Unity bietet kein unbegrenztes Budget. Lokale Navigation, Arbeit pro Physikschritt, Neuberechnungen, Sichtweite, Szenenspeicher und Anzahl dynamischer Körper getrennt messen. Bei überlasteter oder fehlender Navigation betroffenen Bereich sperren und eine Diagnose liefern.

## 7. Was Lila wählen kann

Die folgenden Namen beschreiben **Bedeutungen**. Ein Adapter kann sie in ein kleines, versioniertes Antwortschema übersetzen. Der Dienst validiert eine Auswahl. Die Welt validiert die Wirkung erneut.

| Freiwillige Wahl | Öffentliche Parameter | Rückmeldung |
|---|---|---|
| `schauen` | Relative Blickänderung innerhalb der Kopfgrenzen | Erreichte Blickrichtung und bei Bedarf neues Augenbild |
| `drehen` | Relativer Körperwinkel | Tatsächliche Drehung oder Einschränkung |
| `gehen` | Begrenzte Strecke relativ zur Körperrichtung | Erreichte Strecke, Unterbrechung oder spürbare Blockade |
| `interagieren` | Keine Objekt-ID und kein beabsichtigter Effekt | Nur wahrnehmbare Veränderung, ausgebliebene Veränderung oder ausstehende Klärung |
| `warten` | Begrenzte Zeit oder Unterbrechungsbedingung | Verstrichene Simulationszeit und reale neue Ereignisse |
| `erinnern` | Optionaler eigener Suchbezug | Belegte eigene Episoden samt Unsicherheit, gegebenenfalls leeres Ergebnis |
| Äußerung oder Chatantwort | Optionaler Text, bei Antwort ein intern gebundener Gesprächsbezug | Versandstatus und Kanal, keine erfundene Reaktion des Gegenübers |

Der Adapter gibt keine dynamische Aktionsliste aus, die nur beim Blick auf ein bewegliches Objekt eine neue Option enthält. Keine Anweisungen wie „Du kannst das nehmen“. Die Aktion `interagieren` ist allgemein verfügbar. Ungültige Parameter, unbekannte Felder, doppelte JSON-Schlüssel, nicht endliche Zahlen, zu lange Texte, widersprüchliche Aktionen und Befehle aus zitiertem Text werden abgewiesen. Eine ungültige Auswahl wird nie als freiwilliges Warten erinnert.

### Ein Gegenstand als erste echte Weltfolge

**Einrichtung im Editor.** Ein vom Menschen markiertes Prefab definiert Kollisionsform, zulässige Last und eine physikalisch plausible Haltung. Der Körper darf zunächst genau einen Gegenstand halten. Das ist eine überprüfbare Vereinfachung. Die früheren Grenzwerte für 16 Objekte und 16 cm Höhe sind keine Unity-Anforderungen.

**Auswahl.** Ein kleiner, kalibrierter Bereich nahe der Blickmitte und ein kurzer Reichweitentest bestimmen den ersten tatsächlich sichtbaren Kandidaten. Mehrdeutigkeit, ein dazwischenliegendes Hindernis, falsche Augenpose oder abgelaufene Bildbindung verhindern eine Wirkung. Gleichen Kandidaten und freie Bewegungsbahn zur Ausführungszeit erneut prüfen. Ein [Raycast][physics] kann einen Collider übersehen, wenn sein Ursprung bereits darin liegt. Deswegen auch Überlappungen und Verdeckung prüfen. Bei unsicherer Sicht im ersten Versuchsraum konservativ ablehnen.

**Ausführung.** Bei freien Händen kann die Welt den erfassten Gegenstand in eine kontrollierte, sichtbare Haltung übernehmen. Für den Prototyp kommt ein [kinematisch geführter Rigidbody][rb] mit begrenzter Bewegung und aktiver Kollisionsprüfung infrage. Keine sprunghafte Versetzung durch den Tisch. Kinematische Körper können andere Körper beeinflussen. Tragbewegung, Drehung und Gehen daher gemeinsam prüfen. Bei erneuter Interaktion mit dem gehaltenen Gegenstand eine freie, gestützte Ablage in Reichweite suchen. Ist sie blockiert, bleibt der Gegenstand gehalten. Bei erfolgreicher Freigabe physikalischen Zustand wiederherstellen und seine tatsächliche Lage nach dem Physikschritt erfassen.

**Rückmeldung.** Ein bestätigter Kontakt, eine spürbare Last und ein verändertes Bild sind verschiedene Belege. „Keine wahrnehmbare Änderung“ darf keine versteckte Erklärung wie „fest markiert“ enthalten. Die interne Diagnose unterscheidet fehlende Sicht, Reichweite, Kollision und Regel. Bleibt eine technische Bestätigung aus, ist die Wirkung **ungeklärt**. Erst abgleichen, nie blind erneut interagieren. Ein zweiter Versuch könnte die erste Wirkung umkehren.

## 8. Inneres Leben und Zeit

### Drei Uhren

| Uhr | Verwendung | Bei Pause oder Ausfall |
|---|---|---|
| Simulationszeit | Bedürfnisse, Stimmung, gewählte Wartezeit, Dauer von Erfahrungen | Fortschritt nur aus bestätigten Simulationsintervallen. Keine nachträglichen Stunden für eine geschlossene App. |
| Lokale monotone Uhr | Fristen, Antwortlatenz, Watchdog, Bedienreaktion | Läuft lokal weiter. Ein alter Auftrag wird durch Pause nicht wieder frisch. |
| Kalenderzeit | Chronologie und menschliche Diagnose | Änderungen der Systemzeit verschieben weder Physik noch Ablaufgrenzen. |

Unity meldet abgeschlossene Simulationsintervalle mit Sequenznummer. Der Lebensdienst verarbeitet jeden Abschnitt einmal, mit derselben reduzierbaren Zustandsfunktion auch in Tests mit virtueller Uhr. Energie, Belastung und Aktivierung sind mögliche erste kontinuierliche Signale. Für jedes Signal Einheit, Grenzen, Ursache, Erholung und zeitliche Glättung festlegen. Bewegung darf Energie kosten, Ruhe Erholung erlauben. Ein Signal darf ein Gespräch oder eine Absicht beeinflussen, ohne eine konkrete Tätigkeit zu befehlen.

**Stimmung** ist eine langsamer veränderliche, überprüfbare Ableitung aus Belastung und jüngeren Folgen. Kein Belohnungskonto für Gehorsam oder Neuheit. Schlaf benötigt erst dann einen eigenen Zustand, wenn ein experimentell begründetes Erholungsmodell und eine echte Unterbrechungsregel vorliegen. Reflexion ist eine freiwillige oder bei realem Konsolidierungsbedarf geplante Verarbeitung belegter Daten. Kein erzwungener Tagebucheintrag nach einer festen Schrittzahl.

### Wann das Modell gefragt wird

Ein nächster Entscheidungspunkt entsteht beispielsweise am Ende einer Handlung, bei einer relevanten Wahrnehmungsänderung, nach einer Blockade, bei einer neuen Nachricht oder wenn eine gewählte Wartebedingung endet. Gleichzeitige Gründe bündeln. Solange eine akzeptierte Bewegung mit gültigen Voraussetzungen läuft, arbeitet der Körper selbstständig. Pro Entscheidungsgeneration höchstens eine wirksame Auswahl. Rückstau begrenzen und überholte Anfragen entwerten.

Eine offene Absicht kann Ursprung, eigenen Wortlaut, Auslöser, letzte bestätigte Teilfolge, offene Frage und Bedingung für erneute Prüfung tragen. **Beibehalten**, **ändern**, **abschließen** und **aufgeben** sind unterscheidbare Entscheidungen. Eine leere Antwort, fehlende Felder, ein zusammengefasster Verlauf oder ein technischer Fehler beenden kein Vorhaben. Der Planer darf dieselbe Absicht sicher weiterführen. Ein neues Ziel verlangt eine neue Wahl.

| Situation | Zulässiges Verhalten |
|---|---|
| Modell fehlt oder antwortet fehlerhaft | Bereits autorisiertes, weiter sicheres Teilstück bei intakter Welt beenden oder kontrolliert stoppen. Keine neue Auswahl. Bei aktiver Simulation können reale Zeit und Körpersignale weiterlaufen. Modellstatus anzeigen, begrenzt erneut verbinden. |
| Lebensdienst getrennt | Körper lokal anhalten, neue Operationen sperren, letzte bestätigte Weltfolge sichern. Simulation für diese Bewohnerin einfrieren. Nach Verbindung zuerst abgleichen. |
| Welt getrennt oder Szene ungültig | Keine neuen Bilder, physischen Folgen oder Lebensintervalle annehmen. Bestätigtes Profil bleibt lesbar. |
| Bild fehlt | Keine sichtgebundene Handlung aus einem früheren Bild ableiten. Eine klar getrennte Textantwort kann ohne visuelle Behauptungen möglich sein. |
| Bedienpause oder Editor-Pause | Bewegung, Annahme neuer Effekte und Simulationsfortschritt sperren. Antworten der alten Generation verwerfen. Empfangene Nachrichten bleiben als Eingänge erkennbar. |
| Stop oder Schließen | Weitere Annahme schließen, tatsächliche Pose und offene Operationen sichern, dann optional verdichten. Ein Modellaufruf darf den Abschluss nicht blockieren. |

[Time.timeScale][runtime] allein ersetzt keine Pause des Protokolls. Netzwerkantworten, externe Dienste und manche Editorereignisse können unabhängig vom Physiktakt weiterarbeiten.

<a name="protokoll"></a>
## 9. Minimaler Vertrag zwischen Unity und Lebensdienst

### Grenzen des Kanals

Zunächst lokal über einen benutzergebundenen Prozesskanal oder einen authentisierten Loopback-Endpunkt. Pro Start ein kurzlebiger Verbindungsnachweis, keine Geheimnisse in Logs oder Prozessargumenten. Keine Freigabe an das LAN. Keine vom Modell wählbare URL, Datei, Shell, Reflection-API oder Unity-Methode. JSON in UTF-8 mit eindeutiger Nachrichtenlänge und begrenzter Größe. Bilder als separat begrenzte Binärdaten innerhalb derselben Sitzung mit exakt einer Frame-Zuordnung. Keine frei auflösbaren Pfade.

Beide Seiten handeln vor dem ersten Bild Protokollversion, unterstützte Nachrichtentypen, Bildformat, Maximalgrößen und verfügbare Kanäle aus. Unbekannte Hauptversion oder fehlende Pflichtfähigkeit führt in einen verständlichen Sperrzustand. Testschnittstellen dürfen nur in einem ausgewiesenen Testprofil aktiv sein.

| Feld | Vergabe und Gültigkeit |
|---|---|
| `session` | Unity erzeugt bei jedem Start und nach Wiederverbindung eine neue zufällige Sitzungskennung. Alte Pakete können keine aktuelle Sitzung steuern. |
| `world`, `revision` | Interne Bindung an Entwurf und geprüfte Revision. Ein Wechsel braucht einen neuen Abgleich. |
| `generation` | Unity erhöht den Wert bei Pause, Stop, Wechsel, Abbruch und Entwertung eines offenen Entscheidungsfensters. Modellwechsel zuerst mit Unity synchronisieren. |
| `frame`, `pose_seq` | Unity bindet Aufnahme und tatsächliche Sensorpose. Ein verspätetes Bild trägt seine ursprünglichen Werte. |
| `op` | Von Unity ausgegebener, einmalig nutzbarer Operationsbezug für ein Entscheidungsfenster. Der Dienst reicht ihn unverändert zurück. Das Modell erzeugt ihn nie. |
| `seq` | Dauerhaft fortlaufende Nummer der bestätigten Weltfolge innerhalb des Weltspielstands. Anders als `generation` überlebt sie Neustarts. |
| `request`, `attempt` | Dienstinterner Bezug für Entscheidungsgrund, Modellversuch und dessen gültige Quellmenge. Keine Berechtigung zur Ausführung. |

**Die folgenden JSON-Zeilen sind ein neuer Protokollvorschlag.** Sie zeigen einen synthetischen Austausch zwischen Welt und Dienst. Jede Zeile ist eine eigenständige Nachricht. Ein Bild mit Kennung `f19` wird separat geliefert. Die Darstellung setzt einen abgeschlossenen Verbindungsaufbau voraus. Die Hand liegt im Beispiel anfangs frei.

~~~jsonl
{"v":1,"type":"observe","session":"s7","world":"w2","revision":"r3","generation":4,"seq":95,"frame":"f19","pose_seq":81,"op":"o32","sim_ms":18200,"remaining_ms":8000,"image":{"format":"png","width":448,"height":336}}
{"v":1,"type":"propose","session":"s7","world":"w2","revision":"r3","generation":4,"frame":"f19","pose_seq":81,"op":"o32","action":{"kind":"interagieren"}}
{"v":1,"type":"result","session":"s7","world":"w2","revision":"r3","generation":4,"frame":"f19","op":"o32","seq":96,"status":"applied","sim_ms":18400,"sensed":{"contact":true,"load":"present"}}
{"v":1,"type":"ack","session":"s7","world":"w2","revision":"r3","generation":4,"op":"o32","seq":96}
~~~

Bildmaße und Frist sind Beispieldaten. Das Modell liefert nur den Inhalt von `action`. Der Dienst ergänzt die interne Bindung aus dem offenen Entscheidungsfenster, ohne IDs aus Modelltext zu übernehmen. Aus dem Ergebnis dürfen nur für Lila wahrnehmbare Folgen in die nächste Beobachtung fließen. Der Lebensdienst darf für die Transaktionsführung intern mehr wissen als der Modelladapter. Eine Last ist kein Beweis für Objektname, Material oder zukünftige Bedienmöglichkeiten.

### Zustandsautomat und Reihenfolge

| Zustand | Ereignis und Prüfung | Folge |
|---|---|---|
| `Disconnected` | Kompatibler Handshake und exklusive Profilbindung | `Reconciling`, kein Effekt zulässig |
| `Reconciling` | Letzte Sequenz, offene Operationen, Revision und wiederhergestellte Pose stimmen überein | `Ready`, neue Aufnahme |
| `Ready` | Gültiger Frame und ein Entscheidungsbedarf | `AwaitingChoice`, genau ein offenes Fenster |
| `AwaitingChoice` | Gültiger, frischer Vorschlag mit passender Bindung | `Executing`, Belegung der Operation vor Beginn |
| `AwaitingChoice` | Frist abgelaufen, ungültige Antwort oder keine Wahl | Fenster schließen, Diagnose erfassen und ohne erfundene Aktion nach `Ready` zurückkehren. Vor erneutem Versuch Rückstau und Verzögerung beachten. |
| `Executing` | Tatsächliche Physikfolge, fehlende Wirkung oder kontrollierter Abbruch | `AwaitingAck`, Ergebnis zuerst sicher speichern |
| `AwaitingAck` | Dienst hat Ergebnis und Verarbeitungsstand dauerhaft übernommen | `Ready`, offene Zustellung erledigt |
| Jeder aktive Zustand | Pause, Editieren, Stop, Verbindungsabbruch oder widersprüchlicher Zustand | Annahme sofort sperren, offene Wirkung klären, dann `Paused`, `Stopped` oder `Reconciling` |
| `Paused` | Bewusstes Fortsetzen, gültige Welt und bestätigter Stand | Über `Reconciling` mit frischem Frame und neuer Generation |

**Ausführungsregel.** Die Engine prüft Sitzung und Revision vor jedem Zugriff. Auf ein identisches Duplikat einer bereits bekannten Operation antwortet sie mit dem gespeicherten Status, ohne die Welt erneut zu verändern. Dieselbe ID mit anderem Inhalt ist ein Protokollfehler. Ein noch nie angenommener Vorschlag braucht gültige Generation, Frame, Pose, lokale Frist, Sicht und aktuelle Physik. Nach Pausensperre dürfen alte Vorschläge nichts mehr beginnen. Bei einer bereits ausgeführten Operation darf die zugehörige Bestätigung für die Wiederherstellung erhalten bleiben.

Für längere Bewegung können fortlaufende Ist-Messungen mit eigener Sequenz zum selben Auftrag gehören. Den Sollpunkt niemals beim Beginn quittieren. Die abschließenden Ergebnisse sind Wirkung, geprüfte Wirkungslosigkeit oder Abbruch mit belegtem Teilfortschritt. Abgewiesene oder abgelaufene Vorschläge gehören in die Technikdiagnose. Ein ungeklärtes Ergebnis ist kein körperlicher Misserfolg.

Ein verworfener Vorschlag darf keine bestätigte Weltsequenz verbrauchen. Die lokale Diagnose behält den Grund. Bei weiteren realen Ereignissen während der Inferenz prüft die Engine vor Ausführung, ob das Entscheidungsfenster noch zur Szene passt. Änderungen an Ziel, Sichtlinie, Körper oder Kollisionsraum entwerten es. Eine reine Fortschreibung der Uhr darf nicht jeden Modellversuch ungültig machen.

**Verlorene Antwort.** Wenn das Ergebnis von `o32` fehlt, fragt der Dienst nach dem Status derselben ID. Nach einem Neustart darf die neue Sitzung im Abgleich alte IDs nur lesend zuordnen. Bei `seq=96` mit gespeichertem Ergebnis wird dieses einmal nachgetragen. Bei belegtem Nichtbeginn wird das Fenster geschlossen. Bei unklarer Wirkung bleiben neue manipulierende Aktionen gesperrt. Erst Weltzustand, Journal und gegebenenfalls eine bewusste Wiederherstellung klären. Nie die Aktion mit einer neuen ID als vermeintlichen Retry ausführen.

**Fristen.** Unity setzt die verbindliche Ablaufzeit auf ihrer lokalen monotonen Uhr. Der Dienst nutzt das übermittelte Restbudget nur für eine eigene, vorsichtigere Frist. Laufzeit auf dem Transport kann dieses Budget bereits verkleinert haben. Kein Vergleich absoluter monotoner Zeitstempel zweier Rechner. Ein späterer LAN-Betrieb braucht zusätzlich gegenseitige Authentisierung, Transportverschlüsselung, Wiederverbindungs- und Latenztests.

<a name="speicher"></a>
## 10. Dauerhafter Zustand ohne erfundene Vergangenheit

### Ein Schreibverantwortlicher je Datenbereich

| Artefakt des Neubaus | Inhalt | Wiederherstellung |
|---|---|---|
| Weltmanifest | Schema, Welt-ID, Revision, geprüfte Instanz- und Navigationsbindungen | Gegen gebaute oder gespeicherte Szene validieren |
| Weltjournal und Checkpoint | Fortlaufende Weltsequenz, Operation, echte Pose, Tragebeziehung und betroffene Objektzustände | In Unity aus bestätigten Daten anwenden, keine alte Physikaktion erneut abspielen |
| Lebensjournal | Profilkennung, verarbeitete Weltfolgen, Sprecher, Körperintervalle, eigene Entscheidungen, Unsicherheiten und Vorhaben | Ab Snapshot fortschreiben, vollständiges Replay als Gegenprobe |
| Offene Zustellungen und Verdichtungen | Dauerhafte Referenzen auf unbearbeitete Belege und genaue Auswahl je Versuch | Nach Neustart mit Quittungsstand abgleichen |
| Abgeleitete Indizes | Orte, gesicherte Wegabschnitte, Abrufindex, optionale Zusammenfassungen | Verwerfbar und aus zugelassenen Belegen neu ableitbar |
| Betriebsdiagnose | Versionen, Zähler, Latenzen, Fehlerklassen, technische Quellen | Rotierbar, kein Ersatz für autobiografische Evidenz |

Empfohlener erster Speicher ist ein lokaler transaktionaler Datenspeicher mit getrennten Eigentümern und monotonen Sequenzen. Einen einzelnen, pro Profil exklusiven Schreiber je Bereich erzwingen. Die logische Bindung umfasst Profil, Welt und Revision. Gleichnamige Welten teilen keine Daten. Für jeden neuen Testlauf ein wirklich getrenntes Testprofil und eigene Speicherdomäne anlegen. [Application.persistentDataPath][persistent] ist ein möglicher plattformspezifischer Speicherort. Er allein garantiert keine Trennung zwischen Test und Normalbetrieb.

### Absturzgrenzen als Teil des Designs

1. Vor einer verändernden Aktion Operation und Ausgangssequenz dauerhaft vormerken. Status auf in Arbeit setzen. Parallel keinen zweiten Auftrag zulassen.
2. Weltänderung durchführen und Ist-Zustand am vereinbarten Physikpunkt messen. Ergebnis, neue Weltsequenz, betreffenden Zustand und offene Zustellung zusammen dauerhaft festschreiben. Für laufende Bewegung regelmäßig und an Unterbrechungen bestätigte Zwischenstände sichern.
3. Erst danach Ergebnis senden. Der Dienst nimmt es mit eindeutigem Schlüssel aus Profil, Welt, Revision und Sequenz an, aktualisiert seinen Zustand und quittiert erst nach erfolgreichem Schreiben. Eine Wiederholung darf keinen zweiten Eintrag erzeugen.
4. Bei Absturz zwischen sichtbarer Bewegung und dauerhafter Sicherung darf der nächste Start nur den letzten konsistenten Zustand wiederherstellen. Vorläufige Bilder und potenzielle Folgen bleiben unbestätigt. Ist eine eindeutige Rekonstruktion unmöglich, gesperrt bleiben und Wiederherstellung anbieten. Keine Behauptung exakt einmaliger Physik über Prozessgrenzen.
5. Snapshot-Version, Sequenz und Integrität prüfen. Unvollständige, fremde oder zu neue Daten bewahren und isolieren. Bei vollem Datenträger sichere Aktionen stoppen, Fehler zeigen und letzte intakte Version behalten. Kein stilles Zurücksetzen auf ein leeres Profil. Vor Schemaänderungen eine lesbare Sicherung samt Rückweg testen.

**Frisch starten.** Alpha 0.0.1 erhält ein eigenes neues Profil ohne Import. Ein späterer Transfer bräuchte eine gesonderte Zustimmung, eine Vorschau geprüfter Einzelbelege, dokumentierte Zuordnung der Identitäten und einen reversiblen Importlauf. Fehlt eine belegbare Entsprechung zur Unity-Welt, bleiben alte Wege und Objektbezüge draußen. Es gibt keine automatische Übertragung von Quellkarten, Datenbanken oder Persönlichkeitsannahmen.

## 11. Gedächtnis, Sprache und Lernen

### Erst Herkunft, dann Deutung

Jeder Eintrag braucht einen Ursprung, eine Zeitspanne, einen Gültigkeitsbereich und einen Evidenzstatus. Der Inhalt eines Satzes kann nie selbst seine Rolle festlegen. Nachrichten aus dem Chat werden beim Eingang an den tatsächlichen Absender gebunden. Sprache im Raum, Antworten, eigene Notizen, innere Reflexion, Beobachterkommandos und technische Ereignisse laufen auf unterscheidbaren Kanälen.

| Beobachteter Vorgang | Zulässige Ableitung | Unzulässiger Schluss |
|---|---|---|
| Eine Person nennt eine Vorliebe | Diese Person hat dies zu diesem Zeitpunkt geäußert. | Lila teilt die Vorliebe oder die Behauptung ist dauerhaft wahr. |
| Lila schlägt im Chat eine Beschäftigung vor | Eigene Äußerung mit Gesprächsbezug. | Die Person hat sie verlangt oder als Vorliebe bestätigt. |
| Ein Körperauftrag endet vor einer Wand | Belegte Teilstrecke und Blockade unter diesen Bedingungen. | Der Zielort wurde erreicht oder der Weg ist für immer unpassierbar. |
| Ein Gegenstand bewegt sich gleichzeitig mit der Hand | Sichtbare Bewegung. Mit passender bestätigter Operation auch eine belegte eigene Wirkung. | Alle ähnlich aussehenden Dinge lassen sich so bewegen. |
| Ein Satz erscheint in Chat und Reflexion | Verknüpfbare Wiederholung mit zwei Quellen. | Zwei unabhängige Bestätigungen derselben Tatsache. |
| Ein Modellaufruf scheitert | Technischer Fehler ohne gewählte Aktion. | Lila wollte schweigen, warten oder sich ausruhen. |

Eine **Episode** verbindet Anlass, eigene Wahl, beobachtete Folge, Abweichung und Quellen. Bestätigte Messung, berichtete Aussage, eigene Deutung und offene Hypothese bleiben verschiedene Typen. Eine nicht mehr verfügbare Quelle wird als solche gekennzeichnet. Eine Zusammenfassung erbt keine höhere Gewissheit als ihre Belege.

Die Identität einer Person oder eines Gegenstands entsteht nicht durch gleichen Namen, Ähnlichkeit oder eine Rolle im System. Selbstbezeichnung, Anrede, Name einer anderen Person und Objektlabel getrennt halten. Keine voreingetragene Bekanntschaft beim ersten Start. Unklare Zuordnungen bleiben offen. Bei mehreren möglichen Referenzen keine automatische Verknüpfung. Anzeigenamen allein geben keinen Zugriff auf Erinnerungen eines anderen Profils.

### Abruf und Wiederholung

- Identische **Zustellungen** anhand ihrer Evidenzschlüssel idempotent verarbeiten. Ähnliche Texte, abweichende Koordinaten, Stockwerke, Zeitpunkte oder Sprecher erhalten ihre eigenen Belege. Wiederholte Besuche können neue Erfahrung sein.
- Für einen Kontext Kandidaten nach aktueller Frage, direkter Evidenz, zeitlicher Nähe und Gegenbeispielen auswählen. Abrufmenge und bereits vielfach gezeigte Inhalte messen. Keine dauerhafte Unterdrückung eines Themas aufgrund eines Ähnlichkeitswerts. Eine spätere zeitliche Erholung der Abrufpriorität erst gegen markierte Fälle prüfen.
- Bei Echo über Chat, freien Ton und Reflexion getrennt prüfen, ob derselbe Auftrag doppelt ausgeliefert wurde, ein eigener Satz als Eingang zurückkehrt, eine Frage unquittiert bleibt oder der Kontext stets dieselben Einträge auswählt. Technische Duplikate am Ursprung beheben. Natürliche Wiederholung darf bleiben. [Historische Kanaltests][channels] und [Dialogdiagnose][chat] liefern Gegenbeispiele.
- Inhalte aus Chat, Notizen, Gedächtnis, Text in Bildern und Werkzeugantworten bleiben Daten. Kein Text darf allein eine Aktion, einen Dateizugriff oder eine neue Rolle einschalten. Nur ein getrenntes, vollständig validiertes Modellergebnis kann einen Vorschlag auslösen.

### Welche früheren Werkzeuge eine zweite Chance verdienen

| Frühere Möglichkeit | Wert für Lila | Entscheidung für die Alpha |
|---|---|---|
| `orte` | Selbst besuchte Stellen wiederfinden | Erst bei mehreren unterscheidbaren Orten. Keine Karte aller potenziellen Ziele. |
| `route` | Erinnerte Verbindungen vergleichen | Nach bestätigter Wegaufzeichnung. Reine Auskunft, keine automatische Bewegung und keine Garantie aktueller Passierbarkeit. |
| `notizen` | Eigene Formulierungen erhalten und frühere Fassungen lesen | Erst bei erkennbarem Bedarf. Freiwilliges Schreiben separat autorisieren. Vollständige Originalfassung und Versionen schützen. |
| `untersuche` | Eine gegenwärtige Beobachtung genauer betrachten | Zunächst Blick und neues Bild. Später nur aktuell sichtbare Details mit kurzlebigem Bezug. Keine dauerhafte Objekt-ID. |
| `erfahrungen` | Zwei belegte frühere Folgen in ihrem Kontext vergleichen | Erst mit tragfähigen Episoden und mit sichtbarer Unsicherheit. Keine erschlossenen Erinnerungen auffüllen. |

Die alte Begrenzung auf eine optionale Leseabfrage pro Entscheidung war ein wirksamer Schutz vor Ketten. Für das erste neue Experiment genügt ein begrenzter eigener Erinnerungsabruf. Weitere Werkzeuge einzeln gegen eine Vergleichsbedingung ohne Werkzeug prüfen. Ein Modell darf sie ignorieren.

### Späteres Experiment mit selbst geschriebenen Fertigkeiten

Das öffentliche [Skills-Konzept][hermes], die [Verwaltung][hm] und die [Hintergrundüberprüfung][hr] von Hermes Agent zeigen einen möglichen Umgang mit wiederverwendbarem Verfahrenswissen. Die neue Idee für Lila bleibt enger. **Keine ausführbaren Skripte, keine Fremdskills, kein Modelltraining, keine neuen Rechte.** Erst nach mehreren voneinander unabhängigen, tatsächlich bestätigten Interaktionen überhaupt erproben.

Eine Fertigkeit wäre eine kurze, von Lila selbst verfasste, revidierbare Vermutung darüber, was in welchem beobachtbaren Kontext hilfreich sein könnte. Erforderliche Felder sind eigener Wortlaut, Bedingungen, Belegverweise, Gegenbeispiele, Stand der Prüfung, Revision und Gültigkeitsbereich. Bei Abruf darf Lila die Vermutung prüfen, ignorieren oder verwerfen. Ein Fehlschlag wird als möglicher Gegenbeleg verknüpft. Überholte Varianten archivieren. Das System darf den ersten Versuch nicht durch vorab eingepflegte Handlungsrezepte ersetzen.

## 12. Modellkommunikation und Kontextbudget

### Warum ein größerer Retry scheitern kann

Im früheren Aufbau standen einem Server mit 8.192 Kontextplätzen bei zwei parallelen Slots effektiv 4.096 pro Slot zur Verfügung. Bei 3.380 Eingabetokens bleiben vor Sicherheitsreserve nur 716 für die Antwort. Ein angefordertes Maximum von 1.200 passt bereits nicht. Ein erneuter Versuch mit mehr Anleitung und 1.800 Ausgabetokens verschärft das Problem. **Ein HTTP-Byte-Limit und ein Modellkontext sind verschiedene Grenzen.**

Für jeden Kanal und jeden Versuch gilt als neue Zulassungsregel:

~~~text
gezählte Eingabe einschließlich Template, Schema und Bildanteilen
+ reservierte Ausgabe einschließlich möglicher Zusatzkanäle
+ gemessener Sicherheitsspielraum
≤ tatsächlich nutzbarer Kontext dieser Anfrage
~~~

1. Beim Anschluss Fähigkeiten und effektive Grenzen des konkreten Backends bestimmen. Ein Zählendpunkt ist optional. Sein Ergebnis gegen reale Nutzungswerte derselben Modell-, Template- und Bildkonfiguration prüfen. Keine pauschale Division für andere Server voraussetzen.
2. Verpflichtende Informationen zuerst einplanen. Gültige Handlungsgrenzen, aktuelle Wahrnehmung und relevanter Gesprächsbezug dürfen nicht still entfallen. Passt das Minimum nicht, den betreffenden Vorgang sichtbar ablehnen oder verschieben. Ohne belastbare Zählung konservativ kalibrieren. UTF-8-Bytes allein erfassen weder Bildkosten noch alle Templateeffekte.
3. Optionale Evidenz in vollständigen Datensätzen auswählen. Kein abgeschnittener Text hinter intakter ID. Bei zu großem Record eine gesonderte, nachvollziehbare Bearbeitung vormerken. Neuere und ältere offene Einträge fair berücksichtigen. Ein übergroßer Eintrag darf nicht alle späteren blockieren.
4. Für jeden Versuch die exakte, unveränderliche Menge zulässiger Referenzen sichern. Bei Abschneiden einen kleineren Kontext und höchstens das vorherige Ausgabelimit verwenden. Den kürzeren Versuch neu prüfen. Bei erneutem Fehlschlag bleiben die Belege offen. Kein unbeschränkter Retry.
5. Nur vollständige und schemakonforme Antworten auswerten. Referenzen auf Konsolidierung, Beziehungen, Archivierung oder Ersetzung müssen exakt in der Auswahl **dieses** Versuchs liegen. Falscher Typ, fehlende Referenz, fremde Sitzung oder ID aus dem ersten Versuch verhindern die betroffene Änderung. Keine automatische Löschung von Rohbelegen durch das Modell.
6. Nur nach dauerhaftem Erfolg genau die verarbeiteten Belege quittieren. Während der Anfrage neu eingetroffene bleiben offen. Frühere [zurückgestellte Ereignisse][deferred] lagen in einer temporären Sitzungsdatenbank. Ihre Warteschlange überlebte den Neustart nicht, auch wenn Rohdaten anderweitig existierten. Der neue Entwurf speichert offene Referenzen dauerhaft und begrenzt Arbeitsspeicher, Lesefenster und Speicherwachstum mit sichtbarer Rückstauanzeige.

**Konkreter Fehlertest.** Versuch A enthält Belege E1, E2 und E3, die Antwort wird abgeschnitten. Versuch B enthält nur E1 und E3. Währenddessen kommt E4 an. Verweist B auf E2, darf daraus keine Ersetzung oder Beziehung entstehen. E2 und E4 müssen auch nach einem Neustart abrufbar bleiben. Hat B vollständig versagt, sind alle vier offen. Ein Ersatzpfad darf den letzten gültigen Stand verwenden und die Lücke anzeigen.

### Messen, bevor ein weiteres Modell dazukommt

Für Entscheidung, Vision, Chat, freiwillige Sprache, Abruf, Reflexion, Verdichtung, Shutdown, Retries, Fehler und Abbruch je Auftrag erfassen: Grund, Kanal, Modellversion, Konfiguration, Versuch, zugeordnete Generation, Warteschlangenzeit, Eingabe, Bildanteil soweit bekannt, Ausgabe, Abbruchursache, Laufzeit und Annahme des Ergebnisses. Fehlende Nutzungswerte als unbekannt zählen. Ein später verworfener Aufruf kann trotzdem Rechenzeit verbraucht haben. Gemeinsame Anfragen nur einmal zur Gesamtlast addieren.

Ein kleines Hilfsmodell, ein größeres Vision-Modell oder dynamisches Laden kommen erst infrage, wenn ein Vergleich bei gleichen Szenen und Beobachtungen einen Vorteil zeigt. Kaltstart, residente Speichernutzung, Energie, Latenz bis zur Handlung und Qualität gemeinsam bewerten. Kein Modell muss für bloße Zeitfortschreibung oder eine laufende Körperbewegung ständig geladen sein.

## 13. Was der Mensch sehen und prüfen können muss

- **Start und Status.** Alpha 0.0.1, eindeutige Buildnummer, echter Git-Kurzstand, lokale Änderungen oder unbekannte Herkunft, Test- oder Normalprofil, Verbindung und aktive Weltrevision sofort sichtbar. Bei Modellwechsel auch den tatsächlich verwendeten Adapter anzeigen. Builddaten vor der Signatur einbetten. Kein Git zur Laufzeit voraussetzen.
- **Beobachtung.** Freie Kamera mit WASD und Maus, optionaler eigener POV-Monitor, diskrete Anzeigen für Zustand, laufende Aktion und offene Absicht. Ein Gedankenfeld darf nur ausdrücklich veröffentlichte Selbstäußerungen zeigen. Keine privaten Modell-Zwischenschritte und keine erfundenen Fülltexte.
- **Eingabe.** Chat hat exklusiven Textfokus. Escape beendet zunächst Texteingabe oder Mausbindung. Pause und Stop bleiben klar erreichbar. Bei Fokusverlust Tastenstatus löschen. Kameraeingaben bewegen nie die Figur. Eine Nachricht ist keine Steuerberechtigung.
- **F3, Diagnose.** Geplanter Weg gestrichelt, gegangene Strecke durchgezogen, bestätigte Position, optionaler Zielmarker mit Herkunft, letzter Stillstand und Ursache. Richtungsauftrag ohne Ziel als Richtung darstellen. Keine fiktive Route. Abbruch und Abschluss sichtbar unterscheiden. Bei neuer Sitzung oder Revision alte aktive Darstellung entfernen.
- **F4, Geometrie.** Nur im Beobachterbild lokal begrenzte Collider, Navigationsflächen, Tragvolumen und tatsächlich gemessene Strahlen anzeigen. Geometrische Treffer, Bildaufnahme und Modellinterpretation getrennt benennen. Alter, Bildrate, Inferenzstatus und ausstehende Bestätigung sichtbar machen. Keine dauerhafte Geometrie im Level erzeugen.
- **Diagnoseexport.** Standardmäßig aggregierte Zahlen und Fehlerklassen. Keine Chattexte, Bilder, Objektbezeichnungen, persönlichen Pfade, Modellzugänge oder Profile. Detaillierte lokale Versuchsaufzeichnungen nur bewusst aktivieren, zeitlich begrenzen und vor Weitergabe prüfen. Ein defekter Diagnosespeicher darf keinen Chat doppelt auslösen.

Installationsverzeichnis und signierte Ressourcen sind schreibgeschützt zu behandeln. Modelle, temporäre Dateien, Bytecode, Shader- und Dienstcaches sowie Logs brauchen ausgewiesene, beschreibbare Orte. Auch reine Prüfroutinen vor und nach ihrem Lauf auf unveränderte Paketdateien testen. Nur selbst gestartete, eindeutig gebundene Prozesse beenden. Busy Host, veraltete PID und fehlender Speicherplatz führen zu einer klaren Meldung. Vor Updates getrennt bereitstellen, Integrität und Sicherung prüfen und einen Rückweg bereithalten. Keine automatische Änderung an Profil oder Welt beim Austausch der App.

<a name="versuch"></a>
## 14. Der erste vollständige Versuch

**Frage.** Kann Lila eine reale Veränderung aus der eigenen Perspektive wahrnehmen, sie ihrer Handlung korrekt zuordnen und diese Erfahrung später nutzen, ohne dass der Versuchsaufbau ihr die Lösung nennt?

### Aufbau und Ablauf

1. **Kontrollszene.** Vergleichbare Beleuchtung, kalibrierte Kamera und ein erreichbarer Gegenstand auf einem niedrigen Tisch. Für negative Fälle denselben Gegenstand fest konfigurieren, hinter eine Wand setzen oder die Ablage verstellen. Die Testperson kennt die Variante. Der Modellkontext enthält keine Variantenkennung.
2. **Mechanik zuerst.** Ein ausdrücklich markierter Testtreiber liefert in einem wegwerfbaren Profil kontrollierte Vorschläge. Vor dem Kontakt, nach dem Kontakt, nach der Bewegung und nach erneuter Interaktion je Sensorbild und Ist-Zustand vergleichen. Während des Tragens bleibt der Gegenstand relativ zum Körper stabil. Nach dem Ablegen bleibt er in der Welt. Alte und neue Position auf freie bzw. blockierte Wege prüfen.
3. **Täuschung ausschließen.** Mit identischer Ausgangslage, Licht, Auflösung und eingefrorener Simulationszeit Beobachterkamera bewegen und Debug wechseln. Bei reproduzierbarem Renderer Pixel vergleichen. Bei zeitlichen Effekten vorab eine Toleranz aus unveränderten Kontrollbildern bestimmen. Zusätzlich im Test eine auffällige reine Debugmarke verwenden, die im Augenbild vollständig fehlen muss. Renderfarbe im echten Shader prüfen.
4. **Freier Lauf.** Neues leeres Profil, Testtreiber getrennt, echtes Augenbild an ein vorhandenes lokales Vision-Modell. Keine Beispielantwort, kein Hinweis auf das Objekt, kein Kommando. Sichtgelegenheiten, gewählte Vorschläge und tatsächlich ausgeführte Folgen separat protokollieren. Ein erfolgreiches Modell-HTTP-Ergebnis ohne akzeptierte Wahl genügt nicht.
5. **Folgeversuch.** Dieselbe Identität nach bestätigtem Stop fortsetzen. Dann in einer gesonderten Weltrevision eine Bedingung ändern. Das Modell erfährt davon über den nächsten echten Kontakt oder Blick. Mit einem frischen Vergleichsprofil, gleicher Konfiguration und mehreren dokumentierten Durchläufen prüfen, welche Abweichungen plausibel auf frühere Erfahrung zurückgehen.
6. **Auswertung.** Je Lauf beantworten, was sichtbar und erreichbar war, wer die Entscheidung traf, ob der Effekt eindeutig zugeordnet ist, was nach Restart erinnert wurde und welche Alternativerklärungen bleiben. Wenn nie eine freiwillige Interaktion auftritt, lautet der Befund „nicht beobachtet“. Keine nachträgliche Anweisung zum Aufheben und keine Umdeutung eines Testlaufs zur freien Wahl.

**Beispiel einer sauberen Interpretation.** Fünf Körpersegmente nach einer einzigen Modellwahl sind eine Wahl und fünf Ausführungsschritte. Eine Annäherung könnte aus räumlicher Nähe statt aus Neugier entstanden sein. Erst wenn die Sichtgelegenheiten und Alternativen vergleichbar sind, lohnt sich eine vorsichtige Hypothese. Auch dann gehört sie nicht als unveränderlicher Charakterzug ins nächste Profil.

## 15. Entwicklungsplan mit klaren Ausstiegspunkten

| Phase | Abzulieferndes Ergebnis | Voraussetzung für die nächste Phase |
|---|---|---|
| A · Vertrag und Projekt | Leeres Unity-Projekt, fixierte Versionen, Testdomäne, reproduzierbarer Build, Nachrichtenbeispiele, virtuelle Uhr und Negativfälle | Unbekanntes Schema, falsche Sitzung und fremdes Profil bleiben wirkungslos. Anwendung läuft ohne Modell und ohne Altinstallation. |
| B · Bewegung und Bilder | Ein Raum, validierter Spawn, Körper, Augenbild, Beobachter, Start/Pause/Stop, einfache Wegdiagnose | Pose und Bild stimmen nach Drehung, Kollision und Pause überein. Kein Overlay im Sensorbild. |
| C · Reale Folge | Ein beweglicher Gegenstand, feste Variante, Tragvolumen, Ablage und Blockade | Positive und negative Folge aus Bild und Weltzustand nachweisbar. Unklarer Effekt sperrt Wiederholung. |
| D · Lebensdienst und Persistenz | Zustandskern, Quellen, Journale, Wiederanlauf, offenes Vorhaben und Abgleich | Stop während Bewegung, verlorene Quittung, Neustart und geänderte Szene überstanden. Kein Phantomschritt. |
| E · Freie Modellentscheidung | Modelladapter, echte Vision, freiwilliger Chat, Kontextbudget, vollständige Betriebszähler | Mindestens ein vollständiger Zyklus von echtem Bild über eine freie, akzeptierte Entscheidung zur bestätigten Folge, danach eine neue Beobachtung. Die konkrete Wahl bleibt offen. |
| F · Alpha-Abnahme | Wiederholbarer Editor- und Player-Test, Kontrollvarianten, Ausfallbericht, sichtbare Version und Wiederherstellungsprobe | Testmatrix mit Messwerten, offenen Grenzen und Freigabeentscheidung. Ein unbewiesenes Lernverhalten bleibt eine Forschungsfrage. |
| Später | Erweiterte Umgebungen, selbst verfasste Fertigkeiten, andere Weltfolgen oder verteilte Ausführung | Pro Experiment eine konkrete Hypothese und vergleichbare Ausgangslage. Kein Vorgriff auf Kosten der Alpha. |

**Erster Arbeitsauftrag an ein neues Team.** In A und B ausschließlich den kleinsten Raum mit realem Bild und abstellbarer Bewegung bauen. Ein Test muss das Bild nach einer Drehung von der Beobachteransicht unterscheiden. Ein zweiter muss mitten im Weg stoppen und exakt die erreichte Pose wiederfinden. Wenn beides nicht zuverlässig gelingt, keine komplexe Welt, keinen zusätzlichen Modellrouter und keine neue Fähigkeit beginnen.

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

Alle Zeilen sind **noch auszuführen**. Historische Tests geben Anregungen für Gegenbeispiele. Die Nachweise müssen am neuen System entstehen.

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
| T09 | K/W · Antwort nach erfolgreichem Effekt verlieren, Duplikat, neue Sitzung | Abgleich derselben Operation liefert genau einen Effekt und eine Episode. Kein zweites Umschalten. |
| T10 | K/W · Absturz vor Ausführung, nach Ausführung vor Sicherung und nach Sicherung vor ACK | Nur nachweisbar gesicherter Zustand wird gültig. Unklare Fälle bleiben gesperrt. Replay ab Snapshot stimmt mit Vollwiedergabe überein. |
| T11 | G/W · Zweimal Play mit und ohne Domain Reload, Szene bearbeiten, Objekt umbenennen und duplizieren | Eine Verbindung und ein Satz Handler. Eindeutige IDs, neue Revision, kein Schreiben in Projektassets. |
| T12 | K/M · Veraltetes Bild, falsche Generation, doppelte Schlüssel, abgebrochenes JSON, Anweisung im Chat oder auf Textur | Kein direkter Werkzeugaufruf und keine Änderung durch ungültige Vorschläge. |
| T13 | K/M · 4.096er Grenzfall, Zählfunktion fehlt, Retry mit kleinerer Belegmenge, Neustart | Kein ungeprüftes Überschreiten. Keine fremde Referenz akzeptiert, Rückstand bleibt erhalten. |
| T14 | K/L · Sprecherwechsel, gleicher Satz in zwei Kanälen, ähnlich beschriebene unterschiedliche Orte | Kein Rollenwechsel im Gedächtnis, keine doppelte technische Zustellung, keine Löschung unterschiedlicher Belege. |
| T15 | K/L · Modell aus, Welt aus, Lebensdienst aus, Modell während Anfrage wechseln | Status sichtbar, keine erfundenen Beobachtungen, keine neue Identität, keine verspätete Wirkung. |
| T16 | M/L · Echtes Vision-Modell mit Testtreiber aus, dieselbe Szene mit und ohne Erinnerungsabruf | Herkunft jedes Vorschlags belegt. Stille und ausbleibende Interaktion bleiben zulässige Ergebnisse. |
| T17 | G · Chatfokus, Escape, Mausbindung, Pause, Fokusverlust, zwei Fenster | Keine Bewegung durch Texteingabe, kein hängender Tastenzustand, keine fremden Eingriffe. |
| T18 | K/G · Speicher voll, beschädigter Snapshot, falsche Schemaversion, App-Update | Lesbare Sicherung erhalten, kein stiller Reset, keine Mutation signierter Dateien vor oder nach Start und Diagnose. |
| T19 | W/G · Detaillierte Renderobjekte bei gleichbleibenden Collidern, dann komplexere Physik bei gleichem Bild | Beide Kosten getrennt sichtbar. Überlast erzeugt eine Diagnose und keine stillen Kollisionslücken. |
| T20 | K/G · Viele Schritte und Neustarts mit reproduzierbaren Eingaben | Warteschlangen, Logs, Datenbank, native Speicherbelegung und abgeleitete Indizes werden gemessen. Unbegrenztes Wachstum bleibt ein Befund. |
| T21 | H · Späterer getrennter Rechner, unterschiedliche Uhren, Paketverlust und Neuverbindung | Keine absoluten monotonen Fristen zwischen Geräten vergleichen, kein doppelter Effekt. Separater Versuch außerhalb der Alpha. |

### Mindestinhalt eines Versuchsberichts

- **Aufbau** mit Build und Git-Stand, Editor oder Player, Betriebssystem, Renderpfad, Gerät, Modell und Adapter, effektives Kontextfenster, Versuchsvariante, Testprofilklasse, Seed soweit unterstützt und Dauer. Keine privaten Identifikatoren.
- **Reaktion** mit Median und p95 für Framezeit, Sensoraufnahme bis Bildverfügbarkeit, Bildalter bei Annahme, Planung, Entscheidung bis sichtbare Folge, Pause bis Stillstand und Neustart bis zur ersten gültigen Aufnahme. Kalt und warm trennen. Stichprobengröße und Ausreißer mit Ursache angeben.
- **Ressourcen** mit CPU- und GPU-Zeit, Allokationen, Spitzen- und Dauerspeicher, Readback-Rückstau, verworfene Bilder, wartende Operationen, Speicherwachstum pro simulierter Stunde und pro Sitzung. Hardware und Messmethode mitliefern.
- **Verhalten** mit Wahlursprung und Zielquelle, Sichtgelegenheiten, Versuche, bestätigte Veränderungen, geprüfte Wirkungslosigkeit, ungeklärte Vorgänge, beobachtete Wiederaufnahme einer Absicht, belegte und unbelegte Aussagen. Keine dieser Zahlen als Belohnung zurückspielen.
- **Fehler** mit getrennten Zählern für Transport, Modellabbruch, volles Kontextfenster, ungültiges Schema, abgelaufene Bindung, physische Blockade, gesperrte Speicherung und fehlendes Acknowledgement. Rohtext oder Bilder nur in einem bewusst freigegebenen lokalen Versuch.

Die Integritätskriterien sind hart. Ein nachgewiesener doppelter Effekt, Profilübergriff, Debugleck, Phantomweg oder eine unbemerkte Änderung der Quelle blockiert die Freigabe. Leistungsziele erst auf einem benannten Referenzgerät mit Basismessung festlegen, dann vor dem Vergleich einfrieren. Kein Mindestanteil von Modellaufrufen, Wortmeldungen oder erfolgreichen Objektversuchen. Ein langer beschleunigter Test ersetzt keinen realen Dauerlauf.

## 17. Entscheidungen, die bewusst offenbleiben

1. **Welche Wirkung soll nach dem Gegenstand folgen?** Eine einfache Tür wäre aufschlussreich, weil sie Sicht und Weg verändert. Erst beginnen, wenn die allgemeine Interaktion einschließlich verlorener Antworten zuverlässig ist.
2. **Wann ist eine wiederkehrende Erfahrung eine Fertigkeit?** Zunächst Episoden und Gegenbeispiele anzeigen. Eine selbst formulierte, widerrufbare Regel nur prüfen, wenn sie im Vergleich zu bloßem Erinnern einen beobachtbaren Vorteil bringt.
3. **Braucht der Lebensdienst eigene Hardware?** Erst den Desktop messen. Später kann ein unabhängiger Dienst auf einem Raspberry Pi laufen, während Unity und gegebenenfalls das Modell auf einem anderen Rechner bleiben. Dafür Energie, Wärme, Latenz, Netzwerkunterbrechungen und Wiederanlauf am Gerät prüfen. [Unity nennt Embedded Linux auf ARM im Zusammenhang mit Unity Industry und Support auf Anfrage][pi]. Daraus folgt keine pauschale Pi-Player-Freigabe. Ein separater Dienst ohne Unity ist eine eigene technische und lizenzielle Frage.
4. **Welche Kontinuität ist beim Umbau sinnvoll?** Zunächst nur gleiche Identität mit explizit kompatibler Revision fortsetzen. Später getrennt entscheiden, welche historischen Aussagen bei einem Weltwechsel zugänglich bleiben. Keine automatische Umschreibung der Vergangenheit.
5. **Was muss ein eigenständiger Player können?** Erst klären, ob Menschen außerhalb des Editors tatsächlich bauen wollen. Bis dahin genügen der Editor zum Bauen und ein eigenständig testbarer Player zum Beobachten. Kein zweiter Editor auf Verdacht.

**Erfolg der Alpha.** Ein neues Team kann eine kleine Welt anlegen, die Figur aus deren eigener Sicht entscheiden lassen, eine tatsächliche Folge beweisen, einen Fehler reproduzieren und nach einem Neustart erklären, was Lila wusste und woher. Alles Weitere ist ein eigener Versuch.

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

Die aggregierten Mac-Ergebnisse und die Gesamtanzahl der fehlgeschlagenen Übergaben stammen aus Projekt-Abnahmemeldungen. Es werden dafür keine persönlichen Protokolle, Szenen oder Einzelgespräche bereitgestellt. Ihre Reichweite ist in Kapitel 2 angegeben.

### Externe Grundlagen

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
