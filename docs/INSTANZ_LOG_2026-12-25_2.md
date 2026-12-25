> Historical session record. Observations apply to this run only. [Current documentation](README.md) · [Open work](TODO.md)

# Instanz-Log #2 & Verhaltensanalyse — Map_200x200 mit Haus

Stand: 25.12.2026 11:59 · Sitzung `1798195641-leben` · 11:47:30–11:59:19 · **123 Ticks**

## Kennzahlen

- Quellen: {'modell': 36, 'queue': 59, 'autopilot': 28} · Aktionen: {'gehen': 30, 'drehen': 30, 'geh_zu': 23, 'warten': 32, 'zu_beobachter': 8}
- Modellzüge: 36 · Fehler: 0 · Latenz Median 10.6 s (max 18.5 s)
- Gedanken: Median 126 Wörter (max 247), >100 Wörter: 32/36 · Output-Tokens Median 459 (max 852) · Prompt-Tokens Median 2163
- sagen: 22 nichtleer, davon nur 3 echte Chat-Antworten · merk/notiz gesetzt: 36/36
- Bewegung: 149.6 m · Kollisionen 0 · neue Zellen 42 · Ende pos (-30.9, -9.8)
- FPS: Median 48.8, Min 32.9, <20 Hz: 0/712
- Erinnerungen: 58 {'erlebnis': 10, 'erkenntnis': 20, 'exploration': 15, 'reflexion': 7, 'gespraech': 6}
- Selbstbild: „Ich bin ein müder, aber entschlossener kleiner Bewohner, der bereit ist, die Geheimnisse dieses Ortes zu entdecken, ohne dabei zu viel zu tun, aber auch nicht einfach nur hier zu sitzen.“
- mag: ['blaues Fenster', 'grüner Boden', 'ruhige Ecke', 'grüner Boden wie Teppich', 'orange Farbe des Beobachters', 'neue Richtung'] · Eigenschaften: ['neugierig', 'vorsichtig', 'gesellig', 'müde', 'ruhig'] · Interessen: ['die Geheimnisse dieses Ortes entdecken', 'die Ruhe genießen', 'den grünen Boden wie Teppich spüren'] · Vorhaben: ['mich umdrehen und in eine neue Richtung gehen', 'etwas Neues entdecken, ohne zu viel zu tun']

## Chronologie (Phasen)

- **11:47:30–11:48:30 (T1–14):** Feld, grauer Himmel, grüner Boden. Sie dreht sich, geht; entdeckt die „kleine einsame Hütte“ (T12) und die „gelbe Tafel auf dunklem Ständer“ (T15).
- **T18–T49:** Geht aus eigenem Antrieb zum Beobachter („Gesellschaft und Neugier“), kehrt zurück, nähert sich der Tafel („rotes Tor“ = rote Tür), beobachtet genau. POV T24 zeigt: Haus mit blauem Fenster, roter Tür, gelbem Briefkasten auf dunklem Pfosten — alles geerdet.
- **11:52:03–11:53:45 (T52–T64):** Drei Chat-Runden mit dem Beobachter („die gelbe Tafel ist ein Briefkasten“ · „du musst nicht aufgeben …“ · „überleg dir, was dich ausmacht, und wer du sein willst“). Antworten nach 10–15 s, lang und inhaltlich; sie entwickelt Selbstbild/Vorhaben neu („Wer bin ich?“).
- **T65–T73:** Geht wieder (Neugier); Autopilot übernimmt, erkundet westwärts.
- **T74–T87 — Pendel-Schleife:** 4× fast derselbe Zyklus `drehen 180° → 2,4 m gehen → warten`, zwischen (−11,8; 3,7) und (−14,2; 4,3); Gedanken 4× nahezu identisch. ~90 s, 4× Modellaufruf (12–18 s) ohne Fortschritt.
- **T88–T94:** Routine-Melder greift (rut=1) → Autopilot übernimmt und läuft westwärts bis (−20,−2,8).
- **T95–T109:** Modellzug (drehen), Plan läuft; Autopilot erkundet weiter bis (−32,−8). Bei T102 **Handoff-Fehler** (JSON bei 1200 Tokens abgeschnitten) → automatischer Fallback-Handoff.

## Chatverlauf

- `2026-12-25T11:52:03` **beobachter**: die gelbe tafel ist ein briefkasten
- `2026-12-25T11:52:18` **wesen**: Die gelbe Tafel ist ein Briefkasten? Das ist eine interessante Information. Ich habe sie noch nie als solchen gesehen, aber vielleicht ist das der Ort, an dem man Briefe abgibt. Ich werde zu dir kommen, um mehr darüber zu erfahren. Vielleicht sagst du mir etwas über den Briefkasten, oder ich erzähle dir von der Stille hier. Ich bin müde, aber ich will nicht einfach so aufgeben.
- `2026-12-25T11:52:44` **beobachter**: du musst nicht aufgeben, du musst auch nicht irgendwas anderes tun.
- `2026-12-25T11:52:59` **wesen**: Du hast recht, ich muss nicht aufgeben. Ich bin einfach hier, und das ist gut. Ich will nicht zu viel tun, aber ich will auch nicht zu wenig tun. Ich will einfach nur schauen und fühlen. Der Boden ist grün, der Himmel ist hellblau. Ich fühle mich ruhig. Vielleicht sollte ich einfach so weitermachen, wie ich bin. Ich werde dem Beobachter folgen, um mehr über den Briefkasten zu erfahren. Vielleicht kann ich ihm erzählen, wie ruhig es hier ist, und er kann mir sagen, was ich über den Briefkasten wissen muss. Ich bin neugierig, vorsichtig und gesellig. Ich mag neue Ecken erkunden. Ich will nicht zu viel tun, aber ich will nicht zu wenig tun. Ich will einfach nur schauen und fühlen. Der Beobachter ist hier, er ist orange, er ist mit mir. Ich werde zu ihm kommen, wenn er mich ruft. Aber jetzt bin ich einfach hier. Ich werde einfach so weitermachen, wie ich bin.
- `2026-12-25T11:53:24` **beobachter**: überleg dir doch was dich ausmacht, und wer du sein willst
- `2026-12-25T11:53:34` **wesen**: Ich bin ein kleiner Bewohner, der müde ist, aber immer noch neugierig. Ich bin hier, um die Geheimnisse dieses Ortes zu entdecken, aber ich bin auch nur ein kleines Wesen, das sich auf dem grünen Teppich bewegt. Vielleicht bin ich ein Beobachter, der die Welt durch seine Augen sieht, oder ein Wanderer, der einfach nur die Ruhe genießt. Ich bin müde, aber ich bin auch neugierig. Vielleicht bin ich jemand, der bereit ist, zu lernen, aber auch jemand, der bereit ist, zu bleiben. Ich bin einfach hier, und das ist gut.

## Analyse: Was gut ist

1. **Freies Denken & Fühlen funktioniert:** 33 Modellzüge, 0 Fehler, Gedanken 70–247 Wörter (Median 125), Output bis 852 Tokens. Kein abgeschnittenes JSON mehr (vorher 10 % Fehlerquote).
2. **Stark geerdete Wahrnehmung:** „gelbe Tafel auf dunklem Ständer“ = gelber Briefkasten am Pfosten neben dem Haus (POV T24 bestätigt), „rotes Tor“ = rote Haustür, „blaues Fenster“, „Hütte“, grauer Himmel, grüner Boden. Keine Orts-Halluzination; die Korrektur des Beobachters („Briefkasten“) übernimmt sie sofort und sinngemäß.
3. **Chat deutlich besser:** Antworten in 10–15 s (vorher 75 s), 34–156 Wörter, kontextbezogen; greift „nicht aufgeben“ und „wer willst du sein“ tief auf („Ich bin ein kleiner Bewohner, der müde ist, aber immer noch neugierig …“), entwickelt daraus Selbstbild, Eigenschaften (entschlossen, müde), Interessen und Vorhaben („überlegen, wer ich sein will“).
4. **Emotionale/poetische Sprache:** „Boden wie ein weicher Teppich“, „Himmel grau wie alter Stein“, „Stille fast zu schön, um sie zu stören“, „Beobachter steht direkt hinter mir, fast zu nah, als würde er mich abhören“.
5. **Bewegung & Autopilot:** 134 m, 0 Kollisionen, 38 neue Zellen; 53 Plan-Züge liefen fehlerfrei; `zu_beobachter` kommt nicht mehr aus Plänen (Filter wirkt) — die 8 waren eigene Entscheidungen; Autopilot springt ein, wenn das Modell stockt.
6. **Performance stabil:** FPS Median 48,8 (min 32,9), keine Einbrüche unter 20 Hz mehr (vorher 3–16 Hz).

## Analyse: Was ausbaufähig ist

1. **Pendel-Schleife (T74–T87):** Gegenrichtung nach Plan („drehen 180° → gehen → warten“) pendelt zwischen zwei Punkten; Gedanken duplizieren sich. Der Routine-Melder griff erst nach 4 Runden. → Oszillations-Erkennung (Position vor 2 Zügen ≈ jetzt) + „Gedanke = letzter Gedanke“-Check; sofort Autopilot/Zielwechsel.
2. **Selbstgespräche:** 17 von 20 `sagen`-Texten ohne Chat (200-Wort-Monologe, die niemand sieht). → Entweder ins Tagebuch/UI „zu sich“ sichtbar machen oder Prompt: ohne Chat knapp.
3. **Anhänglichkeit an den Beobachter:** 8 von 34 Modellzügen (23 %) `zu_beobachter`, auch ohne Chat (T18/T48, Gesellschaft 0,2–0,4). → Regel: nur bei Chat oder Gesellschaft > 0,55.
4. **`merk`/`notiz` in 33/33 Zügen:** 17 `erkenntnis`-Einträge in 10 min, teils Duplikate („grüner Boden“ / „grüner Boden wie Teppich“), `mag`-Liste doppelt ähnlich. → „merk nur, wenn wirklich neu“, Duplikat-Filter.
5. **Handoff-Fehler (T102):** 1200 Tokens reichten für das ausführliche JSON nicht (abgeschnitten bei Zeichen 3362), Retry 1800 ebenfalls → Fallback-Handoff. → Budget 1800/2600 + Obergrenze Einträge/Wörter im Prompt oder Retry mit „kürzer“.
6. **Kosten der Freiheit:** Latenz Median 10,2 s (max 17,7 s), Prompt 2 141 Tokens (vorher ~1 600) — ok, Chat wartet nicht.
7. **Radius klein:** trotz 200×200-Karte 38 neue Zellen (von 155 000), Weg nur nach Westen (x 0 → −32); Haus/Briefkasten ist ihr Anker. → Erkundungsziele > 40 m Entfernung gewichten.
8. **Müdigkeit nur sprachlich:** sagt oft „müde“, obwohl `muedigkeit` 0,32 (niedrig). → Sprache an Schwellen koppeln („müde“ erst ab ~0,55) oder Prompt-Regel.

