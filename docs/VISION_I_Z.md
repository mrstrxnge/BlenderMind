# BlenderMind – verbindliche Kernvision A–Z

Stand 25.12.2026. Ein einzelnes dauerhaftes Wesen in einer veränderlichen Blender-Welt, mit subjektiver Wahrnehmung, Erinnerungen, eigenständigen Zielen und individueller Entwicklung. Der Mensch bleibt Beobachter und Gesprächspartner. Keine Behauptung von Bewusstsein.

Dieser Plan ersetzt die alphabetische Ausbaupflicht. Bestehende funktionierende Module behalten; keine Neuimplementierung von A–H, keine Datenlöschung. Die frühere Vision I–Z ist historische Referenz in Git. Bei Konflikten gilt dieser Plan.

## Umfang und Entscheidungen

| Phase | Entscheidung | Vertrag |
|---|---|---|
| A | Behalten | Zeit und Bedürfnisse genau einmal verrechnen; Pause ist keine Ruhe. |
| B | Behalten | Erreichbare Ziele aus vorhandener Navigation wählen. |
| C | Behalten | Autopilot ohne Modell; Chat, Stop und Aufgaben haben Vorrang. |
| D | Behalten | Nur bestätigte Erlebnisse als Fakten speichern. |
| E | Behalten | LLM formuliert Absichten; Controller validiert und löst Ziele auf. |
| F | Vereinfachen | Vorhandene explizite Objektbeziehungen behalten, keine Interaktionssimulation. |
| G | Behalten | Blickvorschau ohne Änderung der Physik. |
| H | Behalten | Begrenztes Lernen aus bestätigten Ergebnissen. |
| I | Behalten | Versionierte Ereignisse, eindeutige IDs, validierte Zeit und Ergebnisse. |
| J | Behalten | Sichtbarkeit, Aufmerksamkeit, POV; keine unsichtbaren Weltfakten. |
| K | Behalten | Stabile Objektidentität und Weltrevision; Abwesenheit ist keine Zerstörung. |
| L | Behalten | Begrenzter episodischer Abruf mit Quellen, Alter und Relevanz. |
| M | Vereinfachen | Bestehende Bedürfnisse, Wohlbefinden und mentale Belastung; keine neue Emotionsmatrix. |
| N | Zusammenführen | Mit H: einfache Erfolgsschätzung; Unterbrechung neutral, kein doppeltes Lernen. |
| O | Behalten | Eigene Motive und ein aktives freies Ziel; begrenzte offene Ziele nur bei Bedarf. |
| P | Vereinfachen | Kurze überprüfbare Pläne, bestehende Navigation, begrenzte Versuche. Kein GOAP. |
| Q | Behalten | Interessen und langsame Persönlichkeitsentwicklung aus Erfahrung, keine vorgegebenen Hobbys. |
| R | Vereinfachen | Aussagen mit Herkunft und Unsicherheit, offene Fragen bei relevanten Widersprüchen; keine allgemeine Wissensdatenbank. |
| S | Zusammenführen | Biografie als Ansicht auf Journal und Gedächtnis, kein eigener Zustandsbesitzer. |
| T | Vereinfachen | Ruhe, Erholung, Konsolidierung; keine Traumsimulation als Entwicklungsziel. |
| U | Behalten | Natürliche Bewegung, Blick und Ruhe; Rig erst an Originalszene prüfen. |
| V | Behalten | Ein Modellzugriff gleichzeitig, Prioritäten, TTL, veraltete Antworten verwerfen. |
| W | Streichen als Ausbauziel | Kein verpflichtender separater Mind-Prozess; Fehlerbehandlung in bestehender Laufzeit bleibt Pflicht. |
| X | Vereinfachen | Sichere Speicherung, Migration, Wiederanlauf und diagnostisches Replay. Keine physischen Forks oder Zeitreisen. |
| Y | Ausgeschlossen | Keine weiteren KI-Bewohner, KI-zu-KI-Kommunikation, Mehragentenphysik oder Gesellschaft. |
| Z | Vereinfachen | Einzelagenten-Regression, Langzeittest, Performance und echte App-Abnahme. Keine Forschungsplattform. |

## Acht Kernsysteme und Abnahme

1. **Welt (F, K):** bestehende Exportpipeline, NavGrid und Hot-Reload behalten. Stabile IDs bei Rename; Kopie erhält neue ID; defekter Export darf keine Massen-Abwesenheit erzeugen. Keine ungefragte Änderung der Quelldatei.
2. **Wahrnehmung (J):** physische Karte nur für sichere Navigation; subjektives Wissen nur aus sichtbaren Beobachtungen und gekennzeichneten Aussagen. Test: Brücke hinter Wand verschieben, alter Ort erst bei Sicht als nicht gefunden, neuer Ort erst bei Sicht bekannt. Keine automatische Enthüllung beim Reload.
3. **Innerer Zustand (A, M, T):** bestehende Bedürfnisse und Affektwerte nutzen, nicht duplizieren. Zeit exakt einmal abrechnen; Ruhe mit Hysterese; Chat unterbricht; Pause zählt nicht als Schlaf. Offline-Ruhe optional, keine erfundenen Erlebnisse.
4. **Gedächtnis (D, H, I, L, N, Q, R, S):** Journal als Ereignisgrundlage, begrenzter Abrufindex, Arbeitskontext. Quellen-IDs, Alter, Relevanz; Aussagen bleiben Aussagen. Interessen aus wiederholten bestätigten Erfahrungen, langsame begrenzte Anpassung. Biografie aus Ereignissen. Tests: Duplikate, Replay, falsche Modellbehauptung, Verfall, Neustart, keine doppelte Lernwirkung.
5. **Entscheidung (B, C, E, O):** Bedürfnisse, Erinnerungen und Kosten bewerten. Explore, revisit, investigate, rest; Gespräch mit Mensch. Ein aktives freies Ziel, Hysterese und Abbruch. LLM für Sprache, Bildinterpretation, komplexe Absichten und Reflexion; kein LLM pro Wegpunkt. Keine erfundenen Ziele oder Koordinaten als physische Wahrheit.
6. **Handlung (P):** ein Controller, vorhandenes A*, kurze Pläne und bestätigte Ergebnisse. Test: Wandänderung, Stop, unerreichbares Ziel, Chat-Unterbrechung; kein Phantom-Erfolg.
7. **Körper (G, U):** vorhandenes Playback, flüssige Übergänge und Blick; optionale IK nur nach Rig-Prüfung. Animation verändert keine Kollisionsresultate.
8. **Laufzeit und Persistenz (I, V, W-Rest, X, Z):** ein Zustandsbesitzer, ein Writer pro Stream, kompatible Nutzerdaten, atomare/validierte Ereignisse, versionierte Snapshots, Wiederanlauf. Modellfehler und Timeout dürfen Stop nicht blockieren. Alte Antworten nach Generationwechsel verwerfen. Diagnose-Replay ohne neue Modellaufrufe. Einzelagenten-Langzeittest und echte Mac-Abnahme.

## Reihenfolge

1. A–H und bestehende I–Z-Teile in Originalwelt, macOS-App und echtem llama-server abnehmen. Keine neuen Systeme vor Diagnose.
2. Ereignisvalidierung, Persistenz und Modell-/Controller-Fehlerbehandlung (I, X, V).
3. Wahrnehmung und stabile Identität (J, K).
4. Erfahrungsgedächtnis, Quellen und Biografie (D, L, R, S).
5. Motivation, Lernen, Interessen und kurze Pläne (H, M, N, O, P, Q).
6. Ruhe und Erholung (T).
7. Körper und Darstellung (G, U).
8. Langzeitstabilität und Performance (Z), laufend Regressionstests.

## Nicht-Ziele und Altbestand

Y ist ausdrücklich ausgeschlossen. Keine neuen Mehragentenfunktionen. Das Labor ist jetzt auf genau einen Bewohner beschränkt. Alte Streams bleiben lesbar. Fork- und Remote-CLI-Funktionen sind Altbestand, keine Produktanforderung; nicht automatisch starten, nicht weiter ausbauen, nicht ohne Abhängigkeitsprüfung löschen. Keine neuen Träume, universellen Planer, Objektmanipulation, festgelegten Hobbys oder alternativen Lebensverläufe. Keine zusätzlichen Prozesse ohne konkreten nachgewiesenen Bedarf und neue Freigabe.

## Definition fertig

Ein Wesen erkundet, besucht bekannte Orte erneut, bemerkt sichtbare Änderungen, erinnert sich quellengebunden, lernt, ruht, reagiert auf den Menschen und behält seine Identität nach Neustart. Keine Kollision durch neue Logik, keine falsche Ankunft, keine veraltete Modellaktion nach Stop. Tests mit FakeBrain plus echte Originalwelt, Mac/Swift und echtes Modell; 10k Headless-Schritte eines Agenten, Replay-Gleichheit, Laufzeit/Token/Fehler messen. Unter 10 ms/Schritt bleibt Benchmarkziel, keine Garantie. Fehlende Abnahmen offen kennzeichnen. Bestehende Tests und Datenkompatibilität erhalten.

## Historischer Stand

A–H laut Handoff implementiert; I–Z teilweise. 132 Python-Tests und frühere Blender-Tests dokumentiert, aber keine erneute Ausführung bei dieser Planänderung. Originalwelt, echtes Modell, Mac-Build und Hot-Reload-Abnahme weiterhin offen. Details und frühere Messwerte in HANDOFF.md und Git-Historie.
