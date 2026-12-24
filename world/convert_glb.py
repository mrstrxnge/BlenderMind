"""Konvertiert die mitgelieferte Creek-Village-GLB 1:1 nach USDZ für SceneKit (nur Format-Wechsel).

  blender -b --python-exit-code 1 -P world/convert_glb.py

Quelle: assets/creek/Creek_Village_V5_Static.glb (Y-up, gelieferte Vorschau, Geometrie unverändert).
Ausgabe: world/city.usdz (Y-up, für SceneKit; Blender dreht beim Import Y→Z, Export kippt −90° X zurück).
"""
import math
import os

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "assets", "creek", "Creek_Village_V5_Static.glb")
OUT = os.path.join(ROOT, "world", "city.usdz")

bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.import_scene.gltf(filepath=SRC)
objs = [o for o in bpy.data.objects if o.type == "MESH"]
print("CVG import meshes", len(objs), "mats", len(bpy.data.materials))

roots = [o for o in bpy.data.objects if o.parent is None]
exp = bpy.data.objects.new("exp_root", None)
bpy.context.scene.collection.objects.link(exp)
for o in roots:
    o.parent = exp
exp.rotation_euler = (math.radians(-90.0), 0.0, 0.0)
bpy.context.view_layer.update()
for o in bpy.data.objects:
    try:
        o.select_set(True)
    except Exception:  # noqa: BLE001
        pass
bpy.context.view_layer.objects.active = objs[0] if objs else exp
res = bpy.ops.wm.usd_export(filepath=OUT, export_materials=True, export_animation=False, export_normals=True,
                            selected_objects_only=True, triangulate_meshes=True)
print("CVG USDZ", res, os.path.getsize(OUT))
