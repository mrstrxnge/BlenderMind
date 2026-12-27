"""Exportiert eine Karten-Quelldatei (.blend) schnell als city.usdz für BlenderMind (ohne Physik-Raycast).
Macht Low-Poly (flach + Planar-Dissolve 6° + Decimate 0,15, mit BM_LOWPOLY=0 abschaltbar) und übernimmt
Vertex-Farben als Materialfarbe (SceneKit rendert COLOR_0 nicht).

  blender -b maps/<Name>/source.blend --python-exit-code 1 -P world/export_pack_usdz.py -- <out/city.usdz>
"""
import math
import os
import sys

import bpy

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0]
LOWPOLY = os.environ.get("BM_LOWPOLY", "1") != "0"
LOWPOLY_RATIO = 0.15

obs_excl = set()
for r in bpy.context.scene.objects:
    if r.name in ("char_root", "observer_root", "char_model", "observer_model") or r.name.startswith(("holder_", "char_", "observer_")):
        obs_excl.add(r)
        obs_excl |= set(r.children_recursive)
meshes = [o for o in bpy.context.scene.objects if o.type == "MESH" and o not in obs_excl]
# ALLE Kartenobjekte (auch Empty-Gruppen wie "Low courtyard cottage"), damit Eltern-Transforms erhalten bleiben!
objs = [o for o in bpy.context.scene.objects if o.type in ("MESH", "EMPTY", "CURVE", "SURFACE") and o not in obs_excl]

# --- Low-Poly
if LOWPOLY:
    for o in meshes:
        me = o.data
        try:
            me.polygons.foreach_set("use_smooth", [False] * len(me.polygons))
        except Exception:  # noqa: BLE001
            pass
        try:
            a = me.attributes.get("custom_normal")
            if a is not None:
                me.attributes.remove(a)
        except Exception:  # noqa: BLE001
            pass
        me.update()
        if len(me.polygons) > 2:
            m1 = o.modifiers.new("lp_dissolve", "DECIMATE")
            m1.decimate_type = "DISSOLVE"
            m1.angle_limit = math.radians(6.0)
            m2 = o.modifiers.new("lp_collapse", "DECIMATE")
            m2.decimate_type = "COLLAPSE"
            m2.ratio = LOWPOLY_RATIO
            m2.use_collapse_triangulate = True
    print("EPU lowpoly", len(meshes), "meshes")

# --- Vertex-Farben → Material-Base-Color (Mittelwert), damit SceneKit die Farben zeigt
acc = {}
for o in meshes:
    me = o.data
    if not me.color_attributes:
        continue
    ca = me.color_attributes[0]
    n = len(ca.data)
    if n == 0:
        continue
    sr = sg = sb = 0.0
    step = max(1, n // 4000)
    cnt = 0
    for i in range(0, n, step):
        c = ca.data[i].color
        sr += c[0]; sg += c[1]; sb += c[2]; cnt += 1
    if cnt == 0:
        continue
    r, g, b = sr / cnt, sg / cnt, sb / cnt
    for m in me.materials:
        if m is None:
            continue
        a = acc.setdefault(m, [0.0, 0.0, 0.0, 0.0])
        a[0] += r; a[1] += g; a[2] += b; a[3] += 1.0
fixed = 0
for m, (r, g, b, n) in acc.items():
    if not m.use_nodes or n <= 0:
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
print("EPU vcol materials", fixed, "of", len(acc))

# --- USDZ exportieren (Y-up wie in den anderen Buildern)
roots = [o for o in objs if o.parent is None or o.parent not in objs]
exp = bpy.data.objects.new("exp_root", None)
bpy.context.scene.collection.objects.link(exp)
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
bpy.context.view_layer.objects.active = meshes[0]
if "FINISHED" not in bpy.ops.wm.usd_export(filepath=OUT, export_materials=True, export_animation=False,
                            export_normals=True, selected_objects_only=True, triangulate_meshes=True):
    raise RuntimeError("Blender export failed: bpy.ops.wm.usd_export")
print("EPU USDZ", OUT, os.path.getsize(OUT))
