"""blender -b --factory-startup --python-exit-code 1 -P tests/resident_objects_blender.py"""
import sys
from pathlib import Path
import tempfile
import json
import os
import bpy
import math

sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
with tempfile.TemporaryDirectory() as root:
    os.environ["BM_WORLD_DIR"] = root
    Path(root,"city.json").write_text(json.dumps(dict(bounds=[-6,6,-6,6],spawn=[0,0,0],blockers=[])))
    from agent.foundation import BlenderScene
    from agent.resident import Resident
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    char = bpy.data.objects.new("char_root",None)
    sc.collection.objects.link(char)
    bpy.ops.object.camera_add(location=(0,0,1.6),rotation=(math.pi/2,0,0))
    camera = bpy.context.object
    camera.name = "char_camera"
    camera.parent = char
    bpy.ops.mesh.primitive_cube_add(size=.25,location=(0,1,1.6))
    obj = bpy.context.object
    obj["bm_drinkable"] = True
    obj["bm_hydration"] = .4
    obj["bm_pickable"] = True
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(root,"world.blend")))
    scene = BlenderScene((160,120))
    r = Resident()
    r.values["thirst"] = .8
    r.step(scene)
    assert r.values["thirst"]<.45, r.snapshot()
    assert scene.carry(False) and obj.hide_render
    assert scene.carry(True) and not obj.hide_render
    assert not scene.held
    print("RESIDENT_OBJECTS_OK")
