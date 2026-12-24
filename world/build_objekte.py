"""Exportiert die Karten-Objekte (Name, Position, Radius, Höhe) als objekte.json — reine Geometrie,
keine Aufgaben. Wird für 'geh zu <Name>' gebraucht (Kommando-Parser löst Namen auf).

  blender -b world/world.blend --python-exit-code 1 -P world/build_objekte.py -- world/objekte.json
"""
import json
import os
import re
import sys

import bpy
from mathutils import Vector

argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
OUT = argv[0] if argv else os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "world", "objekte.json")

sc = bpy.context.scene
figure_roots = {o for o in sc.objects if o.name in ("char_root", "observer_root", "char_model", "observer_model")}
excl = set(figure_roots)
for r in list(figure_roots):
    excl |= set(r.children_recursive)
for o in sc.objects:
    if o.name.startswith("holder_") or o.name.startswith("char_") or o.name.startswith("observer_"):
        excl.add(o)
        excl |= set(o.children_recursive)

items = []
exported = {}
for o in sc.objects:
    if o.type != "MESH" or o in excl:
        continue
    if any(m is not None and m.name == "m_observer" for m in o.data.materials):
        continue
    xs, ys, zs = [], [], []
    for c in o.bound_box:
        w = o.matrix_world @ Vector(c)
        xs.append(w.x); ys.append(w.y); zs.append(w.z)
    if not xs:
        continue
    dx, dy, dz = max(xs) - min(xs), max(ys) - min(ys), max(zs) - min(zs)
    r = max(dx, dy) / 2.0
    if max(r, dz) < 0.25:            # Kleinkram weglassen
        continue
    name = re.sub(r"\.\d+$", "", o.name)
    exported[o] = len(items)
    items.append({"id": len(items), "name": name, "x": round((min(xs) + max(xs)) / 2.0, 2), "y": round((min(ys) + max(ys)) / 2.0, 2),
                  "r": round(r, 2), "h": round(dz, 2)})
for obj, index in exported.items():
    items[index]["parent_id"] = exported.get(obj.parent)
# Persist IDs in the generated blend. Linked read-only meshes retain a name fallback.
import uuid
_ids = {}
_used = set()
for _mesh in sorted(exported, key=lambda obj: obj.name_full):
    _uid = str(_mesh.get("bm_uuid") or uuid.uuid5(uuid.NAMESPACE_URL, "blendermind/"+_mesh.name_full))
    if _uid in _used:
        _uid = str(uuid.uuid5(uuid.NAMESPACE_URL, _uid+"/"+_mesh.name_full))
    if _mesh.library is None:
        _mesh["bm_uuid"] = _uid
    _used.add(_uid)
    _ids[_mesh] = _uid
for _mesh, _index in exported.items():
    items[_index].update(uuid=_ids[_mesh], parent_uuid=_ids.get(_mesh.parent),
                         z=round(_mesh.matrix_world.translation.z, 3),
                         rotation=[round(a, 4) for a in _mesh.matrix_world.to_quaternion()],
                         size=[round(a, 3) for a in _mesh.dimensions])
items.sort(key=lambda d: (d["name"].lower(), d["x"], d["y"]))
os.makedirs(os.path.dirname(os.path.abspath(OUT)), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(items, f, ensure_ascii=False, separators=(",", ":"))
print("OBJ objekte.json", OUT, len(items), "objects", os.path.getsize(OUT), "bytes")
