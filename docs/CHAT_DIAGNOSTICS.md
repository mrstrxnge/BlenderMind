# Live-Chat untersuchen

## Befund zu Run 1798308040-leben

Grundlage sind Lukas' Run-Bericht und der Code bei `c1de688`. Die Originaldateien und der exakte Build des Laufs lagen bei der Analyse nicht vor.

**Die wahrscheinlichste Ursache für ausweichende Antworten ist die Konkurrenz zwischen dem Gespräch und dem laufenden Aktionsauftrag.** Der alte Aufruf zeigte die neue Nachricht mitten im Weltzustand. Danach folgten unter anderem letzte Aktionen, Notizbuch und Episoden. Der letzte Text forderte eine Bewegung oder andere Aktion. Jedes nichtleere `sagen` wurde als Chatantwort verbucht, auch ein themenfremder Kommentar. Die 12 Veröffentlichungen belegen daher nur, dass Text ausgegeben wurde.

- Die aktuelle Nachricht war durch das frühe Archivieren auch schon im Verlauf. Eine weitere Nachricht konnte eine laufende Antwort verwerfen. Ein einziger Text schloss danach die gesamte Warteschlange ab. Bei mehr als drei Nachrichten fehlte der Rest im Block für aktuelle Eingaben. Im Bericht sind zwei Paare dokumentiert. Die Dreiergrenze erklärt diese Paare nicht.
- 86 der 98 Äußerungen entstanden außerhalb des Chats. Wiederkehrende Formulierungen konnten über Selbstbild, Reflexion und Erinnerungen immer wieder zur Verfügung stehen. Dass bei geringer Körpermüdigkeit 97 von 101 Ausgaben im Feld `denken` Müdigkeit erwähnen, passt zu dieser Erklärung. Ein konkreter Kausaleffekt einzelner Felder ist damit noch offen. Das 1400er Budget schätzt nur den Zustandstext. Die Serverzählung umfasst weiteren Kontext.
- Fehlende Handoffs können bei Rückfragen Kontext kosten. Ein JSON-Fehler am Ende einer Zeile allein belegt kein Tokenlimit. Entscheidend sind `finish_reason`, Ausgabelimit und die Versuche davor. Der bisherige Handoff-Worker verlor die Diagnose des Fehlers.
- Die App wartete beim Stoppen bis zu 32 Sekunden. Python wartete zuerst auf die Modellwarteschlange und führte danach Handoff und Reflexion aus. Ein erzwungenes Ende vor der Summary ist möglich. Der Run-Bericht allein kann das nicht bestätigen.
- Die Modell-ID stammte vom Start. Der Einbruch der Geschwindigkeit und die Störung beim Wechsel sind plausible Indizien. Sechs spätere Modellzüge reichen für eine Qualitätsaussage zum 14B-Modell nicht aus.
- 199 von 322 Schritten entsprechen 61,8 %. Die drei Quellen ergeben bereits 322. Fehler und Fallbacks können dieselben Schritte betreffen. Die mentale Last wächst pro Modellzug um 0,03 und halbiert sich ohne Schlaf in 600 Sekunden. Bei etwa 14 Sekunden zwischen Modellzügen übersteigt der Zuwachs den Abbau selbst nahe 1. Das erklärt den hohen Wert, belegt aber keinen Zusammenhang mit ausweichenden Antworten.

## Was sich im Chat ändert

Eine freie Nachricht bekommt einen eigenen Gesprächszug. Neue freie Nachrichten warten in Eingangsreihenfolge. Ein ausdrückliches Kommando kann weiterhin unterbrechen. Der Parser lässt zum Beispiel „Warum kommst du zu mir?“ als Frage durch. Die Erkennung ist regelbasiert. Bei unerwarteten Bewegungen zuerst die ermittelte Route prüfen.

Die aktuelle Nachricht steht am Ende des Textteils im Modellaufruf. Offene Eingaben fehlen im Verlauf und in den wiedergegebenen Beobachteraussagen. Frühere Beiträge erhalten im Chat bis zu 360 Zeichen pro Beitrag. Die Antwort bleibt Teil der normalen strukturierten Aktion mit Kamerabild. Es gibt keine zweite Bewertungs-KI, keine vorgegebene Antwort und keine Unterdrückung von Wiederholungen.

Nach zwei leeren Antworten geht es mit der nächsten Nachricht weiter. Ein technischer Fehler zählt separat. Nach drei gescheiterten Modellzügen für eine Nachricht erscheint ein Systemhinweis. Die Warteschlange lebt im RAM. Beim Stoppen noch ausstehende IDs stehen in der Diagnose. Ein Neustart versendet sie nicht automatisch erneut.

## Auswertung im Repository

```bash
run="$HOME/Library/Application Support/BlenderMind/runs/1798308040-leben"
python3 tools/chat_report.py "$run"
python3 tools/chat_report.py "$run" --show-text
python3 tools/chat_report.py "$run" --find müde
python3 tools/chat_report.py "$run" --tick 410 --json
```

Der Bericht liest nur. Das funktioniert auch ohne Summary. Bei alten Runs erscheinen rekonstruierbare Antworten mit einer lokalen Kennung pro Tick. Die ursprüngliche Zuordnung einer gebündelten Antwort lässt sich daraus nicht wiederherstellen. Mit `--show-text` zeigt der Bericht private Nachrichten, Antworten und häufige erste Wörter. Ausgabe und Rohlogs lokal halten.

1. In `messages` die Route prüfen. `command` lief über den Parser. `pending` hat noch keinen dokumentierten Abschluss. `history` zeigt auch verworfene oder abgelaufene Versuche. `latency_ms` beginnt beim Einlesen in Python.
2. Unter `request_id` den Kontext in `context_audit.jsonl`, die Versuche in `diagnostics.jsonl` und das Ergebnis in `log.jsonl` und `chat_gate.jsonl` verbinden. Der Tick allein ist bei verworfenen Aufrufen mehrdeutig. `chat.jsonl` verbindet neue Fragen und Antworten über `message_id` und `reply_to`.
3. `published` heißt ins Chatarchiv geschrieben. `no_shared_terms` meldet fehlende gemeinsame Inhaltswörter. Bei „Wie können wir das ändern?“ kann eine gute Antwort völlig andere Wörter verwenden. `exact_repeat` und `reused_phrases` verweisen auf frühere Ticks, auch außerhalb des Chats. Letzteres markiert mindestens drei übereinstimmende Vierwortfolgen mit einem früheren Tick. `other_matches` zählt weitere Antwortwörter aus den Kontextkanälen. Kein Signal bewertet allein die Bedeutung.
4. `--find` sucht ohne Beachtung der Großschreibung nach einer Zeichenfolge in den protokollierten Feldern. Ein Treffer wird je Feld und Tick einmal gezählt. `--tick` grenzt Nachrichten, Versuche und Suchtreffer ein. Gesamtzahlen beziehen sich weiterhin auf den Run.
5. `diagnostics.jsonl` enthält keine zusätzlichen Gesprächstexte oder Bilder. Modellnamen aus der Antwort erhalten Vorrang vor dem Startwert. `model_source=configured` ist unbestätigt. `loop_events.jsonl` enthält jetzt auch Ausschnitte freier Äußerungen. `run_summary.json` mit `phase=stopping` ist vorläufig. `complete` enthält die aggregierte Chatdiagnose. Ein abgebrochener letzter JSONL-Eintrag wird gezählt und übersprungen.

## Abnahme auf dem Mac

Mit einer Profilkopie nacheinander eine offene Frage, eine Rückfrage mit „das“, eine Korrektur und zwei schnelle Nachrichten senden. Auch direkt während eines Modellwechsels testen. Die Frage und die veröffentlichte Antwort paarweise lesen. Prüfen, ob der Bezug zur letzten Antwort erhalten bleibt, ob die Korrektur berücksichtigt wird und ob statt einer Begründung nur dieselbe Szene beschrieben wird. Bei unklaren Fällen den vorherigen Beitrag hinzunehmen. Ergebnisse pro Modell getrennt halten. Ein erfolgreicher FakeBrain-Test prüft die Zustellung und kann diese inhaltliche Abnahme nicht ersetzen.
