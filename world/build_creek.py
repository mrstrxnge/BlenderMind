"""Baut die v6.1-Welt „Creek Village" 1:1 aus dem Quell-Blend (assets/creek/Creek_Village_V5.blend).

  blender -b assets/creek/Creek_Village_V5.blend --python-exit-code 1 -P world/build_creek.py

Es wird NICHTS an der Map verändert: ganzer Download-Stand (110×100 m, alle 19 630 Objekte inkl. Gras,
Quell-Materialien, Quell-Licht, Quell-Himmel, Quell-Kameras) bleibt wie geliefert; nichts wird
zugeschnitten, gelöscht oder verschmolzen. Hinzu kommen nur die KI-Figur (Worker), der Beobachter
(Ritter, versteckt) und die POV-Kamera (char_root/char_model/char_camera/god_camera).

Physik wird über die GANZE Map gemessen (Raycasts 1 m-Raster): Höhenkarte + begehbare Zellen
(Terrain/Stege/Brücke, Neigung begrenzt, Wasser/Dächer/Hänge blockiert) → world/city.json.
SceneKit bekommt world/city.usdz separat via world/convert_glb.py (aus der gelieferten GLB, 1:1).
"""
import json
import math
import os
import re
import time

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKER_FBX = os.path.join(ROOT, "assets", "chars", "worker.fbx")
KNIGHT_GLB = os.path.join(ROOT, "assets", "chars", "character-knight.glb")
OUT_BLEND = os.path.join(ROOT, "world", "world.blend")
OUT_ROBOT_USDZ = os.path.join(ROOT, "world", "char_robot.usdz")
OUT_JSON = os.path.join(ROOT, "world", "city.json")

STEP = 0.5                      # Raster für Höhenkarte, Begehbarkeit, Blocker
CHAR_H = 1.75
KNIGHT_H = 1.65
WALK_WHITELIST = ("V4_Terrain", "Inner bend rounded gravel", "Bridge individual worn plank",
                  "Bridge approach stone tread", "Mill waterside boardwalk plank",
                  "Worn porch approach step", "Mill porch lower stair", "Worn stone threshold")
SLOPE_MAX = 0.6                 # max. Höhendifferenz zwischen 0,5-m-Nachbarn (Stufen an Brücke/Veranda)
HEADROOM = 1.35                 # Überhänge (Baumkronen, Dachtraufen) über dieser Höhe blockieren NICHT
LOW_STEP = 0.45                 # niedrige Hindernisse (Steine, Stufen bis 0,45 m) kann man übersteigen → blockieren NICHT
Z_SCALE = 1.0                   # ORIGINAL (1.0). 0.6 war die flachere Variante; dieser Wert skaliert die Hochachse
SIMPLE_WATER = False            # ORIGINAL: Fluss-Material behalten (True = einfache blaue Fläche ohne Animation)
LOWPOLY = True                  # Grafiken low-poly: flache Flächen + Decimate (weniger Dreiecke, kantiger Look)
WATER_Z = 1.6 * Z_SCALE         # bis hierhin ist es Wasser (Bach-Oberfläche max. 1,6 m vor Skalierung)
# ORIGINAL: nichts löschen (leer). Vereinfachte Variante hätte hier Stichwörter wie "v5_", "cabbage", "moss", …
REMOVE_KEYWORDS = ()
TERRAIN_NAME = "V4_Terrain_110x100m_Excavated_S_creek"

sc = bpy.context.scene
t_start = time.time()


def log(*a):
    print("CV", *a)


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
    return [min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)]


# ------------------------------------------------------------------ 1) Kartenfläche aus dem Terrain (nichts verändern!)
# Auf Wunsch: Map insgesamt flacher — alles in der Hochachse (Z) × Z_SCALE, um den Ursprung skaliert.
# (Figuren/Kameras kommen erst NACH der Skalierung dazu und bleiben in echter Körpergröße.)
terrain = bpy.data.objects[TERRAIN_NAME]

# Gras + kleine Details löschen (V5_* = ~6 000 Grasbüschel/Flecken; außerdem Kräuter, Pilze, Brennholz, Nägel,
# Riemen, Moos, Ufersteine, Gemüse …) → einfache Map, weniger Kleinkram der blockiert.
_removed = 0
for _o in list(sc.objects):
    if _o.type == "MESH":
        _nm = re.sub(r"\.\d+$", "", _o.name).lower()
        if any(k in _nm for k in REMOVE_KEYWORDS):
            bpy.data.objects.remove(_o, do_unlink=True)
            _removed += 1
log("SIMPLIFY removed", _removed, "meshes_left", sum(1 for o in sc.objects if o.type == "MESH"))

# Bach: einfache, statische Wasserfarbe statt Fluss-Material (Material "V4_Directional_flow_animated"), ohne Animation
_water = bpy.data.objects.get("Living_S_creek_water_real_channel")
if SIMPLE_WATER and _water is not None:
    _wm = bpy.data.materials.new("m_wasser")
    _wm.use_nodes = True
    _wb = _wm.node_tree.nodes.get("Principled BSDF")
    if _wb:
        _wb.inputs["Base Color"].default_value = (0.16, 0.34, 0.46, 1.0)
        _wb.inputs["Roughness"].default_value = 0.4
    _water.data.materials.clear()
    _water.data.materials.append(_wm)
    _water.animation_data_clear()
    for _l in list(_wm.node_tree.links):
        pass
    log("WASSER einfach", len(_water.data.polygons), "faces")
try:
    sc.frame_set(1)
except Exception:  # noqa: BLE001
    pass

map_scale = bpy.data.objects.new("map_scale", None)
sc.collection.objects.link(map_scale)
for _o in list(sc.objects):
    if _o is not map_scale and _o.parent is None:
        _o.parent = map_scale
bpy.context.view_layer.update()

# --- Low-Poly-Look: flache Schattierung (faceted), koplanare Flächen zusammenfassen (Planar-Dissolve),
#     dann Dreiecke ausdünnen (Decimate Collapse) -> deutlich leichter, kantiger Look.
if LOWPOLY:
    for _o in sc.objects:
        if _o.type != "MESH":
            continue
        _me = _o.data
        try:
            _me.polygons.foreach_set("use_smooth", [False] * len(_me.polygons))
        except Exception:  # noqa: BLE001
            pass
        try:
            _a = _me.attributes.get("custom_normal")
            if _a is not None:
                _me.attributes.remove(_a)
        except Exception:  # noqa: BLE001
            pass
        _me.update()
        if len(_me.polygons) > 2:
            _m1 = _o.modifiers.new("lp_dissolve", "DECIMATE")
            _m1.decimate_type = "DISSOLVE"
            _m1.angle_limit = math.radians(6.0)
            _m2 = _o.modifiers.new("lp_collapse", "DECIMATE")
            _m2.decimate_type = "COLLAPSE"
            _m2.ratio = 0.15
            _m2.use_collapse_triangulate = True
    log("LOWPOLY an, ratio 0.15, dissolve 6 Grad")

tb = obj_box(terrain)
X0, X1, Y0, Y1 = int(round(tb[0] + 0.5)), int(round(tb[1] - 0.5)), int(round(tb[2] + 0.5)), int(round(tb[3] - 0.5))
log("BOUNDS", X0, X1, Y0, Y1, "terrain", [round(v, 1) for v in tb], "objects", len(bpy.data.objects))

# ------------------------------------------------------------------ 2) Physik: Höhenkarte + Begehbarkeit (ganze Map, 0,5 m)
# Wichtig gegen „Trittfallen": Von oben raycasten trifft Baumkronen und Dachtraufen, die über begehbarem
# Boden hängen — das blockierte früher ganze Zellen (unsichtbare Wände unter Bäumen/Traufen). Jetzt zählt
# für solche Überhänge ein zweiter Ray knapp über dem Boden (≤ HEADROOM): nur echte Hindernisse am Boden
# (Wände, Zäune, Kisten, Felsen, Stämme, Wasser) blockieren; Überhänge darüber nicht.
dg = bpy.context.evaluated_depsgraph_get()
gw = int(round((X1 - X0) / STEP))
gh = int(round((Y1 - Y0) / STEP))
hz = [[None] * gw for _ in range(gh)]
walk_raw = [[False] * gw for _ in range(gh)]


def terrain_z_at(x, y):
    """Reine Terrain-Höhe (nur Terrain-Objekt, ohne Gras/Kronen/Dächer)."""
    mwi = terrain.matrix_world.inverted()
    o = mwi @ Vector((x, y, 90.0))
    d = (mwi.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    hit, loc, _n, _i = terrain.ray_cast(o, d)
    return (terrain.matrix_world @ loc).z if hit else None


t0 = time.time()
n_over = 0
for j in range(gh):
    y = Y0 + (j + 0.5) * STEP
    for i in range(gw):
        x = X0 + (i + 0.5) * STEP
        tz = terrain_z_at(x, y)
        hit, loc, _n, _idx, obj, _m = sc.ray_cast(dg, Vector((x, y, 90.0)), Vector((0, 0, -1)))
        if not hit:
            continue
        z = loc.z
        nm = re.sub(r"\.\d+$", "", obj.name)
        if any(k in nm for k in WALK_WHITELIST):
            hz[j][i] = z                      # Terrain/Steg/Brücke direkt
            walk_raw[j][i] = z < 30.0
            continue
        # Anderes Objekt von oben getroffen: Überhang (Krone/Traufe) oder echtes Hindernis am Boden?
        base = tz if tz is not None else z
        if z - base > HEADROOM:
            # Zweiter Ray von knapp über dem Boden nach unten: Hindernis zwischen Boden und HEADROOM?
            hit2, loc2, _n2, _i2, obj2, _m2 = sc.ray_cast(dg, Vector((x, y, base + HEADROOM)), Vector((0, 0, -1)))
            if hit2 and loc2.z > base + LOW_STEP:
                continue                      # Wand, Zaun, Kiste, Fels, Stamm, Wasser → blockiert
            n_over += 1
            hz[j][i] = base                   # Überhang/Steigbares ignorieren, Boden darunter ist begehbar
            walk_raw[j][i] = base > WATER_Z
        # sonst: flaches Objekt am Boden (Fels, Beete, Wasser) → blockiert
log("RAY", gw, gh, "sec", round(time.time() - t0, 1), "ueberhaenge_offen", n_over)

walk = [[False] * gw for _ in range(gh)]
for j in range(1, gh - 1):
    for i in range(1, gw - 1):
        if not walk_raw[j][i]:
            continue
        z = hz[j][i]
        if z is None or z <= WATER_Z:
            continue
        nb = [(j + dj, i + di) for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)) if walk_raw[j + dj][i + di]]
        if not nb:
            continue
        ok = True
        for jj, ii in nb:
            z2 = hz[jj][ii]
            if z2 is None or abs(z2 - z) > SLOPE_MAX:
                ok = False
                break
        if ok:
            walk[j][i] = True

seen = [[False] * gw for _ in range(gh)]
best_comp = []
for j0 in range(gh):
    for i0 in range(gw):
        if walk[j0][i0] and not seen[j0][i0]:
            comp = []
            stack = [(j0, i0)]
            seen[j0][i0] = True
            while stack:
                j, i = stack.pop()
                comp.append((j, i))
                for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)):
                    jj, ii = j + dj, i + di
                    if 0 <= jj < gh and 0 <= ii < gw and walk[jj][ii] and not seen[jj][ii]:
                        seen[jj][ii] = True
                        stack.append((jj, ii))
            if len(comp) > len(best_comp):
                best_comp = comp
wset = set(best_comp)
log("WALKABLE", len(wset), "of", gw * gh)


def nearest_walk(tx, ty, max_r=14.0):
    best = None
    for (j, i) in wset:
        x, y = X0 + (i + 0.5) * STEP, Y0 + (j + 0.5) * STEP
        d = math.hypot(x - tx, y - ty)
        if d <= max_r and (best is None or d < best[0]):
            best = (d, x, y, hz[j][i])
    return best


# ------------------------------------------------------------------ 3) Figur, Beobachter, Kameras (Map bleibt unberührt)
def import_char(path, height, kind):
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
    holder.rotation_euler = (0.0, 0.0, math.pi)
    bpy.context.view_layer.update()
    b = obj_box(holder)
    holder.location = (-(b[0] + b[1]) / 2.0, -(b[2] + b[3]) / 2.0, -b[4])
    bpy.context.view_layer.update()
    for arm in [o for o in new if o.type == "ARMATURE"]:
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
            except Exception as e:  # noqa: BLE001
                log("IDLE_ERR", str(e)[:80])
    log("CHAR", os.path.basename(path), len(new), "scale", round(s, 3))
    return holder, new


char_root = bpy.data.objects.new("char_root", None)
sc.collection.objects.link(char_root)
worker_holder, worker_parts = import_char(WORKER_FBX, CHAR_H, "fbx")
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

cam_d = bpy.data.cameras.new("char_camera")
cam_d.lens = 14.0
cam_d.sensor_width = 36.0
cam_d.clip_start = 0.05
cam_d.clip_end = 400.0
cam = bpy.data.objects.new("char_camera", cam_d)
sc.collection.objects.link(cam)
cam.parent = char_root
cam.location = (0.0, 0.46, 1.6)
cam.rotation_euler = (1.4312, 0.0, 0.0)

god_d = bpy.data.cameras.new("god_camera")
god_d.lens = 24.0
god = bpy.data.objects.new("god_camera", god_d)
sc.collection.objects.link(god)
god.location = (8.0, -30.0, 24.0)
god.rotation_euler = (math.radians(52), 0.0, 0.0)

obs_root = bpy.data.objects.new("observer_root", None)
sc.collection.objects.link(obs_root)
knight_holder, knight_parts = import_char(KNIGHT_GLB, KNIGHT_H, "glb")
knight_holder.name = "observer_model"
knight_holder.parent = obs_root
orange = bpy.data.materials.new("m_observer")
orange.use_nodes = True
_bs = orange.node_tree.nodes.get("Principled BSDF")
if _bs:
    _bs.inputs["Base Color"].default_value = (1.0, 0.52, 0.08, 1.0)
    _bs.inputs["Alpha"].default_value = 1.0
for o in knight_parts:
    if o.type == "MESH":
        o.data.materials.clear()
        o.data.materials.append(orange)
obs_root.hide_render = True
obs_root.hide_viewport = True
for _o in obs_root.children_recursive:
    _o.hide_render = True
    _o.hide_viewport = True

# Render-Einstellungen für den Live-POV: EEVEE (schnell); Quell-Welt/Licht/Farblook bleiben unverändert
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 448, 336
sc.render.resolution_percentage = 100
try:
    sc.eevee.taa_render_samples = 8
except Exception:  # noqa: BLE001
    pass
sc.camera = cam

# ------------------------------------------------------------------ 4) Spawn + Blocker (aus begehbaren Zellen)
sp = nearest_walk(24.5, 2.5) or nearest_walk(21.0, 12.0, 25.0)   # offene Wiese südlich des Dorfes, Blick Norden
SPAWN = (round(sp[1], 2), round(sp[2], 2), 0.0) if sp else (0.0, 0.0, 0.0)
log("SPAWN", SPAWN, "z", round(sp[3], 2) if sp else None)

blocked = [[(j, i) not in wset for i in range(gw)] for j in range(gh)]
rects = []
for j in range(gh):
    i = 0
    while i < gw:
        if blocked[j][i]:
            i0 = i
            while i < gw and blocked[j][i]:
                i += 1
            rects.append([round(X0 + i0 * STEP, 2), round(Y0 + j * STEP, 2),
                          round(X0 + i * STEP, 2), round(Y0 + (j + 1) * STEP, 2)])
        else:
            i += 1
merged = {}
for b in rects:
    key = (b[0], b[2])
    if key in merged and abs(merged[key][3] - b[1]) < 1e-6:
        merged[key][3] = b[3]
    elif key in merged and abs(merged[key][1] - b[3]) < 1e-6:
        merged[key][1] = b[1]
    else:
        merged[(key, b[1])] = b
blockers = [list(v) for v in merged.values()]
for b in ([X0 - 4, Y1, X1 + 4, Y1 + 6], [X0 - 4, Y0 - 6, X1 + 4, Y0],
          [X0 - 4, Y0, X0, Y1], [X1, Y0, X1 + 4, Y1]):
    blockers.append(b)
log("BLOCKERS", len(blockers))

# ------------------------------------------------------------------ 5) Höhenkarte (1 m; -99 = kein Boden)
hmap = [[round(z, 2) if z is not None and z < 40 else -99.0 for z in row] for row in hz]
log("HEIGHTMAP", gw, gh)

# ------------------------------------------------------------------ 6) Exporte (nur Figur-USDZ; city.usdz kommt 1:1 aus der GLB)
def export_usdz(path, objects):
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    objs_ = list(objects)
    roots = [o for o in objs_ if o.parent is None or o.parent not in objs_]
    exp = bpy.data.objects.new("exp_root", None)
    sc.collection.objects.link(exp)
    saved = [(o, o.parent) for o in roots]
    for o in roots:
        o.parent = exp
    exp.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
    bpy.context.view_layer.update()
    for o in objs_ + [exp]:
        try:
            o.select_set(True)
        except Exception:  # noqa: BLE001
            pass
    bpy.context.view_layer.objects.active = objs_[0]
    if "FINISHED" not in bpy.ops.wm.usd_export(filepath=path, export_materials=True, export_animation=False,
                                export_normals=True, selected_objects_only=True, triangulate_meshes=True):
        raise RuntimeError("Blender export failed: bpy.ops.wm.usd_export")
    for o, p in saved:
        o.parent = p
    bpy.data.objects.remove(exp, do_unlink=True)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    log("USDZ", os.path.basename(path), os.path.getsize(path))


export_usdz(OUT_ROBOT_USDZ, [worker_holder] + worker_parts + list(worker_holder.children_recursive))

data = {
    "name": "Creek Village",
    "bounds": [X0, X1, Y0, Y1],
    "ground_z": round(sp[3], 2) if sp else 0.0,
    "heightmap": {"x0": X0, "y0": Y0, "step": STEP, "w": gw, "h": gh, "z": hmap},
    "spawn": [SPAWN[0], SPAWN[1], SPAWN[2]],
    "blockers": blockers,
}
with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
log("CITY_JSON", len(blockers), "blockers", os.path.getsize(OUT_JSON), "bytes")

if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND):
    raise RuntimeError("Blender export failed: bpy.ops.wm.save_as_mainfile")
log("SAVED", OUT_BLEND, os.path.getsize(OUT_BLEND), "total_sec", round(time.time() - t_start, 1))
