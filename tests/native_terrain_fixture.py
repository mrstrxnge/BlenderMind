"""Disposable geometry and scaled Live fixture. No input assets."""
import bpy
import json
from pathlib import Path
import sys
import time

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from unittest.mock import patch
from agent import native_map as maps, native_actor, native_terrain

out = Path(sys.argv[-1])
assert not out.exists()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def plane(size, x, y, z):
    bpy.ops.mesh.primitive_plane_add(size=size, location=(x,y,z))
    return bpy.context.object


def reject(message):
    try:
        maps.project(scene,"test")
    except ValueError as exc:
        assert message in str(exc), exc
        return
    raise AssertionError("Invalid map accepted")


base = plane(220,0,0,0)
reject("zu groß")
base.scale = (1/22,1/22,1)
# A 2nd surface above the ground must not relocate the avatar.
deck = plane(3,0,0,3)
with patch.object(native_terrain, "MAX_FLOOR_VISITS", 100):
    reject("Bodenbudget bei")
city = maps.project(scene,"stacked")
assert not maps.valid_pose(city, (0,0,0))
assert maps.valid_pose(city, (-3,0,0))
bpy.data.objects.remove(deck,do_unlink=True)
# Vertical wall thinner than the sampling distance, placed between samples.
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,.11,.7))
wall = bpy.context.object
wall.scale = (2,.01,1.4)
wall.name = "ThinWall"
assert not maps.valid_pose(maps.project(scene,"thin"), (0,.11,0))
# Use small injected bounds to exercise cumulative limits and diagnostics
# without allocating another high-poly map. Both objects fit individually.
with patch.object(native_terrain, "MAX_POINTS", 10):
    reject("12/10 Punkte, 14/2000000 Dreiecke")
with patch.object(native_terrain, "MAX_TRIANGLES", 13):
    reject("14/13 Dreiecke")
with patch.object(native_terrain, "MAX_COVERAGE", 1):
    reject("Hindernisbudget bei ThinWall")
assert not maps.valid_pose(maps.project(scene,"retry"), (0,.11,0))
wall.hide_viewport = True
assert maps.valid_pose(maps.project(scene,"hidden"), (0,.11,0))
bpy.data.objects.remove(wall,do_unlink=True)
base.location = (-6,0,0)
other = plane(10,6,0,0)
gap = maps.project(scene,"gap")
assert not maps.valid_pose(gap, (0,0,0))
assert maps.valid_pose(gap, (-3,0,0))
bpy.data.objects.remove(other,do_unlink=True)
base.rotation_euler.x = 1.
reject("Bodenfläche")
bpy.data.objects.remove(base,do_unlink=True)

# One Blender unit equals one centimetre. The ground stays 200 x 200 m in XY.
scene.unit_settings.system = "METRIC"
scene.unit_settings.scale_length = .01
base = plane(20000, -1000, -1000, -6000)
for v in base.data.vertices:
    v.co.z = v.co.y*.1
base.data.update()
marker = bpy.data.objects.new("BM_Spawn", None)
scene.collection.objects.link(marker)
marker.location = (-1000,-1000,-5500)
reject("Fußhöhe")
marker.location.z = -6000
start = time.monotonic()
city = maps.project(scene,"large")
elapsed = time.monotonic()-start
assert city["raster"] == dict(width=400,height=400,step=.5), city["raster"]
assert city["bounds"] == [-110,90,-110,90]
assert maps.valid_pose(city, city["spawn"])
assert abs(maps.ground(city,-10,-9.52)+59.952) < .001
assert len(json.dumps(city)) < 2_000_000
print("TERRAIN_METRICS", round(elapsed,3), len(city["blockers"]), len(json.dumps(city)))
actor = native_actor.Actor(scene)
actor.show(dict(x=-10,y=-10,yaw=0),-60,city["scale"])
assert tuple(actor.instance.location) == (-1000,-1000,-6000)
assert actor.instance.scale.x == 100
actor.close()
assert "FINISHED" in bpy.ops.wm.save_as_mainfile(filepath=str(out))
print("TERRAIN_OK")
