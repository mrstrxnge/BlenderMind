"""Baut ein fertiges Karten-Paket aus der einfachen 200×200-Ebene (Map_200x200.blend).

  BM_PACK_DIR="$HOME/Library/Application Support/BlenderMind/maps/Map_200x200" \\
    blender -b ~/Desktop/Map_200x200.blend --python-exit-code 1 -P world/build_flatmap.py

Erzeugt im Paketordner: world.blend, city.json, city.usdz, char_robot.usdz.
Map: 200×200 m Ebene (z=0), keine Hindernisse außer Kartenrand; Spawn (0, 0).
"""
import json
import math
import os
import time

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORKER_FBX = os.path.join(ROOT, "assets", "chars", "worker.fbx")
KNIGHT_GLB = os.path.join(ROOT, "assets", "chars", "character-knight.glb")
OUT_DIR = os.environ.get("BM_PACK_DIR") or os.path.join(os.path.expanduser("~"),
                                                       "Library/Application Support/BlenderMind/maps/Map_200x200")
os.makedirs(OUT_DIR, exist_ok=True)
OUT_BLEND = os.path.join(OUT_DIR, "world.blend")
OUT_JSON = os.path.join(OUT_DIR, "city.json")
OUT_CITY_USDZ = os.path.join(OUT_DIR, "city.usdz")
OUT_ROBOT_USDZ = os.path.join(OUT_DIR, "char_robot.usdz")

CHAR_H, KNIGHT_H = 1.75, 1.65
MAP_NAME = "Map 200×200"
GROUND_NAME = "Map_200x200"

sc = bpy.context.scene
t0 = time.time()


def log(*a):
    print("CVF", *a)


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


ground = bpy.data.objects[GROUND_NAME]
gb = obj_box(ground)
X0, X1, Y0, Y1 = round(gb[0]) + 1, round(gb[1]) - 1, round(gb[2]) + 1, round(gb[3]) - 1
log("BOUNDS", X0, X1, Y0, Y1, "ground", [round(v, 1) for v in gb])

# Himmel heller als im Quell-Blend (0.05 dunkel) → POV-Bild freundlich wie in der App
w = sc.world
if w and w.use_nodes:
    bg = w.node_tree.nodes.get("Background")
    if bg:
        bg.inputs[0].default_value = (0.55, 0.72, 0.95, 1.0)
        bg.inputs[1].default_value = 1.0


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

sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y = 448, 336
sc.render.resolution_percentage = 100
try:
    sc.eevee.taa_render_samples = 8
except Exception:  # noqa: BLE001
    pass
sc.camera = cam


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


export_usdz(OUT_ROBOT_USDZ, [worker_holder] + worker_parts + list(worker_holder.children_recursive))
export_usdz(OUT_CITY_USDZ, [ground])

SPAWN = [0.0, 0.0, 0.0]
STEP = 1.0
gw, gh = int(round((X1 - X0) / STEP)), int(round((Y1 - Y0) / STEP))
hmap = [[0.0] * gw for _ in range(gh)]
blockers = [[X0 - 4.0, Y1, X1 + 4.0, Y1 + 6.0], [X0 - 4.0, Y0 - 6.0, X1 + 4.0, Y0],
            [X0 - 4.0, Y0, X0, Y1], [X1, Y0, X1 + 4.0, Y1]]
data = {
    "name": MAP_NAME,
    "bounds": [float(X0), float(X1), float(Y0), float(Y1)],
    "ground_z": 0.0,
    "heightmap": {"x0": float(X0), "y0": float(Y0), "step": STEP, "w": gw, "h": gh, "z": hmap},
    "spawn": SPAWN,
    "blockers": blockers,
}
with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
log("CITY_JSON", len(blockers), "blockers", gw, "x", gh, "cells", os.path.getsize(OUT_JSON), "bytes")

bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND)
log("SAVED", OUT_BLEND, os.path.getsize(OUT_BLEND), "total_sec", round(time.time() - t0, 1))
