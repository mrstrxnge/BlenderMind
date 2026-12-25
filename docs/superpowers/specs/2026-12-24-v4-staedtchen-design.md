> Historical design. Use the current [A–Z scope](../../VISION_I_Z.md) for implementation decisions. [Current documentation](../../README.md) · [Open work](../../TODO.md)

# BlenderMind v4 — Figur & fertige Map (Designspezifikation)

Datum: 2026-12-24 · Status: umgesetzt · ersetzt die graue Hof-Primitiven-Welt (v1–v3)

## 1. Ziel

- Das Wesen ist jetzt eine **kleine Low-Poly-Figur** (Roboter), der Beobachter eine zweite Figur (Ritter, orange).
- Die Umgebung ist eine **kleine, fertig gestaltete Map aus dem Netz** (CC0) statt selbstgebauter Primitiven.
- Die Spiellogik (Kollision, Sicht, Navigation, Zustandstext) arbeitet auf den **aus der Map abgeleiteten Daten**.

## 2. Assets (alle CC0 1.0, siehe `assets/README.md`)

| Asset | Quelle | Rolle |
|---|---|---|
| `assets/city/medieval_mmo_starter_realm_scene.glb` (5,0 MB) | 3dassets.dev „Medieval MMO Starter Realm" – Starter-Scene (eine GLB, fertig gestaltet) | Map; beim Bau wird das ummauerte Städtchen (|x|,|y| ≤ 21) herausgeschnitten, die Außenland-Teile werden verworfen |
| `assets/chars/character-robot.glb` (265 KB) | Kenney „Mini Characters" (40 CC0-Figuren, animiert) | **KI-Figur** (1,25 m, Idle-Pose) |
| `assets/chars/character-knight.glb` (258 KB) | Kenney „Mini Characters" | **Beobachter-Figur** (1,35 m, orange eingefärbt) |

Die Figuren sind echte kleine Low-Poly-Figuren (≈ 780 Dreiecke, `colormap.png`-Textur), damit die Texte „kleine Figur"/„orange Figur" stimmen.

## 3. Weltbau: `world/build_city.py` (Blender, headless)

`blender -b --python-exit-code 1 -P world/build_city.py` erzeugt deterministisch:

- **`world/world.blend`** (1,7 MB) – Städtchen (216 Bauteile, 118 k Dreiecke) + `char_root` (mit Roboter-Figur `char_model` + Kamera `char_camera`, 14 mm, 82°-Neigung, z = 1,6 m) + `observer_root` (Ritter, orange, standardmäßig versteckt) + Bälle + Sonne/Fülllicht/Himmel + `god_camera`.
- **`world/city.usdz`** (4,8 MB) – statisches Städtchen für SceneKit (App-Fenster), per Blender-USD-Export.
- **`world/char_robot.usdz`** (82 KB) – Roboter-Figur (mit Textur) für SceneKit.
- **`world/city.json`** – Logik-/Kollisionsdaten:
  - `spawn` (1,0, −8,5, Blick Nord), `half` 20, `walk_lim` 18,9, `ball_radius` 0,16
  - `objects`: 28 semantische Objekte mit Anzeigename, Position, Bounding-Box
  - `sight`: Reihenfolge für „Im Blickfeld" (alle 28)
  - `blockers`: 70 Kollisions-Rechtecke `[x0, y0, x1, y1]`
  - `balls`: Startpositionen rot/blau

**Kollisionsregel:** Nur Bauteile mit größter Ausdehnung ≥ 2,6 m blockieren (Häuser, Mauer, Türme, Stadttor, Marktstände, Brunnen …), Kanten um 0,35 m eingerückt (Dachüberstände/BBoxen verstopfen keine Gassen). Kleine Requisiten (Karre, Fass, Kiste, Bank, Tisch, Laternen …) sind Durchlauf-Deko. Ergebnis: 70 Blocker, **656 erreichbare 1-m-Zellen**, alle 28 Objekte von überall erreichbar (BFS geprüft).

## 4. Semantische Objekte (Ziele für `gehe_nach`)

`brunnen, taverne, rathaus, laden, bank, kirche, schmiede, kueche, kaserne, haus_gross, haus_mittel, haus_klein_1, haus_klein_2, huette, wachturm, pfeilmacher, tor, markt_1, markt_2, markt_3, tisch, sitzbank, kiste, fass, karre, amboss, red_ball, blue_ball`

- Anzeigenamen: Brunnen, Taverne, Rathaus, Laden, Bank, Kirche, Schmiede, Küche, Kaserne, großes/mittelgroßes/kleines Haus, Hütte, Wachturm, Pfeilmacher, Stadttor, Marktstand 1–3, Tisch, Sitzbank, Kiste, Fass, Handkarre, Amboss, roter/blauer Ball.
- `gehe_nach`: Annäherungspunkte werden aus der Objekt-Box berechnet (16 Richtungen, 0,6 m Abstand, frei + Blick zum Objekt); Bälle: Ring 0,55 m.
- Bälle: rot bei (2,0, 0,4), blau bei (4,4, −1,8) auf dem Marktplatz.

## 5. Aktionsraum (v4)

`gehen`, `drehen`, `warten`, `gehe_nach` (Aktion `oeffnen`/Tür entfällt — die Map hat kein interaktives Tor; `ziel` nur für `gehe_nach`). Prompt: „Du bist ein kleiner Roboter, der in einem kleinen Städtchen lebt", Ziel-Liste wird aus `W.SIGHT_OBJECTS` in den Prompt eingesetzt.

## 6. Code-Änderungen

- `agent/worlddata.py` neu geschrieben: lädt `world/city.json` (Objekt-Boxen, Blocker, Spawn, Bälle); `all_colliders`, `target_points` (Box-Rand + Abstand), `find_path` (0,5-m-Raster, `WALK_LIM`), `cell_of`, `reachable_cells` (1-m-Raster), Prädikate.
- `agent/act.py`: `_open_door` entfernt, `visited_cells` über `W.cell_of`, Ziel-Hinweis aus `W.SIGHT_OBJECTS`.
- `agent/observe.py`: `_object_point` generisch aus `W.OBJECTS`/Bällen (Sichtbarkeitsradius 0,55·Größe), Einleitung „Du lebst im Städtchen.", `visible_objects` über `W.SIGHT_OBJECTS`.
- `agent/scene.py`: nur noch `char_root`, Bälle, `observer_root` ein/aus (Figur liegt fertig im Blend).
- `agent/brain.py`: 4 Aktionen, neuer Prompt (Städtchen, Ziele dynamisch), Reflexions-/Memory-Prompt angepasst.
- `agent/mind.py`: `sight_objects()` lazy aus `worlddata` statt fester Liste.
- App (`GameScene.swift`): lädt `world/city.usdz` (SceneKit kann USDZ direkt), `world/char_robot.usdz`, Bälle als Kugeln, Kollision aus `city.json` (`blockers`, `walk_lim`), Spawn aus `city.json`; SCNScene-Laden ist `try` (neues SDK).
- Entfernt: `agent/layout.py`, `tools/export_layout.py`, `world/layout.json`, `world/build_world.py`, `tests/test_layout.py`.

## 7. Tests

- `tests/test_pure.py`, `test_nav.py`, `test_brain.py`, `test_mind.py`, `test_live_pure.py` auf das Städtchen umgeschrieben (75 Tests grün): Spawn-Raycasts, Sichtbarkeitslisten, Wandtest datengetrieben, gehe_nach zu Brunnen/Ball/Küche (Mehrschritt), Validierung (greifen/ablegen/oeffnen → warten), Freilauf, Coverage (656 Zellen).
- `tests/test_blender.py` (6): Objekte vorhanden (Figuren, Städte-Meshes > 400), Kamera am `char_root` (z 1,6), Bälle, Beobachter-Toggle, POV-/God-Render.
- `tests/test_live_blender.py` (6, Fake-Brain): 4-Tick-Lauf (gehe_nach blue_ball, warten mit merk/sagen, drehen, gehen), Restart, Handoff-Zyklus, Chat, Beobachter, Stop.
- Echter 4B-Lauf (`runs/v4test`, 10 Ticks): Brunnen → Tisch → Taverne → Marktstand 1, 17,8 m, 0 Kollisionen, p50 2,16 s, Render p50 184 ms.
- App: `xcodebuild BUILD SUCCEEDED`; SceneKit zeigt das Städtchen + Roboter + Bälle (USDZ-Pfad verifiziert); Abnahme 3× PASS.

## 8. Nicht geändert

Kontext-/Gedächtnissystem (v3: Handoff, Remarkable, Konsolidierung, Context Manager), First-Person-Beobachter (WASD, Maus-Look), Echtzeit-Playback, Chat, Reflexion.


## Nachtrag v4.1 — „Waldlager" + größere KI-Figur (24.12.2026)

- **Map:** statt der dichten 40-m-Stadt eine **kleine, einfache Waldlichtung** (16,8 × 16,8 m) aus Kenney Mini Forest + Mini Dungeon (beide CC0, Faktor 2,4): Gras-Kacheln (7×7), Dirt-Pfad, Hütte (Struktur+Dach), 2 Zelte, Feuerstelle (Steinring+Topf), Tisch, Fass, Kiste, Zielscheibe, Fahne, Fels, 4 Bäume (+4 Deko), Zaun West, 4 Kartenrand-Blocker. `world/build_camp.py` ersetzt `build_city.py` (alte Stadt-Assets entfernt); Ausgabedateien bleiben `world.blend`, `city.usdz`, `char_robot.usdz`, `city.json`.
- **Objekte (16, `sight`):** huette, zelt_1, zelt_2, feuerstelle, tisch, fass, kiste, baum_1..4, zielscheibe, fahne, fels, red_ball, blue_ball. Spawn (0, −6,4), Blick Nord. 16 Blocker, 141 erreichbare 1-m-Zellen, alle Objekte erreichbar.
- **KI-Figur:** Quaternius `Worker_Male` (1,75 m, Idle-Animation, eingefärbt: Haut, rotes Cap, türkises Hemd, braune Weste, blaue Hose) statt Kenney-Roboter (1,25 m). Beobachter: Ritter orange 1,65 m.
- **Fixes:** USDZ-Export kippt Inhalt −90° um X (Y-up für SceneKit); `set_observer` blendet jetzt auch Kinder aus (hide_render vererbt nicht); Char-Materialien Alpha 1 statt 0; POV-Kamera 0,46 m vor dem Kopf (kein Eigen-Kopf im Bild).
- **Texte:** „Du lebst im Waldlager…", Prompt-Beispiel `huette`, Memory/Reflexion „im Waldlager". Tests angepasst; 75 pure + 6 Blender + 6 Live-Blender grün; echter 4B-Lauf: feuerstelle → tisch → feuerstelle → red_ball → blue_ball, 17,9 m, 0 Kollisionen, p50 2,46 s, Render p50 126 ms.
