# Lila — 3D-Design (25.12.2026)

Eigenständiges Low-Poly-Wesen für BlenderMind. Vorbild für den **Eindruck** ist Pino (autonomer KI-Kiwi,
pinos.world): klein, rund, plüschig-freundlich, große Augen, winzige Beine, wandelnder Toy-Look.
**Kein Nachbau:** kein Kiwi, kein brauner Federball, kein langer dünner Kiwi-Schnabel, keine Pino-Proportion 1:1.

## Designentscheidungen (ähnlich vs. eigen)

| Merkmal | Pino (Referenz) | Lila (eigenes Design) |
|---|---|---|
| Art / Silhouette | KIWI, Körper = Kopf (Ei ohne Hals) | Rundes Federwesen mit **abgesetztem Kopf** (Schneemann-/Eulen-Silhouette) |
| Schnabel | langer, dünner, gerader Kiwi-Schnabel | **kurzer, leicht nach unten gebogener Korallenschnabel** (Finch/Dodo-Vibe) |
| Kopfschmuck | keiner | **3-teilige Federhaube** mit Korallenspitzen (Erkennungszeichen) |
| Flügel / Schwanz | Stummelflügel, kein Schwanz | **kleine Flügel** + **3-Feder-Fächerschwanz** mit Cremespitzen |
| Farben | Braun / naturfarben | **Lavendel #8F86C9**, Creme #F4EAD8 (Bauch/Gesicht), Pflaume #5C5292, Koralle #F08C5E |
| Augen | dunkel, rund | große dunkle Augen #1C1A2A mit zwei Glanzpunkten + rosa Wangen |
| Füße | dünne Vogelfüße | kurze 6-kant-Beinchen, 3 Zehen vorn + 1 hinten, korallfarben |
| Stil | glatt + Fell-Fluff | **flach schattiertes Low-Poly** (Materialflächen statt Texturen), passend zur BlenderMind-Welt |

Verbindung zum Namen: „Lila" → Lavendel-Grundton.

## Technische Daten

- Höhe **1,14 m** (inkl. Haube), Breite 0,76 m, Tiefe 0,98 m; Ursprung (0,0,0) an den Füßen; Blickrichtung **+Y**
  (wie `char_root`/`char_camera` im Spiel).
- **1.728 Dreiecke**, 924 Vertices, 30 benannte Teile unter Empty `lila_root` (Körper, Kopf, Augen, Glanzpunkte,
  Wangen, Ober-/Unterschnabel, 3 Haubenfedern, 2 Flügel, 3 Schwanzfedern, 2 Beine, 8 Zehen).
- 10 Materialien, alle ohne Texturen (Base Color/Roughness), GLB 98 KB, Blender-Datei 117 KB.
- Bauch und Gesichtsmaske sind **Materialflächen der Körper-Meshes** (keine überlappenden Patch-Meshes).

## Dateien

- `assets/chars/lila.blend` — Modell (Collection „Lila"), ohne Preview-Bühne
- `assets/chars/lila.glb` — Export (Y-up, Selection-Export, Roundtrip geprüft: 30 Meshes, 10 Materialien, BBox 0,76×0,98×1,14 m)
- `assets/chars/previews/lila_hero.png` — Beauty-Render
- `assets/chars/previews/lila_{front,threeq,side,back}.png` — orthografischer Turnaround
- `assets/chars/previews/lila_turnaround.png` — Übersichtsblatt mit Labels & Farbwerten
- `world/build_lila.py` — prozeduraler Build (Modell + Export + Previews): `blender -b --factory-startup -P world/build_lila.py`

## Status / nächste Schritte (noch nicht gemacht)

- **Nicht** in `world/world.blend`/`city.usdz` eingebaut — Welt bleibt unverändert, bis Lukas das Design freigibt.
- Kein Rig/keine Animation (Watschelgang, Kopfneigen, Blinzeln wären der nächste Schritt).
- Einbau als `char_model` in `world/build_flatmap.py` möglich: `import_char("assets/chars/lila.glb", CHAR_H, "glb")`
  (GLB ist bereits Y-up, +Y-Blickrichtung, Füße auf z=0).
