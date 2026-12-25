> Historical engineering report. Results apply to the stated test conditions. [Current documentation](README.md) · [Open work](TODO.md)

# Phase 2B — Validierung & Kalibrierung der Ähnlichkeits-/Loop-Erkennung

**Datum:** 25.12.2026 · **Methode:** deterministische Stichproben (`tools/calibrate_similarity.py --seed 7`), manuelle Prüfung durch den Agenten, Nachrechnung der Phase-1-Werte. Keine Modellaufrufe.

## 1. Befund: Detektor v1 war an zwei Stellen zu scharf

### 1.1 `theme_fixation` (49 von 95 Selbstaussagen im Altprofil)
- Stichprobe (10 Fälle) geprüft: **10/10 waren KEIN Loop**, sondern anhaltendes Interesse am Gesehenen (Kuh, Haus, Briefkasten) — genau der Fall „ein Wesen beschäftigt sich über längere Zeit mit einem Thema".
- Zusätzlich Fehlerquelle: Modal-/Hilfsverben wie `werde` wurden als Content-Token gezählt („Ich **werde** …" in fast jedem Satz) → Tokens wie `werde`, `möchte`, `neugierig` lösten Treffer aus.
- Beispiel t17: `theme_tokens=['werde','blaue','blume','moechte','neugierig']` bei völlig normaler Beschreibung.

### 1.2 Entitäten-Guard (316 Konfliktpaare im Altprofil)
- `entities()` nahm **alle** großgeschriebenen Wörter inkl. Satzanfangs-Füllwörter („**Auch** das Haus…") und beliebiger Nebennennungen.
- Stichprobe (14 Paare) angesehen: **~12/14 Fehlblockaden** — fast identische Aussagen scheiterten nur an anderer Schlussfloskel:
  - id 121 vs 108 (Jaccard 0,77, Trigramm 0,92): identisch bis auf „…ein Teil dieser Geschichte." vs „…ein weiteres seltsames Detail." → fälschlich Konflikt (`geschichte/teil` vs `detail`).
  - id 138 vs 133: identisch bis auf „…dieser mysteriösen Welt." vs „…dieses mysteriösen Dorfes." → fälschlich Konflikt.
  - 2/14 Grenzfälle: reale Zusatzsätze (z. B. „Ich werde sie nicht vergessen." fehlt in einer Variante) → Behalten beider war richtig, Begründung (`entities`) aber irreführend.
- Korrekte Fälle: `Der Brunnen ist ein Geheimnis` vs `Der Briefkasten ist ein Geheimnis` (Hauptbezug verschieden) und alle Zahlen-Konflikte bei Koordinaten (`x=0, y=-31` vs `x=-2, y=0`, Jaccard 1,0) → diese müssen getrennt bleiben.

### 1.3 Entwicklungs-/Intensitäts-Beispiel von Lukas
- „Ich finde die Windmühle interessant." vs „Ich finde die Windmühle **immer interessanter**." → v2-Vorprüfung: fälschlich `same_claim` (Jaccard 0,5, Trigramm 0,92). Die anderen 4 Paare (möchte herausfinden / interessiert inzwischen weniger …) waren korrekt kein Duplikat.

### 1.4 Was sauber funktionierte (True Positives)
- **Echo-Loops** (Stichprobe 5/5 TP): wörtliche Wiederholungen wie „Die Kuh mit ihren weißen Flecken ist charmant …" über viele Ticks.
- **Opening-Loops** (Stichprobe 5/5 TP): identische Anfänge über ≥3 Aussagen (`weissen flecken charmant` 29×, `bewundere unvergesslichen bilder` 6×, `lila mueder neugieriger` 5×) bei wechselndem Resttext.
- **Zahlen-/Zeit-Guards**: Koordinaten und „war früher" vs „bin gerade" korrekt getrennt (Stichprobe 4/4).
- **`legit_repeat`**: im Altprofil 0 Fälle (keine erneute identische Frage), per Unit-Test abgesichert (2× „wie heißt du?" → kein Loop).

## 2. Änderungen (kalibriert)

| Bereich | Änderung |
|---|---|
| Stopwörter | Modal-/Hilfsverben & Füllwörter ergänzt (`werde`, `möchte`, `kann`, `muss`, `habe`, `war`, `wieder`, `immer`, …) |
| `entities()` | ignoriert Satzanfangs-Wörter („Auch", „Zuerst", …) und Füllwörter; liefert geordnete Entitätskandidaten |
| `primary_entities()` | Hauptbezug = erste 2 Entitätskandidaten in Textreihenfolge (Subjekt/Objekt) |
| Entitäts-Konflikt | nur noch wenn Entitätsmengen **disjunkt** sind ODER der **Hauptbezug** abweicht (Nebennennungen blockieren nicht mehr) |
| Neuer Guard `intensity_or_change` | Zunahme/Abnahme/Zustandswechsel (`immer`, `zunehmend`, `mehr`, `sehr`, `weniger`, `kaum`, `inzwischen`, `mittlerweile`, `plötzlich`, Komparative …) auf einer Seite → kein `same_claim` (Persönlichkeitsentwicklung bleibt erhalten) |
| `theme_focus` vs `theme_fixation` | Wiederkehrendes Thema allein = `theme_focus` (**kein Loop**, „anhaltendes Interesse"). Erst wenn zusätzlich stilistische Wiederholung (`echo_loop`/`opening_loop`) vorliegt → `theme_fixation`. `by_type`-Zählung in Reports. |
| Cluster-Metrik | `duplicate_analysis` liefert getrennt: ähnliche Einträge, sicher zusammenführbare Einträge/Gruppen (DSU nur über exakte + same_claim-Kanten, **keine** transitive Ähnlichkeitsverkettung), potentielles Reduktionspotenzial, Anzahl distinkter Claim-Cluster |

## 3. Kalibrierte Messwerte (Altprofil `mind_alt_20261225-140849` / aktuelles `mind`)

| Messwert | Alt v1 | Alt v2 | Aktuell v1 | Aktuell v2 |
|---|---:|---:|---:|---:|
| Erinnerungen | 126 | 126 | 61 | 61 |
| Einträge mit Near-Duplicate | 74 | 76 | 46 | 46 |
| exakte Duplikatpaare | 4 | 4 | 4 | 4 |
| same_claim-Paare | 29 | **266** | 3 | **19** |
| ähnlich + Bedeutungs-Konflikt | 375 | **139** | 218 | **202** |
| – davon entities | 316 | **11** | 19 | **0** |
| – numbers / negation / time | 50 / 48 / 34 | 50 / 49 / 34 | 199 / 0 / 3 | 199 / 0 / 3 |
| sicher zusammenführbare Einträge | – | **48 in 11 Gruppen** | – | **18 in 5 Gruppen** |
| potentiell reduzierbar (ohne Verlust) | – | **37** | – | **13** |
| distinkte Claim-Cluster | – | **89** | – | **48** |
| Selbstaussagen: opening / echo | 12 / 29 | 12 / 29 | 5 / 6 | 5 / 6 |
| – theme_fixation | 49 | **0 (Klassifikation)** | 21 | **0** |
| – theme_focus (neu, kein Loop) | – | **47** | – | **21** |
| – normal | 5 | 7 | 1 | 1 |

- Altprofil `by_type`: echo_loop 41, opening_loop 12, theme_fixation 39 (nur als Zusatztyp bei Echo/Opening), theme_focus 47 — d. h. die 39 Themenfixierungen sind **immer** gleichzeitig Echo/Opening, nie ein reines Themeninteresse.
- Chat Altprofil (6 Antworten): echo_loop 1, theme_focus 4, normal 1 (war vorher fälschlich 4× theme_fixation).
- **Interpretation:** ~37 von 126 Alt-Einträgen (29 %) sind sicher redundante Wiederholungen derselben Aussage (größte Gruppe 24 Einträge: die immer gleiche „Kuh mit weißen Flecken"-Formel). Die frühere Zahl „59 % Near-Duplicate" war korrekt als Ähnlichkeitsmaß, aber **nicht** als „überflüssig": von 76 ähnlichen Einträgen sind nur 48 sicher zusammenführbar; 28 sind verwandte, aber eigenständige Aussagen (z. B. ergänzende Sätze, andere Objekte).

## 4. Prüfkategorien (True/False Positive/Negative — Stichproben)

| Kategorie | Geprüft | TP | FP | FN | unsicher | Bemerkung |
|---|---:|---:|---:|---:|---:|---|
| Erkannte Duplikate (same_claim v2) | 10 | 8 | 0 | – | 2 | 2 mit Zusatzsatz („nicht vergessen" fehlt) → Behalten wäre auch ok |
| Nicht erkannte Duplikate (FN-Kandidaten) | 6 | – | – | 4 | 2 | z. B. „Die Windmühle ist interessanter als die Geschichte der Kuh…" vs „Die Windmühle ist mein neues Hauptinteresse…" → unter Schwelle, bleiben beide (gewollt konservativ) |
| Themenfixierung v1 | 10 | 0 | 10 | – | – | waren Themenfokus, kein Loop → v2 `theme_focus` |
| Opening Loops | 5 | 5 | 0 | – | – | identischer Anfang bei ≥3 Aussagen |
| Echo Loops | 5 | 5 | 0 | – | – | wörtliche Wiederholung |
| Legitime Wiederholungen | 2 (Unit) | 2 | 0 | – | – | gleiche Frage nach dem Namen → `legit_repeat` |
| Entitäten-Konflikte v1 | 14 | 2 | 12 | – | – | nach Kalibrierung nur noch 11 Konfliktpaare im Altprofil; Stichprobe: „Kuh mit weißen Flecken" vs „Kuh neben dem Zelt" = TP |

**Einschränkung:** Die Bewertung ist eine manuelle Agenten-Stichprobe, keine unabhängige Annotation; die FN-Zahlen sind Näherungen (ohne Ground Truth nicht exakt bestimmbar). Sie begründen die Kalibrierung, ersetzen aber keine größere Validierungsstudie.

## 5. Tests

- `tests/test_phase1.py` erweitert/angepasst: `theme_focus` ≠ Loop; `theme_fixation` nur mit Stil-Wiederholung; Entitäts-Guard kalibriert (Schlussfloskel blockiert nicht, Hauptbezug schon); Entwicklungsbeispiele (5 Paare) kein Duplikat inkl. `intensity_or_change`.
- Alle bisherigen Tests grün (Details im Abschlussbericht).

## 6. Empfehlung für Phase 2C (Write-Time-Dedupe)

- Nur `same_claim` + exakte Treffer zusammenführen; Schwellen aus `policy.similarity` (`jaccard_same` 0,70 / `trigram_same` 0,80).
- `exploration`/Navigationsereignisse, Objektinteraktionen, Körperzustände, Präferenz-/Selbstbild-/Absichtsänderungen und bestätigte Ereignisse von Text-Dedupe ausnehmen (eigene Zähler, s. Auftrag Punkt 3/4).
- Bei `same_claim`-Treffer: bestehenden Eintrag um `mention_count`/`last_mentioned` ergänzen, Originaltext in `memory_mentions.jsonl` archivieren, keinen neuen Eintrag anlegen.
- Cluster nur als Kennzeichnung (`cluster_id`) für verwandte, nicht zusammengeführte Aussagen — keine transitive Zusammenführung (DSU nur über sichere Merge-Kanten ist die Obergrenze).
