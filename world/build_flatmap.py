"""Baut ein fertiges Karten-Paket aus einem beliebigen Blender-Blend (Ebene/Terrain + optional Objekte).

  BM_PACK_DIR="$HOME/Library/Application Support/BlenderMind/maps/<Name>" \\
    blender -b <map>.blend --python-exit-code 1 -P world/build_flatmap.py

Erzeugt im Paketordner: world.blend, city.json, city.usdz, char_robot.usdz.
- Boden/Terrain = flächengrößtes Mesh (oder Name enthält ground/terrain/map/floor).
- Physik: Raycasts mit 0,5-m-Raster über die ganze Karte; andere Objekte blockieren nur, wenn sie
  zwischen 0,45 m und 1,35 m über dem Boden liegen (niedrige Stufen/Steine ≤ 0,45 m und Überhänge
  wie Baumkronen/Dächer > 1,35 m blockieren NICHT). Wasser gibt es hier nicht.
- Bearbeitet wird `source.blend` im Paketordner; die App baut das Paket automatisch neu, wenn
  source.blend neuer ist als world.blend/city.json/city.usdz (beim App-Start), sonst
  tools/rebuild_map.sh <packdir>.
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
OUT_DIR = os.environ.get("BM_PACK_DIR") or os.path.join(os.path.expanduser("~"),
                                                       "Library/Application Support/BlenderMind/maps/Map_200x200")
os.makedirs(OUT_DIR, exist_ok=True)
OUT_BLEND = os.path.join(OUT_DIR, "world.blend")
OUT_JSON = os.path.join(OUT_DIR, "city.json")
OUT_CITY_USDZ = os.path.join(OUT_DIR, "city.usdz")
OUT_ROBOT_USDZ = os.path.join(OUT_DIR, "char_robot.usdz")
OUT_LIVE_BLEND = os.path.join(OUT_DIR, "live.blend")
OUT_OBJEKTE = os.path.join(OUT_DIR, "objekte.json")

CHAR_H, KNIGHT_H = 1.75, 1.65
STEP = 0.5            # Physik-Raster
SLOPE_MAX = 0.6       # max. Höhendifferenz zwischen 0,5-m-Nachbarn
HEADROOM = 1.35       # Überhänge (Kronen/Traufen) darüber blockieren nicht
LOW_STEP = 0.45       # niedrige Objekte (Stufen/Steine) bis dahin steigt man drüber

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


# ---------------------------------------------------------------- 1) Boden finden
meshes = [o for o in sc.objects if o.type == "MESH"]
if not meshes:
    raise SystemExit("CVF ERROR: kein Mesh in der Datei")


def area_xy(o):
    b = obj_box(o)
    return 0.0 if b is None else max(0.0, (b[1] - b[0]) * (b[3] - b[2]))


cands = [o for o in meshes if any(k in o.name.lower() for k in ("ground", "terrain", "map", "floor"))]
ground = max(cands or meshes, key=area_xy)
gb = obj_box(ground)
X0, X1, Y0, Y1 = int(round(gb[0] + 1)), int(round(gb[1] - 1)), int(round(gb[2] + 1)), int(round(gb[3] - 1))
obstacles = [o for o in meshes if o is not ground and o not in ground.children_recursive]
# "Alles behalten": Render-/Sichtbarkeitsflags der Quelle nicht übernehmen (sonst fehlen Objekte im USDZ/POV)
for _o in meshes:
    try:
        _o.hide_render = False
        _o.hide_viewport = False
        _o.hide_set(False)
    except Exception:  # noqa: BLE001
        pass
log("GROUND", ground.name, "bounds", X0, X1, Y0, Y1, "ground_bbox", [round(v, 1) for v in gb], "obstacle_meshes", len(obstacles))

# Himmel aufhellen, falls dunkel (0,05 wie im Quell-Blend)
w = sc.world
if w and w.use_nodes:
    bg = w.node_tree.nodes.get("Background")
    if bg and max(bg.inputs[0].default_value[:3]) < 0.2:
        bg.inputs[0].default_value = (0.55, 0.72, 0.95, 1.0)
        bg.inputs[1].default_value = 1.0

# Jedes Objekt ist fest: blockiert, wo zwischen 0,08 m und 1,8 m über Grund Geometrie liegt (BM_ALL_SOLID=0 schaltet ab)
ALL_SOLID = os.environ.get("BM_ALL_SOLID", "1") != "0"
log("ALL_SOLID", ALL_SOLID)

# Low-Poly-Look optional (BM_LOWPOLY=1): flache Flächen + Planar-Dissolve + Decimate
LOWPOLY = os.environ.get("BM_LOWPOLY") == "1"
if LOWPOLY:
    _lp = 0
    for _o in meshes:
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
            _lp += 1
    bpy.context.view_layer.update()
    log("LOWPOLY", _lp, "meshes ratio 0.15")

# Große Karten: Raster automatisch gröber halten (max ~420 Zellen pro Achse, sonst zu groß)
_longest = max(X1 - X0, Y1 - Y0)
if _longest / STEP > 420:
    STEP = math.ceil(_longest / 420.0 * 2) / 2.0
    SLOPE_MAX = SLOPE_MAX * STEP / 0.5
    log("STEP", STEP, "fuer Karte", _longest, "m")

# ---------------------------------------------------------------- 2) Physik (ganze Karte, 0,5 m)
gw, gh = int(round((X1 - X0) / STEP)), int(round((Y1 - Y0) / STEP))

# --- ALL_SOLID: Festkörper-Raster aus Dreiecks-Projektion -------------------------------------
# Jedes Hindernis blockiert seine Grundfläche: alle Dreiecke (jeder Höhe) werden in die XY-Ebene projiziert und in Rasterzellen gerastert (Kanten alle 0,1 m
# abgetastet + Innenflächen über Zellmitten/Ecken). So gibt es keine Lücken an dünnen Wänden/Beinen.
solid_cells = set()
if ALL_SOLID:
    _ts = time.time()
    _inv = 1.0 / STEP

    def _tri2d_mark(ax, ay, bx, by, cx, cy):
        _minx = min(ax, bx, cx); _maxx = max(ax, bx, cx)
        _miny = min(ay, by, cy); _maxy = max(ay, by, cy)
        i0 = max(0, int((_minx - X0) * _inv)); i1 = min(gw - 1, int((_maxx - X0) * _inv))
        j0 = max(0, int((_miny - Y0) * _inv)); j1 = min(gh - 1, int((_maxy - Y0) * _inv))
        if i1 < i0 or j1 < j0:
            return
        d = (bx - ax) * (cy - ay) - (cx - ax) * (by - ay)
        if abs(d) > 1e-12:
            # Innenfläche: Zellmitte oder eine der 4 Zellecken im Dreieck?
            for j in range(j0, j1 + 1):
                py = Y0 + (j + 0.5) * STEP
                for i in range(i0, i1 + 1):
                    px = X0 + (i + 0.5) * STEP
                    pts = ((px, py), (px - 0.25 * STEP, py - 0.25 * STEP), (px + 0.25 * STEP, py - 0.25 * STEP),
                           (px - 0.25 * STEP, py + 0.25 * STEP), (px + 0.25 * STEP, py + 0.25 * STEP))
                    hit = False
                    for qx, qy in pts:
                        u = ((bx - ax) * (qy - ay) - (cx - ax) * (by - ay)) / d * -1.0
                        u = ((bx - ax) * (qy - ay) - (qx - ax) * (by - ay)) / d
                        v = ((qx - ax) * (cy - ay) - (cx - ax) * (qy - ay)) / d
                        if u >= -1e-6 and v >= -1e-6 and u + v <= 1.0 + 1e-6:
                            hit = True
                            break
                    if hit:
                        solid_cells.add(j * gw + i)
        # Kanten dicht abtasten (fängt dünne Wände und Dreiecke, deren Mitte keine Zelle trifft)
        for (x0e, y0e, x1e, y1e) in ((ax, ay, bx, by), (bx, by, cx, cy), (cx, cy, ax, ay)):
            _l = math.hypot(x1e - x0e, y1e - y0e)
            _n = max(1, int(_l / 0.1) + 1)
            for k in range(_n + 1):
                t = k / _n
                ex = x0e + (x1e - x0e) * t
                ey = y0e + (y1e - y0e) * t
                ii = int((ex - X0) * _inv)
                jj = int((ey - Y0) * _inv)
                if 0 <= ii < gw and 0 <= jj < gh:
                    solid_cells.add(jj * gw + ii)

    _dg2 = bpy.context.evaluated_depsgraph_get()
    _ntri = 0
    for _ob in obstacles:
        try:
            _ev = _ob.evaluated_get(_dg2)
            _me = _ev.to_mesh()
            _mw = _ob.matrix_world
            _me.calc_loop_triangles()
            for _t in _me.loop_triangles:
                _v = [_mw @ _me.vertices[_t.vertices[k]].co for k in range(3)]
                # ALLE Dreiecke (jede Höhe) → jedes Objekt blockiert seine volle Grundfläche (nichts zum Durchlaufen/Daruntergehen)
                if max(p.z for p in _v) < 0.03:
                    continue
                _tri2d_mark(_v[0].x, _v[0].y, _v[1].x, _v[1].y, _v[2].x, _v[2].y)
                _ntri += 1
            _ev.to_mesh_clear()
        except Exception as _e:  # noqa: BLE001
            log("SOLID_FEHLER", _ob.name, str(_e)[:80])
    log("SOLID", len(solid_cells), "Zellen aus", _ntri, "Dreiecken in", round(time.time() - _ts, 1), "s")

hz = [[None] * gw for _ in range(gh)]
walk_raw = [[False] * gw for _ in range(gh)]
dg = bpy.context.evaluated_depsgraph_get()
g_mwi = ground.matrix_world.inverted()


def ground_z_at(x, y):
    o_l = g_mwi @ Vector((x, y, 90.0))
    d_l = (g_mwi.to_3x3() @ Vector((0.0, 0.0, -1.0))).normalized()
    hit, loc, _n, _i = ground.ray_cast(o_l, d_l)
    return (ground.matrix_world @ loc).z if hit else None


t0 = time.time()
for j in range(gh):
    y = Y0 + (j + 0.5) * STEP
    for i in range(gw):
        x = X0 + (i + 0.5) * STEP
        tz = ground_z_at(x, y)
        hit, loc, _n, _idx, obj, _m = sc.ray_cast(dg, Vector((x, y, 90.0)), Vector((0, 0, -1)))
        if not hit:
            if tz is not None:
                hz[j][i] = tz
                walk_raw[j][i] = True
            continue
        z = loc.z
        if obj is ground or obj in ground.children_recursive:
            hz[j][i] = z
            walk_raw[j][i] = True
            continue
        base = tz if tz is not None else 0.0
        if ALL_SOLID:
            if (j * gw + i) in solid_cells:
                continue
            hz[j][i] = base
            walk_raw[j][i] = True
            continue
        dz = z - base
        if dz <= LOW_STEP:
            hz[j][i] = base          # flaches Hindernis am Boden (Stufe/Stein) → steigbar
            walk_raw[j][i] = True
            continue
        if dz > HEADROOM:
            # Überhang? Zweiter Ray knapp über dem Boden: blockiert nur zwischen LOW_STEP und HEADROOM
            h2, l2, _n2, _i2, _o2, _m2 = sc.ray_cast(dg, Vector((x, y, base + HEADROOM)), Vector((0, 0, -1)))
            if h2 and l2.z > base + LOW_STEP:
                continue
            hz[j][i] = base
            walk_raw[j][i] = True
            continue
        # Hindernis zwischen Boden und 1,35 m → blockiert
log("RAY", gw, gh, "sec", round(time.time() - t0, 1), "walk_raw", sum(sum(1 for v in r if v) for r in walk_raw))

walk = [[False] * gw for _ in range(gh)]
for j in range(1, gh - 1):
    for i in range(1, gw - 1):
        if not walk_raw[j][i]:
            continue
        z = hz[j][i]
        if z is None:
            continue
        nb = [(j + dj, i + di) for dj, di in ((1, 0), (-1, 0), (0, 1), (0, -1)) if walk_raw[j + dj][i + di]]
        if not nb:
            continue
        if all(hz[jj][ii] is not None and abs(hz[jj][ii] - z) <= SLOPE_MAX for jj, ii in nb):
            walk[j][i] = True

seen = [[False] * gw for _ in range(gh)]
best = []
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
            if len(comp) > len(best):
                best = comp
wset = set(best)
log("WALKABLE", len(wset), "of", gw * gh)

tx, ty = 0.0, 0.0
_bs = os.environ.get("BM_SPAWN")            # optional: Startpunkt erzwingen, z. B. BM_SPAWN="24.5,2.5"
if _bs:
    try:
        tx, ty = [float(v) for v in _bs.split(",")[:2]]
        log("SPAWN_WUNSCH", tx, ty)
    except Exception:  # noqa: BLE001
        pass
if not (X0 < tx < X1 and Y0 < ty < Y1):
    tx, ty = (X0 + X1) / 2.0, (Y0 + Y1) / 2.0
sp = None
for (j, i) in wset:
    x, y = X0 + (i + 0.5) * STEP, Y0 + (j + 0.5) * STEP
    dd = math.hypot(x - tx, y - ty)
    if sp is None or dd < sp[0]:
        sp = (dd, x, y, hz[j][i])
SPAWN = [round(sp[1], 2), round(sp[2], 2), 0.0] if sp else [0.0, 0.0, 0.0]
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
            rects.append([round(X0 + i0 * STEP, 2), round(Y0 + j * STEP, 2), round(X0 + i * STEP, 2), round(Y0 + (j + 1) * STEP, 2)])
        else:
            i += 1
merged = {}
extra = []
for b in rects:
    key = (b[0], b[2])
    r = merged.get(key)
    if r is not None and abs(r[3] - b[1]) < 1e-6:
        r[3] = b[3]
    else:
        if r is not None:
            extra.append(r)
        merged[key] = b
blockers = [list(v) for v in merged.values()] + [list(v) for v in extra]
for b in ([X0 - 4, Y1, X1 + 4, Y1 + 6], [X0 - 4, Y0 - 6, X1 + 4, Y0], [X0 - 4, Y0, X0, Y1], [X1, Y0, X1 + 4, Y1]):
    blockers.append(b)
hmap = [[round(z, 2) if z is not None else 0.0 for z in row] for row in hz]
log("BLOCKERS", len(blockers), "HEIGHTMAP", gw, gh)

# Foundation uses the same raster, without the USDZ/FBX dependencies.
if os.environ.get("BM_FOUNDATION_IMPORT") == "1":
    if not sp:
        raise ValueError("Keine zusammenhängende begehbare Fläche")
    if os.path.realpath(bpy.data.filepath) == os.path.realpath(OUT_BLEND) or os.path.exists(OUT_BLEND):
        raise ValueError("Frischen Ausgabeordner verwenden")
    for reserved in ("char_root", "char_camera"):
        obj = bpy.data.objects.get(reserved)
        if obj:
            obj.name = "source_" + reserved
    root = bpy.data.objects.new("char_root", None)
    sc.collection.objects.link(root)
    cam = bpy.data.objects.new("char_camera", bpy.data.cameras.new("Foundation POV"))
    sc.collection.objects.link(cam)
    cam.parent = root
    cam.location.z = 1.6
    cam.rotation_euler.x = math.pi / 2
    cam.data.lens = 24
    sc.camera = cam
    sc.render.use_compositing = False
    sc.render.use_sequencer = False
    data = dict(name=os.environ.get("BM_MAP_NAME") or os.path.basename(bpy.data.filepath),
                bounds=[X0,X1,Y0,Y1], ground_z=sp[3], spawn=SPAWN, blockers=blockers,
                heightmap=dict(x0=X0,y0=Y0,step=STEP,w=gw,h=gh,z=hmap))
    with open(OUT_JSON, "x", encoding="utf-8") as f:
        json.dump(data, f, allow_nan=False)
    if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND, copy=True, relative_remap=True):
        raise RuntimeError("Export fehlgeschlagen")
    raise SystemExit(0)

# Kartenobjekte als Geometrie-Liste (Name, x, y, Radius, Höhe) — für 'geh zu <Name>', keine Aufgaben
_obj_items = []
_exported = {}
for _o in [ground] + obstacles:
    _b = obj_box(_o)
    if _b is None:
        continue
    _dx, _dy, _dz = _b[1] - _b[0], _b[3] - _b[2], _b[5] - _b[4]
    _r = max(_dx, _dy) / 2.0
    if max(_r, _dz) < 0.08:      # auch kleine Requisiten (z. B. Katze 0,2 m) als Namen aufnehmen
        continue
    _nm = re.sub(r"\.\d+$", "", _o.name)
    _exported[_o] = len(_obj_items)
    _obj_items.append({"id": len(_obj_items), "name": _nm, "x": round((_b[0] + _b[1]) / 2.0, 2), "y": round((_b[2] + _b[3]) / 2.0, 2),
                       "r": round(_r, 2), "h": round(_dz, 2)})
for _obj, _idx in _exported.items():
    _obj_items[_idx]["parent_id"] = _exported.get(_obj.parent)
# Persist IDs in the generated blend. Linked read-only meshes retain a name fallback.
import uuid
_ids = {}
_used = set()
for _mesh in sorted(_exported, key=lambda obj: obj.name_full):
    _uid = str(_mesh.get("bm_uuid") or uuid.uuid5(uuid.NAMESPACE_URL, "blendermind/"+_mesh.name_full))
    if _uid in _used:
        _uid = str(uuid.uuid5(uuid.NAMESPACE_URL, _uid+"/"+_mesh.name_full))
    if _mesh.library is None:
        _mesh["bm_uuid"] = _uid
    _used.add(_uid)
    _ids[_mesh] = _uid
for _mesh, _index in _exported.items():
    _obj_items[_index].update(uuid=_ids[_mesh], parent_uuid=_ids.get(_mesh.parent),
                         z=round(_mesh.matrix_world.translation.z, 3),
                         rotation=[round(a, 4) for a in _mesh.matrix_world.to_quaternion()],
                         size=[round(a, 3) for a in _mesh.dimensions])
_obj_items.sort(key=lambda d: (d["name"].lower(), d["x"], d["y"]))
with open(OUT_OBJEKTE, "w", encoding="utf-8") as f:
    json.dump(_obj_items, f, ensure_ascii=False, separators=(",", ":"))
log("OBJEKTE", len(_obj_items), os.path.getsize(OUT_OBJEKTE), "bytes")

# ---------------------------------------------------------------- 3) Figur, Beobachter, Kameras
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
    if "FINISHED" not in bpy.ops.wm.usd_export(filepath=path, export_materials=True, export_animation=False,
                                export_normals=True, selected_objects_only=True, triangulate_meshes=True):
        raise RuntimeError("Blender export failed: bpy.ops.wm.usd_export")
    for o, p in saved:
        o.parent = p
    bpy.data.objects.remove(exp, do_unlink=True)
    for o in bpy.context.view_layer.objects:
        o.select_set(False)
    log("USDZ", os.path.basename(path), os.path.getsize(path))


# Anzeige: alle Karten-Meshes (Boden + Objekte), ohne Figuren/Beobachter
excl = set(worker_parts) | set(knight_parts) | {worker_holder, knight_holder}
excl |= set(worker_holder.children_recursive) | set(knight_holder.children_recursive)
map_objects = [o for o in sc.objects if o.type == "MESH" and o not in excl]
export_usdz(OUT_ROBOT_USDZ, [worker_holder] + worker_parts + list(worker_holder.children_recursive))
export_usdz(OUT_CITY_USDZ, map_objects)

name = os.environ.get("BM_MAP_NAME") or os.path.basename(os.path.normpath(OUT_DIR))
data = {
    "name": name,
    "bounds": [float(X0), float(X1), float(Y0), float(Y1)],
    "ground_z": round(sp[3], 2) if sp else 0.0,
    "heightmap": {"x0": float(X0), "y0": float(Y0), "step": STEP, "w": gw, "h": gh, "z": hmap},
    "spawn": SPAWN,
    "blockers": blockers,
}
with open(OUT_JSON, "w", encoding="utf-8") as f:
    json.dump(data, f, ensure_ascii=False, separators=(",", ":"))
log("CITY_JSON", name, len(blockers), "blockers", os.path.getsize(OUT_JSON), "bytes")

# --- Live-Ansicht: live.blend mit BEIDEN Figuren sichtbar (KI + Beobachter) in Originalgröße,
#     live_camera (folgt der KI; Script bewegt sie live), Live-Script als Textblock eingebettet.
char_root.location = (SPAWN[0], SPAWN[1], 0.0)
obs_root.location = (SPAWN[0] + 1.6, SPAWN[1] - 0.6, 0.0)
obs_root.hide_render = False
obs_root.hide_viewport = False
for _o in obs_root.children_recursive:
    _o.hide_render = False
    _o.hide_viewport = False

lc_d = bpy.data.cameras.new("live_camera")
lc_d.lens = 35.0
lc_d.clip_start = 0.05
lc_d.clip_end = 400.0
lc = bpy.data.objects.new("live_camera", lc_d)
sc.collection.objects.link(lc)
lc_loc = Vector((SPAWN[0] + 3.2, SPAWN[1] - 4.5, 2.4))
lc.location = lc_loc
lc.rotation_euler = (Vector((SPAWN[0], SPAWN[1], 1.0)) - lc_loc).to_track_quat("-Z", "Y").to_euler()
sc.camera = lc
try:
    _txt = bpy.data.texts.new("blender_live_view.py")
    _txt.from_string(open(os.path.join(ROOT, "world", "blender_live_view.py"), encoding="utf-8").read())
except Exception as _e:  # noqa: BLE001
    log("LIVE_TEXT_ERR", str(_e)[:80])
if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=OUT_LIVE_BLEND):
    raise RuntimeError("Blender export failed: bpy.ops.wm.save_as_mainfile")
log("SAVED_LIVE", OUT_LIVE_BLEND, os.path.getsize(OUT_LIVE_BLEND))

# world.blend: Beobachter wieder verstecken, POV-Kamera aktiv (KI-Sicht)
obs_root.hide_render = True
obs_root.hide_viewport = True
for _o in obs_root.children_recursive:
    _o.hide_render = True
    _o.hide_viewport = True
sc.camera = cam
if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=OUT_BLEND):
    raise RuntimeError("Blender export failed: bpy.ops.wm.save_as_mainfile")
log("SAVED", OUT_BLEND, os.path.getsize(OUT_BLEND), "total_sec", round(time.time() - t0, 1))
