"""Baut die v4-Welt „Städtchen" (Blender, headless):

  blender -b --python-exit-code 1 -P world/build_city.py

Quellen: assets/city/medieval_mmo_starter_realm_scene.glb (CC0, fertige Map),
         assets/chars/character-robot.glb + character-knight.glb (CC0, Kenney Mini Characters)

Ergebnisse:
  world/world.blend      Szene für Blender-Renderings (Städtchen + Char-Figur + Beobachter-Figur + Bälle + Kameras/Licht)
  world/city.usdz        statisches Städtchen für SceneKit (App-Fenster)
  world/char_robot.usdz  Roboter-Figur für SceneKit
  world/city.json        Logik-/Kollisionsdaten (Objekte, Blocker, Spawn, Bälle) für agent/worlddata.py + App
"""
import json
import math
import os
import re
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CITY_GLB = os.path.join(ROOT, "assets", "city", "medieval_mmo_starter_realm_scene.glb")
ROBOT_GLB = os.path.join(ROOT, "assets", "chars", "character-robot.glb")
KNIGHT_GLB = os.path.join(ROOT, "assets", "chars", "character-knight.glb")
OUT_BLEND = os.path.join(ROOT, "world", "world.blend")
OUT_USDZ = os.path.join(ROOT, "world", "city.usdz")
OUT_ROBOT_USDZ = os.path.join(ROOT, "world", "char_robot.usdz")
OUT_JSON = os.path.join(ROOT, "world", "city.json")

KEEP_HALF = 21.0       # Stadtbereich, dessen Mitte |x|,|y| <= 21 liegt (Mauer bei ±20)
WALK_LIM = 18.9        # begehbarer Bereich (Innenkante der Mauer mit Char-Radius)
BALL_RADIUS = 0.16
ROBOT_HEIGHT = 1.25
KNIGHT_HEIGHT = 1.35

# Kacheln/Deko: blockieren nicht
NONBLOCK = {
    "grass-ground-tile", "cobble-road-tile", "cobble-road-corner", "cobble-road-junction", "plaza-paving-tile",
    "flower-patch", "grass-tuft-cluster", "rug", "chandelier", "torch-sconce", "wall-walk-crenellated", "banner-pole",
}

# Semantische Objekte: Schlüssel -> (Dateiname-Teil, Anzeigename)
SEMANTIC = [
    ("brunnen", "town-well", "Brunnen"),
    ("taverne", "village-tavern", "Taverne"),
    ("rathaus", "town-hall", "Rathaus"),
    ("laden", "general-store", "Laden"),
    ("bank", "town-bank", "Bank"),
    ("kirche", "stone-church", "Kirche"),
    ("schmiede", "smithy", "Schmiede"),
    ("kueche", "cooks-kitchen", "Küche"),
    ("kaserne", "guard-barracks", "Kaserne"),
    ("haus_gross", "timber-house-large", "großes Haus"),
    ("haus_mittel", "timber-house-medium", "mittelgroßes Haus"),
    ("haus_klein_1", "timber-house-small", "kleines Haus 1"),
    ("haus_klein_2", "timber-house-small", "kleines Haus 2"),
    ("huette", "thatched-cottage", "Hütte"),
    ("wachturm", "watchtower", "Wachturm"),
    ("pfeilmacher", "fletcher-shop", "Pfeilmacher"),
    ("tor", "wall-gatehouse", "Stadttor"),
    ("markt_1", "market-stall", "Marktstand 1"),
    ("markt_2", "market-stall-blue", "Marktstand 2"),
    ("markt_3", "market-stall-cream", "Marktstand 3"),
    ("tisch", "table-and-stools", "Tisch"),
    ("sitzbank", "bench", "Sitzbank"),
    ("kiste", "crate-stack", "Kiste"),
    ("fass", "barrel", "Fass"),
    ("karre", "hand-cart", "Handkarre"),
    ("amboss", "anvil", "Amboss"),
]


def short_name(n):
    return re.sub(r"^\d+-", "", n)


def world_box(o):
    """Welt-Bounding-Box (xmin, xmax, ymin, ymax, zmin, zmax) eines Objekt-Teilbaums."""
    xs, ys, zs = [], [], []
    for m in [o] + list(o.children_recursive):
        if m.type != "MESH":
            continue
        for c in m.bound_box:
            w = m.matrix_world @ Vector(c)
            xs.append(w.x); ys.append(w.y); zs.append(w.z)
    if not xs:
        return None
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


def remove_tree(o):
    for c in list(o.children_recursive):
        bpy.data.objects.remove(c, do_unlink=True)
    bpy.data.objects.remove(o, do_unlink=True)


def deselect_all():
    for o in bpy.context.view_layer.objects:
        o.select_set(False)


def export_usdz(path, objects):
    """Exportiert die Objekte als USDZ, Y-up für SceneKit: Inhalt dafür um -90° um X kippen
    (Blender-USD-Exporter mit Default-Achsen ließ die Welt Z-up = in SceneKit 90° gekippt)."""
    deselect_all()
    objs = list(objects)
    roots = [o for o in objs if o.parent is None or o.parent not in objs]
    exp = bpy.data.objects.new("exp_root", None)
    bpy.context.scene.collection.objects.link(exp)
    saved = [(o, o.parent) for o in roots]
    for o in roots:
        o.parent = exp
    exp.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    bpy.context.view_layer.update()
    sel = objs + [exp]
    for o in sel:
        try:
            o.select_set(True)
        except Exception:  # noqa: BLE001
            pass
    bpy.context.view_layer.objects.active = sel[0]
    res = bpy.ops.wm.usd_export(
        filepath=path, export_materials=True, export_animation=False, export_normals=True,
        selected_objects_only=True, triangulate_meshes=True)
    for o, p in saved:
        o.parent = p
    bpy.data.objects.remove(exp, do_unlink=True)
    deselect_all()
    print("USDZ", os.path.basename(path), res, os.path.getsize(path))


def setup_basic_scene():
    sc = bpy.context.scene
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.resolution_x, sc.render.resolution_y = 448, 336
    sc.render.resolution_percentage = 100
    try:
        sc.eevee.taa_render_samples = 8
    except Exception:  # noqa: BLE001
        pass
    sc.view_settings.view_transform = "Standard"

    # Welt-Hintergrund (Himmel)
    w = bpy.data.worlds.new("World")
    sc.world = w
    w.use_nodes = True
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.55, 0.72, 0.95, 1.0)
        bg.inputs[1].default_value = 0.5
    w.color = (0.05, 0.05, 0.05)

    # Sonne + Fülllicht
    sd = bpy.data.lights.new("sun", "SUN")
    sd.energy = 2.0
    sd.use_shadow = True
    so = bpy.data.objects.new("sun", sd)
    sc.collection.objects.link(so)
    so.rotation_euler = (0.8727, 0.0, 0.5236)  # 50°, 0, 30°

    fd = bpy.data.lights.new("fill", "SUN")
    fd.energy = 0.35
    fd.use_shadow = False
    fo = bpy.data.objects.new("fill", fd)
    sc.collection.objects.link(fo)
    fo.rotation_euler = (0.4363, 0.0, -2.0944)  # 25°, 0, -120°


def make_ball(name, x, y, rgb):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=BALL_RADIUS, segments=24, ring_count=12, location=(x, y, BALL_RADIUS))
    o = bpy.context.active_object
    o.name = name
    bpy.ops.object.shade_smooth()
    m = bpy.data.materials.new("m_" + name)
    m.use_nodes = True
    bs = m.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = (rgb[0], rgb[1], rgb[2], 1.0)
        bs.inputs["Roughness"].default_value = 0.5
    o.data.materials.append(m)
    return o


def import_char(path, height):
    """Importiert ein Kenney-Figuren-GLB; skaliert auf `height`, dreht so, dass die Figur nach +y schaut."""
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    tops = [o for o in new if o.parent is None]
    holder = bpy.data.objects.new("holder_" + os.path.basename(path), None)
    bpy.context.scene.collection.objects.link(holder)
    for o in tops:
        o.parent = holder
    bpy.context.view_layer.update()
    b = world_box(holder)
    h = b[5] - b[4]
    s = height / h if h > 0 else 1.0
    holder.scale = (s, s, s)
    holder.rotation_euler = (0.0, 0.0, 3.141592653589793)  # Kenney-GLB schaut nach -y → nach +y drehen
    bpy.context.view_layer.update()
    b = world_box(holder)
    holder.location = (-(b[0] + b[1]) / 2.0, -(b[2] + b[3]) / 2.0, -b[4])
    bpy.context.view_layer.update()
    print("CHAR", os.path.basename(path), "parts", len(new), "->", [o.name for o in new][:6])
    # Idle-Pose ruhen lassen (statt T-Pose): passende Action auf die Armatur legen
    arms = [o for o in new if o.type == "ARMATURE"]
    print("  ACTIONS", [a.name for a in bpy.data.actions][:14])
    for arm in arms:
        if arm.animation_data is None:
            arm.animation_data_create()
        idle = None
        for a in bpy.data.actions:
            low = a.name.lower()
            if "idle" in low and ("static" not in low):
                idle = a
                break
        if idle is not None:
            try:
                arm.animation_data.action = idle
                print("  IDLE_ACTION", idle.name)
            except Exception as e:  # noqa: BLE001
                print("  IDLE_ERR", e)
    return holder, new


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=CITY_GLB)
    root = [o for o in bpy.context.scene.objects if o.parent is None][0]

    # --- Städtchen schneiden -------------------------------------------------
    keep, drop = [], []
    for it in list(root.children):
        b = world_box(it)
        if b is None:
            drop.append(it)
            continue
        cx, cy = (b[0] + b[1]) / 2.0, (b[2] + b[3]) / 2.0
        (keep if abs(cx) <= KEEP_HALF and abs(cy) <= KEEP_HALF else drop).append(it)
    for it in drop:
        remove_tree(it)
    print("CITY keep", len(keep), "drop", len(drop), "objects", len(bpy.context.scene.objects))
    city_meshes = [o for o in bpy.context.scene.objects if o.type == "MESH"]

    # --- Inventar: Boxen, Blocker, semantische Objekte ------------------------
    blockers = []
    items = []
    for it in keep:
        b = world_box(it)
        if b is None:
            continue
        sn = short_name(it.name)
        items.append({"name": sn, "node": it.name, "box": [round(b[0], 3), round(b[2], 3), round(b[1], 3), round(b[3], 3)],
                      "z": [round(b[4], 2), round(b[5], 2)]})
        if sn not in NONBLOCK:
            bw, bh = b[1] - b[0], b[3] - b[2]
            # Nur größere Bauwerke blockieren (Häuser, Mauer, Tore, Stände, Brunnen …);
            # kleine Requisiten (Karre, Fass, Kiste, Bank …) sind Deko zum Durchlaufen.
            # Kanten um 0,35 m einrücken → Dachüberstände/Bounding-Boxen verstopfen keine Gassen.
            if max(bw, bh) >= 2.6:
                m = 0.35
                blockers.append([round(b[0] + m, 2), round(b[2] + m, 2), round(b[1] - m, 2), round(b[3] - m, 2)])

    # semantische Objekte: pro (key, datei) den passenden Eintrag wählen (bei mehreren: nach Position sortiert)
    objects = {}
    used = set()
    for key, needle, disp in SEMANTIC:
        if key in objects:
            continue
        cands = [x for x in items if x["name"] == needle and x["node"] not in used]
        cands.sort(key=lambda x: (x["box"][0] + x["box"][2], x["box"][1] + x["box"][3]))
        if not cands:
            print("WARN semantic missing", key, needle)
            continue
        it = cands[0]
        used.add(it["node"])
        bx = it["box"]
        objects[key] = {"name": disp, "x": round((bx[0] + bx[2]) / 2.0, 2), "y": round((bx[1] + bx[3]) / 2.0, 2),
                        "box": bx}
    # haus_klein_2 ist der zweite timber-house-small
    cands = [x for x in items if x["name"] == "timber-house-small" and x["node"] not in used]
    if cands:
        bx = cands[0]["box"]
        objects["haus_klein_2"] = {"name": "kleines Haus 2", "x": round((bx[0] + bx[2]) / 2.0, 2),
                                   "y": round((bx[1] + bx[3]) / 2.0, 2), "box": bx}
        used.add(cands[0]["node"])

    # --- Freie Punkte (Spawn, Bälle) -----------------------------------------
    def free(x, y, r=0.5):
        for (x0, y0, x1, y1) in blockers:
            nx, ny = min(max(x, x0), x1), min(max(y, y0), y1)
            if (x - nx) ** 2 + (y - ny) ** 2 < r * r:
                return False
        return abs(x) <= WALK_LIM and abs(y) <= WALK_LIM

    plaza = next((x for x in items if x["name"] == "plaza-paving-tile"), None)
    pcx, pcy = 2.0, -2.0
    if plaza:
        pb = plaza["box"]
        pcx, pcy = (pb[0] + pb[2]) / 2.0, (pb[1] + pb[3]) / 2.0
    print("PLAZA center", round(pcx, 2), round(pcy, 2))

    def pick(cands, r=0.5):
        for (x, y) in cands:
            if free(x, y, r):
                return x, y
        return None

    spawn = None
    for dy in (6.5, 7.0, 5.5, 8.0, 4.5, 9.0):
        spawn = pick([(pcx, pcy - dy), (pcx - 1.0, pcy - dy), (pcx + 1.0, pcy - dy)])
        if spawn:
            break
    if not spawn:
        for r in range(2, 16):
            spawn = pick([(pcx + dx, pcy + dy) for dx in range(-r, r + 1) for dy in (-r, r)])
            if spawn:
                break
    spawn = spawn or (0.0, -8.0)
    def ring(cx, cy, r0, r1, step=0.7, rr=0.75):
        out = []
        r = r0
        while r <= r1:
            k = 0
            while k * (360.0 / max(8, int(2 * 3.14159 * r / step))) < 360.0:
                a = math.radians(k * (360.0 / max(8, int(2 * 3.14159 * r / step))))
                out.append((cx + math.sin(a) * r, cy + math.cos(a) * r))
                k += 1
            r += step
        return out

    free_spots = [p for p in ring(pcx, pcy, 1.0, 7.0) if free(p[0], p[1], 0.75)]
    print("FREE_SPOTS", len(free_spots), free_spots[:6])
    spots_sorted = sorted(free_spots, key=lambda p: (p[0] - pcx) ** 2 + (p[1] - pcy) ** 2)
    red_ball = spots_sorted[0] if spots_sorted else (pcx, pcy)
    rest = [p for p in spots_sorted[1:] if math.hypot(p[0] - red_ball[0], p[1] - red_ball[1]) >= 3.0]
    blue_ball = rest[0] if rest else (spots_sorted[1] if len(spots_sorted) > 1 else (pcx + 1, pcy + 1))
    for key, disp, pos in (("red_ball", "roter Ball", red_ball), ("blue_ball", "blauer Ball", blue_ball)):
        objects[key] = {"name": disp, "x": round(pos[0], 2), "y": round(pos[1], 2),
                        "box": [round(pos[0] - BALL_RADIUS, 2), round(pos[1] - BALL_RADIUS, 2),
                                round(pos[0] + BALL_RADIUS, 2), round(pos[1] + BALL_RADIUS, 2)], "ball": True}
    print("SPAWN", spawn, "RED", red_ball, "BLUE", blue_ball)

    # --- Szene aufbauen -------------------------------------------------------
    setup_basic_scene()

    # Char (Roboter) + Kamera
    char_root = bpy.data.objects.new("char_root", None)
    bpy.context.scene.collection.objects.link(char_root)
    robot_holder, robot_parts = import_char(ROBOT_GLB, ROBOT_HEIGHT)
    robot_holder.name = "char_model"
    robot_holder.parent = char_root

    cam_d = bpy.data.cameras.new("char_camera")
    cam_d.lens = 14.0
    cam_d.sensor_width = 36.0
    cam_d.sensor_fit = "AUTO"
    cam_d.clip_start = 0.05
    cam_d.clip_end = 200.0
    cam = bpy.data.objects.new("char_camera", cam_d)
    bpy.context.scene.collection.objects.link(cam)
    cam.parent = char_root
    cam.location = (0.0, 0.26, 1.6)
    cam.rotation_euler = (1.4312, 0.0, 0.0)  # 82° → Blick +y mit 8° Neigung nach unten
    bpy.context.scene.camera = cam

    god_d = bpy.data.cameras.new("god_camera")
    god_d.lens = 24.0
    god = bpy.data.objects.new("god_camera", god_d)
    bpy.context.scene.collection.objects.link(god)
    god.location = (0.0, -17.0, 16.0)
    god.rotation_euler = (0.857, 0.0, 0.0)

    # Beobachter-Figur (Ritter, orange eingefärbt)
    obs_root = bpy.data.objects.new("observer_root", None)
    bpy.context.scene.collection.objects.link(obs_root)
    knight_holder, knight_parts = import_char(KNIGHT_GLB, KNIGHT_HEIGHT)
    knight_holder.name = "observer_model"
    knight_holder.parent = obs_root
    # Ritter-Figur komplett orange einfärben, damit der Zustandstext („orange") stimmt
    orange = bpy.data.materials.new("m_observer")
    orange.use_nodes = True
    _bs = orange.node_tree.nodes.get("Principled BSDF")
    if _bs:
        _bs.inputs["Base Color"].default_value = (1.0, 0.52, 0.08, 1.0)
        _bs.inputs["Roughness"].default_value = 0.6
    for o in knight_parts:
        if o.type == "MESH":
            o.data.materials.clear()
            o.data.materials.append(orange)
    obs_root.hide_render = True
    obs_root.hide_viewport = True

    # Bälle
    make_ball("red_ball", red_ball[0], red_ball[1], (0.85, 0.05, 0.05))
    make_ball("blue_ball", blue_ball[0], blue_ball[1], (0.05, 0.15, 0.8))

    # --- Exporte --------------------------------------------------------------
    city_export = []
    for o in city_meshes:
        city_export.append(o)
        p = o.parent
        while p is not None:
            if p not in city_export:
                city_export.append(p)
            p = p.parent
    export_usdz(OUT_USDZ, city_export)

    robot_export = [robot_holder] + robot_parts
    export_usdz(OUT_ROBOT_USDZ, robot_export)

    # city.json schreiben
    order = [k for k, _, _ in SEMANTIC if k in objects] + ["red_ball", "blue_ball"]
    data = {
        "name": "Städtchen",
        "half": 20.0,
        "walk_lim": WALK_LIM,
        "spawn": [round(spawn[0], 2), round(spawn[1], 2), 0.0],
        "objects": {k: objects[k] for k in order},
        "sight": order,
        "blockers": blockers,
        "balls": {"red_ball": [round(red_ball[0], 2), round(red_ball[1], 2)],
                  "blue_ball": [round(blue_ball[0], 2), round(blue_ball[1], 2)]},
        "ball_radius": BALL_RADIUS,
    }
    with open(OUT_JSON, "w", encoding="utf-8") as f:
        json.dump(data, f, ensure_ascii=False, indent=1)
    print("CITY_JSON", len(objects), "objects", len(blockers), "blockers")

    bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
    print("SAVED", OUT_BLEND, os.path.getsize(OUT_BLEND))


main()
