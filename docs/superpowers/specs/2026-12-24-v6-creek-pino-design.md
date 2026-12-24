# v6 — Creek Village, keine Objektlisten, Pino komplett (24.12.2026)

Ziel (Lukas): „ein eigener kleiner Pino, nur auf mich abgestimmt, keine 1:1-Kopie" — und: nichts
hartcodieren (keine Aufgaben, keine Objekte, keine Bälle). Die KI **sieht** einfach (Kamerabild)
und entscheidet selbst.

## Map: Creek Village (aus `~/Downloads/Creek_Village_V5_Complete_v05`, unverändert genutzt)

- Quelle: `assets/creek/Creek_Village_V5.blend` (JadeRealms Commercial-1.0, Nutzung im Werk erlaubt;
  kein Weiterverkauf der Rohmodelle — siehe `assets/creek/MODEL_LICENSE.txt`, `README-CreekVillage.md`).
- `world/build_creek.py` (ersetzt `build_camp.py`): Dorfkern 52×50 m (x −15..37, y −18..32),
  Gras-Büschel (`V5_*`) entfernt, 4 317 Objekte → 31 Material-Meshes (`cv_*`, ~1,5 M Tris),
  1,5 M-Tris-USDZ 51 MB (Y-up), world.blend 97 MB.
- **Physik statt Objektliste:** Begehbarkeit per Raycast (0,5 m-Raster): Boden/Holzstege/Brücke
  (Whitelist), Neigung ≤ 0,7 m pro Zelle, Wasser (z ≤ 1,4) und Dächer blockiert; größte
  Zusammenhangskomponente = 6 504 Zellen; Blocker = Zeilen-Merge der übrigen Zellen + Kartenrand.
  Höhenkarte 1 m (52×50) → `height_at()` bilinear (Blender/SceneKit/App), `ground_z` 4,6.
- `world/city.json` enthält NUR: `name`, `bounds`, `ground_z`, `heightmap`, `spawn`, `blockers`.
  Keine `objects`, keine `sight`, keine `balls`.
- Spawn: offene Wiese südlich des Dorfes (~24,5; 2,5), Blick Norden zum Dorf.

## Keine Objekte / Ziele / Bälle mehr

- `agent/worlddata.py` neu: nur Physik (Kollider-Index, Grenzen, Höhenkarte, Statistik). Entfernt:
  `OBJECTS`, `SIGHT_OBJECTS`, `BALL_NAMES`, `target_points`, `find_path`, `describe_objects`, `World.balls`.
- `agent/act.py` neu: Aktionen `gehen` (relativ, 1,2 m/s, max 3 s), `drehen`, `warten`, `malen`
  (Hobby, PNG). `gehe_nach` / `_navigate` entfernt.
- `agent/observe.py`: kein „Im Blickfeld" mehr (keine Objektnamen); erster Satz „Du lebst in
  Creek Village. … Du siehst dein Kamerabild."; Abstände, Beobachter, Bedürfnisse, Angebot,
  Fähigkeiten, Erinnerungen, Chat, Aktion, Notizbuch, Hinweis.
- `agent/brain.py`: `ALLOWED_ACTIONS = (gehen, drehen, warten, malen)`; Schema ohne `ziel`;
  Prompt ohne Ortsnamen/Objektbeispiele: „Es gibt keine Objektliste und keine festen Ziele: was du
  siehst, erkennst du selbst im Bild". `plan` = 0–2 Folgezüge als Strings (z. B. „drehen 90 0.5",
  „gehen 0 2", „warten 3", „malen Katze"). `decide(..., fast=False)` (CLASSIFY).
- `agent/mind.py`: `seen`/`note_seen`/`sight_objects` entfernt; `beduerfnisse`, `faehigkeiten`,
  `kunst` bleiben.
- `agent/scene.py`: `char_root`/Beobachter auf `W.height_at(x, y)`; keine Bälle.
- App `GameScene.swift`: `CityBlob` nur `name/bounds/spawn/blockers/ground_z/heightmap`;
  `LiveState` ohne `balls/held/door_open`; `groundHeight()` bilinear; Kamera/Figur/Spieler auf
  Bodenhöhe; Grenzen aus `bounds` (±0,35 m).

## Pino-Rest (jetzt komplett)

- **DELTA**: `live.py` merkt sich die Signatur der Kontextblöcke (Selbst, Handoff, Unverlierbar,
  Erinnerungen, Chatverlauf); unverändert → Blöcke werden weggelassen, Zustandstext sagt
  „(Selbstbild, Handoff, Erinnerungen und Chatverlauf sind unverändert seit dem letzten Tick.)".
- **CLASSIFY**: Stufe `fast` (ohne Chat, keine Langeweile ≥ 35, kein Rut, letzte Aktion warten/gehen/
  drehen) → `brain.decide(fast=True)` (max_tokens 120 statt 140); sonst `quality`; `skip` = Queue/
  Autopilot. Log-Feld `stufe` + Event `klassifiziert`.
- **EXPLORE**: `pino.rut_score(act_hist, pos_hist)` (4× drehen, 4× gleiche Gehrichtung, 5 Züge am
  Fleck) → Hinweis im Zustandstext, Event-Feld `rut`.
- **ADAPT**: `pino.heartbeat_factor(needs)` — Müdigkeit > 0,6 → 1,5× langsamerer Takt, Neugier > 0,75
  → 0,7×; geht in `LC.tick_due(min_tick_s * Faktor)`.

## Tests (Stand)
- pure: 88 OK (`test_pure`, `test_nav`, `test_brain`, `test_mind`, `test_live_pure`, `test_context`, `test_pino`).
- Blender-Szene: 6 OK; Live-Blender (Fake-Brain): siehe Lauf.
- Echter 4B-Lauf: siehe `docs/ACCEPTANCE.md` (Nachtrag v6).
