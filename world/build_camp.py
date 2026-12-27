"""Baut die v4.1-Welt „Waldlager" (Blender, headless):

  blender -b --python-exit-code 1 -P world/build_camp.py

Quellen (CC0): Kenney „Mini Forest" + „Mini Dungeon" (GLB, CC0), Quaternius „Ultimate Animated Character Pack" (Worker_Male.fbx, CC0)
Ergebnisse: world/world.blend, world/city.usdz, world/char_robot.usdz, world/city.json
"""
import json
import math
import os
import re

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
A_FOREST = os.path.join(ROOT, "assets", "forest", "Models", "GLB format")
A_DUNGEON = os.path.join(ROOT, "assets", "dungeon", "Models", "GLB format")
WORKER_FBX = os.path.join(ROOT, "assets", "chars", "worker.fbx")
KNIGHT_GLB = os.path.join(ROOT, "assets", "chars", "character-knight.glb")
OUT_BLEND = os.path.join(ROOT, "world", "world.blend")
OUT_USDZ = os.path.join(ROOT, "world", "city.usdz")
OUT_ROBOT_USDZ = os.path.join(ROOT, "world", "char_robot.usdz")
OUT_JSON = os.path.join(ROOT, "world", "city.json")

S = 2.4           # Kenney-Mini-Grundmaß (1 m) → 2,4 m
HALF = 8.4        # Karte 16,8 × 16,8 m
WALK_LIM = 7.9
BALL_RADIUS = 0.18
CHAR_H = 1.75
KNIGHT_H = 1.65

# ------------------------------------------------------------------ Assets laden (gecacht, dann dupliziert)
_src = {}
PLACED = []


def load_asset(folder, name):
    key = (folder, name)
    if key in _src:
        return _src[key]
    path = os.path.join(folder, name + ".glb")
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    tops = [o for o in new if o.parent is None]
    for o in new:
        o.hide_render = True
        o.hide_viewport = True
    for o in tops:                       # nur Wurzeln parken (+1000) – Kinder folgen der Hierarchie
        o.location = (o.location.x + 1000.0, o.location.y + 1000.0, o.location.z)
    _src[key] = tops
    return tops


def place(folder, name, x, y, rot_deg=0.0, z=0.0, scale=S, tag=""):
    """Dupliziert ein Asset an (x, y), dreht um rot_deg (CCW um z), skaliert um scale, benennt es."""
    tops = load_asset(folder, name)
    made = []
    for t in tops:
        d = t.copy()
        bpy.context.scene.collection.objects.link(d)
        for ch in t.children_recursive:
            c = ch.copy()
            bpy.context.scene.collection.objects.link(c)
            c.parent = d
            c.matrix_parent_inverse = ch.matrix_parent_inverse.copy()
        d.location = (x, y, z)
        d.rotation_euler = (0.0, 0.0, math.radians(rot_deg))
        d.scale = (scale, scale, scale)
        d.hide_render = False
        d.hide_viewport = False
        for ch in d.children_recursive:
            ch.hide_render = False
            ch.hide_viewport = False
        d.name = (tag or name) + ("_" + name if tag else "")
        made.append(d)
        PLACED.append(d)
        PLACED.extend(d.children_recursive)
    bpy.context.view_layer.update()
    return made


def obj_box(o):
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


# ------------------------------------------------------------------ Szene
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 448, 336
sc.render.resolution_percentage = 100
try:
    sc.eevee.taa_render_samples = 8
except Exception:  # noqa: BLE001
    pass
sc.view_settings.view_transform = "Standard"

w = bpy.data.worlds.new("World")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.55, 0.72, 0.95, 1.0)
    bg.inputs[1].default_value = 0.5

for nm, energy, rot, shadow in (("sun", 2.0, (0.8727, 0.0, 0.5236), True), ("fill", 0.35, (0.4363, 0.0, -2.0944), False)):
    ld = bpy.data.lights.new(nm, "SUN")
    ld.energy = energy
    ld.use_shadow = shadow
    lo = bpy.data.objects.new(nm, ld)
    sc.collection.objects.link(lo)
    lo.rotation_euler = rot

# Boden: 7×7 Gras-Kacheln (2,4 m) über [-8.4, 8.4]
for ix in range(-3, 4):
    for iy in range(-3, 4):
        place(A_FOREST, "patch-grass", ix * S, iy * S, 0.0, 0.0, S, "grass")
# Dirt-Pfad: x=0 von Süd nach Nord + Abzweig zur Hütte
for iy in range(-3, 3):
    place(A_FOREST, "patch-dirt", 0.0, iy * S, 0.0, 0.02, S, "path")
for p in ((-S, 2 * S), (-2 * S, 2 * S)):
    place(A_FOREST, "patch-dirt", p[0], p[1], 0.0, 0.02, S, "path")

CITY_MESHES = [o for o in bpy.data.objects if o.type == "MESH"]

# ------------------------------------------------------------------ Requisiten (Key, Anzeigename, Teile)
items = []          # (key, display, [objekte], blocker_typ)
placements = []


def add_item(key, display, objs, blocker="box"):
    bx = None
    for o in objs:
        b = obj_box(o)
        if b is None:
            continue
        bx = b if bx is None else (min(bx[0], b[0]), max(bx[1], b[1]), min(bx[2], b[2]), max(bx[3], b[3]),
                                   min(bx[4], b[4]), max(bx[5], b[5]))
    items.append({"key": key, "name": display, "box": bx, "blocker": blocker, "objs": objs})


# Hütte
objs = place(A_FOREST, "building-structure", -4.4, 4.4, 0.0, 0.0, S, "huette")
objs += place(A_FOREST, "building-roof", -4.4, 4.4, 0.0, S * 1.0, S, "huette")
add_item("huette", "Hütte", objs)
# Zelte
objs = place(A_FOREST, "tent", 4.4, 4.4, 15.0, 0.0, S * 1.08, "zelt_1")
add_item("zelt_1", "Zelt 1", objs)
objs = place(A_FOREST, "tent", 6.0, 1.0, -40.0, 0.0, S * 1.08, "zelt_2")
add_item("zelt_2", "Zelt 2", objs)
# Feuerstelle (Steinring + Topf)
objs = place(A_FOREST, "stones", 0.6, 1.0, 20.0, 0.0, S * 0.72, "feuerstelle")
objs += place(A_DUNGEON, "pot", 0.6, 1.0, 0.0, 0.0, S * 0.7, "feuerstelle")
add_item("feuerstelle", "Feuerstelle", objs, blocker="none")
# Tisch, Fass, Kiste
objs = place(A_DUNGEON, "table", 2.2, 3.0, 20.0, 0.0, S * 0.95, "tisch")
add_item("tisch", "Tisch", objs)
objs = place(A_DUNGEON, "barrel", 3.4, 2.5, 0.0, 0.0, S * 0.95, "fass")
add_item("fass", "Fass", objs, blocker="none")
objs = place(A_DUNGEON, "chest", -2.0, 2.9, 25.0, 0.0, S * 0.95, "kiste")
add_item("kiste", "Kiste", objs, blocker="none")
# Zielscheibe, Fahne
objs = place(A_FOREST, "target", 3.6, -3.6, 200.0, 0.0, S, "zielscheibe")
add_item("zielscheibe", "Zielscheibe", objs, blocker="none")
objs = place(A_FOREST, "flag", 4.6, -3.1, 210.0, 0.0, S, "fahne")
add_item("fahne", "Fahne", objs, blocker="none")
# Fels
objs = place(A_FOREST, "rocks-low", -5.4, -4.6, 30.0, 0.0, S * 0.95, "fels")
add_item("fels", "Fels", objs)
# Bäume (4 semantisch + 4 Deko); Blocker = Stamm (0.7 m Box)
tree_specs = [
    ("baum_1", "Baum 1", "tree", -6.8, -2.4, 12.0, True),
    ("baum_2", "Baum 2", "tree", 6.8, -2.2, 140.0, True),
    ("baum_3", "Baum 3", "tree-high", -6.4, 7.2, 80.0, True),
    ("baum_4", "Baum 4", "tree-high", 2.6, 7.3, 0.0, True),
    ("deko_1", None, "tree", -7.3, 1.6, 200.0, False),
    ("deko_2", None, "tree-high", 7.2, 5.8, 40.0, False),
    ("deko_3", None, "tree-high", -3.0, -7.0, 100.0, False),
    ("deko_4", None, "tree", 4.4, -7.0, 250.0, False),
]
for key, disp, asset, x, y, rot, sem in tree_specs:
    objs = place(A_FOREST, asset, x, y, rot, 0.0, S * (1.06 if asset == "tree-high" else 1.0), key)
    if sem:
        items.append({"key": key, "name": disp, "box": (x - 0.38, x + 0.38, y - 0.38, y + 0.38, 0.0, 3.0),
                      "blocker": "custom", "objs": objs})
# Zaun West (3 Segmente, Blocker)
for i, yy in enumerate((-1.4, 1.0, 3.4)):
    objs = place(A_FOREST, "fence", -7.6, yy, 90.0, 0.0, S, f"zaun_{i}")
    b = obj_box(objs[0])
    items.append({"key": f"zaun_{i}", "name": None, "box": b, "blocker": "custom", "objs": objs})

# Deko: hohe Steine, Pflanzen
place(A_FOREST, "rocks-high", 6.9, -5.9, 0.0, 0.0, S * 0.55, "deko_fels")
for (px, py) in ((-2.6, -5.2), (2.0, -5.0), (5.2, 3.0), (-6.2, 5.4)):
    place(A_FOREST, "plant", px, py, 30.0, 0.0, S * 0.8, "deko_pflanze")

# ------------------------------------------------------------------ Bälle
BALLS = {"red_ball": (1.6, -1.6), "blue_ball": (4.9, -0.4)}
for nm, (bx_, by_) in BALLS.items():
    bpy.ops.mesh.primitive_uv_sphere_add(radius=BALL_RADIUS, segments=24, ring_count=12, location=(bx_, by_, BALL_RADIUS))
    o = bpy.context.active_object
    o.name = nm
    bpy.ops.object.shade_smooth()
    mat = bpy.data.materials.new("m_" + nm)
    mat.use_nodes = True
    bs = mat.node_tree.nodes.get("Principled BSDF")
    if bs:
        bs.inputs["Base Color"].default_value = (0.85, 0.05, 0.05, 1.0) if nm == "red_ball" else (0.05, 0.15, 0.8, 1.0)
    o.data.materials.append(mat)
    items.append({"key": nm, "name": "roter Ball" if nm == "red_ball" else "blauer Ball",
                  "box": (bx_ - BALL_RADIUS, bx_ + BALL_RADIUS, by_ - BALL_RADIUS, by_ + BALL_RADIUS, 0.0, 2 * BALL_RADIUS),
                  "blocker": "ball", "objs": [o]})

# ------------------------------------------------------------------ Figuren
def import_char_generic(path, height, kind):
    before = set(bpy.data.objects)
    if kind == "fbx":
        bpy.ops.import_scene.fbx(filepath=path)
    else:
        bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    tops = [o for o in new if o.parent is None]
    holder = bpy.data.objects.new("holder_" + os.path.basename(path), None)
    sc.collection.objects.link(holder)
    for o in tops:
        o.parent = holder
    bpy.context.view_layer.update()
    b = obj_box(holder)
    h = b[5] - b[4]
    s = height / h if h > 0 else 1.0
    holder.scale = (s, s, s)
    holder.rotation_euler = (0.0, 0.0, math.pi)      # nach +y (Norden) drehen
    bpy.context.view_layer.update()
    b = obj_box(holder)
    holder.location = (-(b[0] + b[1]) / 2.0, -(b[2] + b[3]) / 2.0, -b[4])
    bpy.context.view_layer.update()
    arms = [o for o in new if o.type == "ARMATURE"]
    for arm in arms:
        if arm.animation_data is None:
            arm.animation_data_create()
        idle = None
        for a in bpy.data.actions:
            low = a.name.lower()
            if low.endswith("|idle") or low == "idle" or ("idle" in low and "static" not in low):
                idle = a
                break
        if idle is not None:
            try:
                arm.animation_data.action = idle
                slots = getattr(idle, "slots", None)
                if slots and len(slots) > 0 and hasattr(arm.animation_data, "action_slot"):
                    try:
                        arm.animation_data.action_slot = slots[0]
                    except Exception:  # noqa: BLE001
                        pass
                print("IDLE", os.path.basename(path), idle.name)
            except Exception as e:  # noqa: BLE001
                print("IDLE_ERR", e)
    print("CHAR", os.path.basename(path), "parts", len(new), "height", round(h, 2), "-> scale", round(s, 3))
    return holder, new


char_root = bpy.data.objects.new("char_root", None)
sc.collection.objects.link(char_root)
worker_holder, worker_parts = import_char_generic(WORKER_FBX, CHAR_H, "fbx")
# Klare Farben für die Figur (FBX-Materialien kommen fast farblos an)
for mn, col in {"Skin": (0.96, 0.74, 0.58), "Face": (0.12, 0.09, 0.08), "Hat": (0.78, 0.14, 0.10),
                "Shirt": (0.15, 0.50, 0.55), "Vest": (0.38, 0.22, 0.10), "Pants": (0.12, 0.16, 0.30)}.items():
    mm = bpy.data.materials.get(mn)
    if mm and mm.use_nodes:
        bs = mm.node_tree.nodes.get("Principled BSDF")
        if bs:
            bs.inputs["Base Color"].default_value = (col[0], col[1], col[2], 1.0)
            bs.inputs["Alpha"].default_value = 1.0
        mm.blend_method = "OPAQUE"
worker_holder.name = "char_model"
worker_holder.parent = char_root

# Kamera (Augenhöhe 1,6 m, 8° Neigung)
cam_d = bpy.data.cameras.new("char_camera")
cam_d.lens = 14.0
cam_d.sensor_width = 36.0
cam_d.sensor_fit = "AUTO"
cam_d.clip_start = 0.05
cam_d.clip_end = 200.0
cam = bpy.data.objects.new("char_camera", cam_d)
sc.collection.objects.link(cam)
cam.parent = char_root
cam.location = (0.0, 0.46, 1.6)
cam.rotation_euler = (1.4312, 0.0, 0.0)
sc.camera = cam

god_d = bpy.data.cameras.new("god_camera")
god_d.lens = 24.0
god = bpy.data.objects.new("god_camera", god_d)
sc.collection.objects.link(god)
god.location = (0.0, -13.0, 10.5)
god.rotation_euler = (math.radians(50), 0.0, 0.0)

# Beobachter-Figur (Ritter, orange)
obs_root = bpy.data.objects.new("observer_root", None)
sc.collection.objects.link(obs_root)
knight_holder, knight_parts = import_char_generic(KNIGHT_GLB, KNIGHT_H, "glb")
knight_holder.name = "observer_model"
knight_holder.parent = obs_root
orange = bpy.data.materials.new("m_observer")
orange.use_nodes = True
_bs = orange.node_tree.nodes.get("Principled BSDF")
if _bs:
    _bs.inputs["Base Color"].default_value = (1.0, 0.52, 0.08, 1.0)
for o in knight_parts:
    if o.type == "MESH":
        o.data.materials.clear()
        o.data.materials.append(orange)
obs_root.hide_render = True
obs_root.hide_viewport = True
for _o in obs_root.children_recursive:      # hide_render vererbt sich nicht auf Kinder
    _o.hide_render = True
    _o.hide_viewport = True

# ------------------------------------------------------------------ Exporte
def export_usdz(path, objects):
    """USDZ Y-up für SceneKit: Inhalt um -90° um X kippen (Blender-Export liefert sonst Z-up)."""
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    objs = list(objects)
    roots = [o for o in objs if o.parent is None or o.parent not in objs]
    exp = bpy.data.objects.new("exp_root", None)
    sc.collection.objects.link(exp)
    saved = [(o, o.parent) for o in roots]
    for o in roots:
        o.parent = exp
    exp.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    bpy.context.view_layer.update()
    for o in objs + [exp]:
        try:
            o.select_set(True)
        except Exception:  # noqa: BLE001
            pass
    bpy.context.view_layer.objects.active = objs[0]
    if "FINISHED" not in bpy.ops.wm.usd_export(filepath=path, export_materials=True, export_animation=False, export_normals=True,
                                selected_objects_only=True, triangulate_meshes=True):
        raise RuntimeError("Blender export failed: bpy.ops.wm.usd_export")
    for o, p in saved:
        o.parent = p
    bpy.data.objects.remove(exp, do_unlink=True)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    print("USDZ", os.path.basename(path), os.path.getsize(path))


# Map-Export: nur die über place() platzierten Objekte (Quell-Assets bleiben in der Szene geparkt)
map_export = list(dict.fromkeys(PLACED))
for o in list(map_export):
    p = o.parent
    while p is not None:
        if p in PLACED and p not in map_export:
            map_export.append(p)
        p = p.parent
export_usdz(OUT_USDZ, map_export)
export_usdz(OUT_ROBOT_USDZ, [worker_holder] + worker_parts + list(worker_holder.children_recursive))

# ------------------------------------------------------------------ city.json
blockers = []
objects = {}
for it in items:
    bx = it["box"]
    if bx is None:
        continue
    if it["blocker"] == "box" or it["blocker"] == "custom":
        blockers.append([round(bx[0], 2), round(bx[2], 2), round(bx[1], 2), round(bx[3], 2)])
    if it["name"] and it["key"] not in ("red_ball", "blue_ball"):
        objects[it["key"]] = {"name": it["name"], "x": round((bx[0] + bx[1]) / 2.0, 2),
                              "y": round((bx[2] + bx[3]) / 2.0, 2),
                              "box": [round(bx[0], 2), round(bx[2], 2), round(bx[1], 2), round(bx[3], 2)]}
for nm in BALLS:
    bx_, by_ = BALLS[nm]
    objects[nm] = {"name": "roter Ball" if nm == "red_ball" else "blauer Ball", "x": bx_, "y": by_,
                   "box": [round(bx_ - BALL_RADIUS, 2), round(by_ - BALL_RADIUS, 2),
                           round(bx_ + BALL_RADIUS, 2), round(by_ + BALL_RADIUS, 2)], "ball": True}
# Kartenrand blockieren (4 Wandstreifen außerhalb der 16,8-m-Fläche)
for b in ([-9.5, 8.45, 9.5, 9.5], [-9.5, -9.5, 9.5, -8.45], [-9.5, -9.5, -8.45, 9.5], [8.45, -9.5, 9.5, 9.5]):
    blockers.append(b)

order = ["huette", "zelt_1", "zelt_2", "feuerstelle", "tisch", "fass", "kiste", "baum_1", "baum_2", "baum_3", "baum_4",
         "zielscheibe", "fahne", "fels", "red_ball", "blue_ball"]
order = [k for k in order if k in objects]
data = {
    "name": "Waldlager",
    "half": HALF,
    "walk_lim": WALK_LIM,
    "spawn": [0.0, -6.4, 0.0],
    "objects": {k: objects[k] for k in order},
    "sight": order,
    "blockers": blockers,
    "balls": {k: [v[0], v[1]] for k, v in BALLS.items()},
    "ball_radius": BALL_RADIUS,
}
with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, indent=1)
print("CITY_JSON", len(objects), "objects", len(blockers), "blockers")

if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND):
    raise RuntimeError("Blender export failed: bpy.ops.wm.save_as_mainfile")
print("SAVED", OUT_BLEND, os.path.getsize(OUT_BLEND))
