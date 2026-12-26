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
    from agent.object_identity import assign_ids, preference_keys
    assert preference_keys([obj])[obj.name] == obj.name
    assert assign_ids(sc.objects) == 1
    assert assign_ids(sc.objects) == 0
    key = "bm:" + obj["bm_id"]
    obj["bm_drinkable"] = True
    obj["bm_hydration"] = .4
    obj["bm_pickable"] = True
    bpy.ops.wm.save_as_mainfile(filepath=str(Path(root,"world.blend")))
    scene = BlenderScene((160,120))
    profile = Path(root, "profile.json")
    r = Resident(profile)
    r.values["thirst"] = .8
    r.step(scene)
    assert r.values["thirst"]<.45, r.snapshot()
    assert r.interests[key]["count"] == 1
    r.save()
    r.close()
    r = Resident(profile)
    obj.name = "Renamed"
    scene.setup_interactions()
    assert scene.sense()[0]["preference_key"] == key
    r.values["thirst"] = .9
    r.step(scene)
    assert r.interests[key]["count"] == 2
    memory_key = "thirst/" + key
    assert r.outcomes[memory_key]["count"] == 2
    assert r.outcomes[memory_key]["name"] == "Renamed"
    obj["bm_hydration"] = 0.
    r.advance(40, {}, False)
    r.values["thirst"] = .9
    r.step(scene)
    assert r.outcomes[memory_key]["outcome"] == "no_effect"
    assert r.outcomes[memory_key]["relief"] < .2
    obj["bm_hydration"] = .4
    r.close()
    duplicate = obj.copy()
    sc.collection.objects.link(duplicate)
    duplicate.location.y = -4
    scene.setup_interactions()
    assert scene.sense()[0]["preference_key"] is None
    other = Resident()
    other.values["thirst"] = .9
    other.step(scene)
    assert not other.interests and not other.outcomes
    assert assign_ids(sc.objects) == 2
    assert obj["bm_id"] != duplicate["bm_id"]
    assert key not in preference_keys(sc.objects).values()
    scene.setup_interactions()
    obj.location.y = 4
    other = Resident()
    other.values["thirst"] = .9
    other.step(scene)
    assert other.focus == obj.name
    obj.location.y = -3
    assert not scene.sense()
    from unittest.mock import patch
    with patch("agent.autonomy.pick_goal", return_value=None), patch(
            "agent.autonomy.frontier", return_value=None):
        other.step(scene)
    assert other.focus is None and other.target is None
    assert not other.visible
    obj.location.y = 1
    scene.state.x = scene.state.y = scene.state.yaw = 0
    assert scene.carry(False) and obj.hide_render
    assert scene.carry(True) and not obj.hide_render
    assert not scene.held
    print("RESIDENT_OBJECTS_OK")
