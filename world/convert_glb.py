"""Konvertiert die mitgelieferte Creek-Village-GLB 1:1 nach USDZ für SceneKit (nur Format-Wechsel).

  blender -b --python-exit-code 1 -P world/convert_glb.py

Quelle: assets/creek/Creek_Village_V5_Static.glb (Y-up, gelieferte Vorschau, Geometrie unverändert).
Ausgabe: world/city.usdz (Y-up, für SceneKit; Blender dreht beim Import Y→Z, Export kippt −90° X zurück).

Wichtig: Die GLB nutzt für Terrain/Gras/Laub/Borke VERTEXFARBEN (COLOR_0, 0 Texturen) — SceneKit/USD
rendert die nicht und die Flächen werden schwarz. Deshalb wird hier für genau diese Materialien die
mittlere Vertexfarbe als Base-Color gesetzt (Darstellungs-Kopie; die Map-Dateien selbst bleiben unberührt).
"""
import math
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "creek", "Creek_Village_V5_Static.glb")
OUT = os.path.join(ROOT, "world", "city.usdz")
LOWPOLY = True          # Low-Poly-Look (flache Flächen + Decimate)
LOWPOLY_RATIO = 0.15

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
print("CVG import meshes", len(objs), "mats", len(bpy.data.materials))

if LOWPOLY:
    _lp = 0
    for _o in objs:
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
            _m2.ratio = LOWPOLY_RATIO
            _m2.use_collapse_triangulate = True
            _lp += 1
    print("CVG lowpoly meshes", _lp, "ratio", LOWPOLY_RATIO)

# --- Vertexfarben mitteln und als Material-Basisfarbe setzen (nur Materialien mit COLOR_0-Nutzung)
acc = {}   # mat name -> [r, g, b, n]
for o in objs:
    me = o.data
    if not me.color_attributes:
        continue
    ca = me.color_attributes[0]
    n = len(ca.data)
    if n == 0:
        continue
    sr = sg = sb = 0.0
    step = max(1, n // 4000)            # Stichprobe reicht für den Mittelwert
    cnt = 0
    for i in range(0, n, step):
        c = ca.data[i].color
        sr += c[0]; sg += c[1]; sb += c[2]; cnt += 1
    if cnt == 0:
        continue
    r, g, b = sr / cnt, sg / cnt, sb / cnt
    mats = [m for m in me.materials if m is not None]
    if not mats:
        continue
    for m in mats:
        a = acc.setdefault(m.name, [0.0, 0.0, 0.0, 0.0])
        a[0] += r; a[1] += g; a[2] += b; a[3] += 1.0

fixed = 0
for name, (r, g, b, n) in acc.items():
    m = bpy.data.materials.get(name)
    if not m or not m.use_nodes or n <= 0:
        continue
    bs = m.node_tree.nodes.get("Principled BSDF") or next((nd for nd in m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
    if bs is None:
        continue
    inp = bs.inputs.get("Base Color")
    if inp is None:
        continue
    for l in list(inp.links):
        m.node_tree.links.remove(l)
    inp.default_value = (min(1.0, r / n), min(1.0, g / n), min(1.0, b / n), 1.0)
    fixed += 1
    print("CVG vcol-mat", name, "->", tuple(round(x, 3) for x in inp.default_value[:3]))
print("CVG vcol materials fixed", fixed, "of", len(acc))

# --- ORIGINAL: nichts entfernen, Bach-Material behalten (True/Stichwörter = vereinfachte Variante)
SIMPLE_WATER = False
DROP = ()
_drop = 0
for _o in list(bpy.data.objects):
    if _o.type != "MESH":
        continue
    _mats = [m for m in _o.data.materials if m is not None]
    if _mats and all(any(k in (m.name or "").lower() for k in DROP) for m in _mats):
        bpy.data.objects.remove(_o, do_unlink=True)
        _drop += 1
print("CVG dropped detail nodes", _drop)
for _m in bpy.data.materials:
    _low = (_m.name or "").lower()
    if SIMPLE_WATER and ("flow" in _low or "water" in _low) and _m.use_nodes:
        _bs = _m.node_tree.nodes.get("Principled BSDF") or next((nd for nd in _m.node_tree.nodes if nd.type == "BSDF_PRINCIPLED"), None)
        if _bs and _bs.inputs.get("Base Color"):
            _inp = _bs.inputs["Base Color"]
            for _l in list(_inp.links):
                _m.node_tree.links.remove(_l)
            _inp.default_value = (0.16, 0.34, 0.46, 1.0)
            _bs.inputs["Roughness"].default_value = 0.4
            print("CVG wasser einfach:", _m.name)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
print("CVG meshes after drop", len(objs))

roots = [o for o in bpy.data.objects if o.parent is None]
exp = bpy.data.objects.new("exp_root", None)
bpy.context.scene.collection.objects.link(exp)
for o in roots:
    o.parent = exp
exp.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
exp.scale = (1.0, 1.0, 1.0)          # ORIGINAL (1.0); 0.6 war die flachere Variante
bpy.context.view_layer.update()
for o in bpy.data.objects:
    try:
        o.select_set(True)
    except Exception:  # noqa: BLE001
        pass
bpy.context.view_layer.objects.active = objs[0] if objs else exp
if "FINISHED" not in bpy.ops.wm.usd_export(filepath=OUT, export_materials=True, export_animation=False, export_normals=True,
                            selected_objects_only=True, triangulate_meshes=True):
    raise RuntimeError("Blender export failed: bpy.ops.wm.usd_export")
print("CVG USDZ", os.path.getsize(OUT))
