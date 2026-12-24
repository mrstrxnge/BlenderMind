"""Baut die v6-Welt „Creek Village" aus dem fertigen Quell-Blend (assets/creek/Creek_Village_V5.blend).

  blender -b assets/creek/Creek_Village_V5.blend --python-exit-code 1 -P world/build_creek.py

Nutzt die Map wie geliefert (nichts umgestaltet, keine Objektliste, keine Bälle):
Dorfkern (52×50 m) ausschneiden, Gras-Büschel (V5_*) entfernen, Geometrie je Material zusammenfassen,
begehbare Zellen + Bodenhöhen per Raycast messen (Physik) und exportieren:
world/world.blend, world/city.usdz (Y-up), world/char_robot.usdz, world/city.json (name, bounds,
ground_z, heightmap, spawn, blockers).
"""
import json
import math
import os
import re
import time
from collections import defaultdict

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKER_FBX = os.path.join(ROOT, "assets", "chars", "worker.fbx")
KNIGHT_GLB = os.path.join(ROOT, "assets", "chars", "character-knight.glb")
OUT_BLEND = os.path.join(ROOT, "world", "world.blend")
OUT_USDZ = os.path.join(ROOT, "world", "city.usdz")
OUT_ROBOT_USDZ = os.path.join(ROOT, "world", "char_robot.usdz")
OUT_JSON = os.path.join(ROOT, "world", "city.json")

X0, X1, Y0, Y1 = -15.0, 37.0, -18.0, 32.0
STEP_W = 0.5
STEP_H = 1.0
CHAR_H = 1.75
KNIGHT_H = 1.65
WALK_WHITELIST = ("V4_Terrain", "Inner bend rounded gravel", "Bridge individual worn plank",
                  "Bridge approach stone tread", "Mill waterside boardwalk plank",
                  "Worn porch approach step", "Mill porch lower stair")
SLOPE_MAX = 0.70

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


def bbox_world(o):
    xs, ys, zs = [], [], []
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        xs.append(w.x); ys.append(w.y); zs.append(w.z)
    return min(xs), max(xs), min(ys), max(ys), min(zs), max(zs)


# ------------------------------------------------------------------ 1) Aufräumen: nur Dorfkern, ohne Gras-Büschel
objs = list(bpy.data.objects)
kept = []
for o in objs:
    if o.type not in ("MESH", "EMPTY"):
        continue
    if o.name.startswith("V5_"):
        continue
    b = bbox_world(o)
    cx, cy = (b[0] + b[1]) / 2, (b[2] + b[3]) / 2
    if not (X0 - 3 <= cx <= X1 + 3 and Y0 - 3 <= cy <= Y1 + 3):
        continue
    kept.append(o)
log("KEEP", len(kept), "of", len(objs))

# ------------------------------------------------------------------ 2) Höhenkarte + begehbare Zellen (Raycast)
dg = bpy.context.evaluated_depsgraph_get()
name_by_obj = {}
for o in kept:
    if o.type == "MESH":
        name_by_obj[o.name] = re.sub(r"\.\d+$", "", o.name)


def ray_hit(x, y):
    hit, loc, _n, _i, obj, _m = sc.ray_cast(dg, Vector((x, y, 80.0)), Vector((0, 0, -1)))
    if not hit:
        return None, None
    return loc.z, name_by_obj.get(obj.name, obj.name)


gw = int(round((X1 - X0) / STEP_W))
gh = int(round((Y1 - Y0) / STEP_W))
hz = [[None] * gw for _ in range(gh)]
walk_raw = [[False] * gw for _ in range(gh)]
t0 = time.time()
for j in range(gh):
    y = Y0 + (j + 0.5) * STEP_W
    for i in range(gw):
        x = X0 + (i + 0.5) * STEP_W
        z, nm = ray_hit(x, y)
        hz[j][i] = z
        if z is not None and z < 9.0 and nm and any(k in nm for k in WALK_WHITELIST):
            walk_raw[j][i] = True
log("RAY", gw, gh, "sec", round(time.time() - t0, 1))

walk = [[False] * gw for _ in range(gh)]
for j in range(1, gh - 1):
    for i in range(1, gw - 1):
        if not walk_raw[j][i]:
            continue
        z = hz[j][i]
        if z is None or z <= 1.4:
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

# größte Zusammenhangskomponente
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


def cell_xy(i, j):
    return X0 + (i + 0.5) * STEP_W, Y0 + (j + 0.5) * STEP_W


def nearest_walk(tx, ty, max_r=12.0):
    best = None
    for (j, i) in wset:
        x, y = cell_xy(i, j)
        d = math.hypot(x - tx, y - ty)
        if d <= max_r and (best is None or d < best[0]):
            best = (d, x, y, i, j, hz[j][i])
    return best


# ------------------------------------------------------------------ 3) Objekte säubern + je Material zusammenfassen
for o in objs:
    if o in kept:
        continue
    bpy.data.objects.remove(o, do_unlink=True)
for o in kept:
    o.select_set(False)
    if o.type == "MESH":
        for m in list(o.modifiers):
            o.modifiers.remove(m)

by_mat = defaultdict(list)
for o in kept:
    if o.type != "MESH":
        continue
    mat = o.data.materials[0].name if o.data.materials and o.data.materials[0] else "none"
    by_mat[mat].append(o)
joined = []
for mat, lst in sorted(by_mat.items()):
    if len(lst) > 1:
        tgt = lst[0]
        try:
            with bpy.context.temp_override(active_object=tgt, object=tgt,
                                           selected_objects=lst, selected_editable_objects=lst):
                bpy.ops.object.join()
        except Exception as e:  # noqa: BLE001
            log("JOIN_ERR", mat, str(e)[:80])
        merged = tgt
    else:
        merged = lst[0]
    merged.name = "cv_" + re.sub(r"[^A-Za-z0-9]+", "_", mat)[:40]
    joined.append(merged)
log("JOINED", len(joined), "meshes from", sum(len(v) for v in by_mat.values()), "objects")

# ------------------------------------------------------------------ 4) Licht, Himmel, Figuren, Kameras
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 448, 336
sc.render.resolution_percentage = 100
try:
    sc.eevee.taa_render_samples = 8
except Exception:  # noqa: BLE001
    pass
sc.view_settings.view_transform = "Standard"
for o in list(bpy.data.objects):
    if o.type in ("LIGHT", "CAMERA"):
        bpy.data.objects.remove(o, do_unlink=True)
w = bpy.data.worlds.new("World")
sc.world = w
w.use_nodes = True
bg = w.node_tree.nodes.get("Background")
if bg:
    bg.inputs[0].default_value = (0.55, 0.72, 0.95, 1.0)
    bg.inputs[1].default_value = 0.6
for nm, energy, rot, shadow in (("sun", 2.4, (0.8727, 0.0, 0.5236), True), ("fill", 0.4, (0.4363, 0.0, -2.0944), False)):
    ld = bpy.data.lights.new(nm, "SUN")
    ld.energy = energy
    ld.use_shadow = shadow
    lo = bpy.data.objects.new(nm, ld)
    sc.collection.objects.link(lo)
    lo.rotation_euler = rot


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
cam_d.clip_end = 300.0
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

# ------------------------------------------------------------------ 5) Spawn + Blocker (aus begehbaren Zellen)
sp = nearest_walk(24.5, 2.5) or nearest_walk(27.0, 13.5, 20.0)   # offene Wiese südlich des Dorfes, Blick Norden zum Dorf
SPAWN = (round(sp[1], 2), round(sp[2], 2), 0.0) if sp else (0.0, 0.0, 0.0)
log("SPAWN", SPAWN, "z", round(sp[5], 2) if sp else None)

blocked = [[(j, i) not in wset for i in range(gw)] for j in range(gh)]
rects = []
for j in range(gh):
    i = 0
    while i < gw:
        if blocked[j][i]:
            i0 = i
            while i < gw and blocked[j][i]:
                i += 1
            rects.append([round(X0 + i0 * STEP_W, 2), round(Y0 + j * STEP_W, 2),
                          round(X0 + i * STEP_W, 2), round(Y0 + (j + 1) * STEP_W, 2)])
        else:
            i += 1
merged = {}
for b in rects:
    key = (b[0], b[2])
    if key in merged and abs(merged[key][3] - b[1]) < 1e-6 and merged[key][0] == b[0] and merged[key][2] == b[2]:
        merged[key][3] = b[3]
    elif key in merged and abs(merged[key][1] - b[3]) < 1e-6:
        merged[key][1] = b[1]
    else:
        merged[(key, b[1])] = b
blockers = [list(v) for v in merged.values()]
for b in ([-19.0, Y1, X1 + 4.0, Y1 + 6.0], [-19.0, Y0 - 6.0, X1 + 4.0, Y0],
          [-19.0, Y0, X0, Y1], [X1, Y0, X1 + 4.0, Y1]):
    blockers.append(b)
log("BLOCKERS", len(blockers))

# ------------------------------------------------------------------ 6) Höhenkarte (1 m)
hmw = int(round((X1 - X0) / STEP_H))
hmh = int(round((Y1 - Y0) / STEP_H))
hmap = []
for j in range(hmh):
    y = Y0 + (j + 0.5) * STEP_H
    row = []
    for i in range(hmw):
        x = X0 + (i + 0.5) * STEP_H
        z, _nm = ray_hit(x, y)
        row.append(round(z, 2) if z is not None and z < 40 else -99.0)
    hmap.append(row)
log("HEIGHTMAP", hmw, hmh)


# ------------------------------------------------------------------ 7) Exporte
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
    res = bpy.ops.wm.usd_export(filepath=path, export_materials=True, export_animation=False,
                                export_normals=True, selected_objects_only=True, triangulate_meshes=True)
    for o, p in saved:
        o.parent = p
    bpy.data.objects.remove(exp, do_unlink=True)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    log("USDZ", os.path.basename(path), res, os.path.getsize(path))


export_usdz(OUT_USDZ, list(joined))
export_usdz(OUT_ROBOT_USDZ, [worker_holder] + worker_parts + list(worker_holder.children_recursive))

data = {
    "name": "Creek Village",
    "bounds": [X0, X1, Y0, Y1],
    "ground_z": round(sp[5], 2) if sp else 0.0,
    "heightmap": {"x0": X0, "y0": Y0, "step": STEP_H, "w": hmw, "h": hmh, "z": hmap},
    "spawn": [SPAWN[0], SPAWN[1], SPAWN[2]],
    "blockers": blockers,
}
with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
log("CITY_JSON", len(blockers), "blockers", os.path.getsize(OUT_JSON), "bytes")

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
log("SAVED", OUT_BLEND, os.path.getsize(OUT_BLEND), "total_sec", round(time.time() - t_start, 1))
