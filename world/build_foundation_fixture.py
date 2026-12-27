"""Generate a small original map for Foundation tests; never overwrite a map."""
import json
from pathlib import Path
import sys
import math
import bpy

if "--" not in sys.argv or len(sys.argv[sys.argv.index("--") + 1:]) != 1:
    raise SystemExit("blender -b -P world/build_foundation_fixture.py -- NEW_OUTPUT_DIRECTORY")
out = Path(sys.argv[-1]).resolve()
out.mkdir(parents=True, exist_ok=False)
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene


def cube(name, location, size, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    obj = bpy.context.object
    obj.name, obj.dimensions = name, size
    mat = bpy.data.materials.new(name + "_material")
    mat.diffuse_color = (*color, 1)
    obj.data.materials.append(mat)
    return obj


cube("Ground", (0, 0, -.1), (12, 12, .2), (.33, .45, .29))
cube("Blue wall", (0, 2.5, 1), (2, .5, 2), (.16, .37, .68))
cube("Amber pillar", (2.5, 1.5, .8), (.7, .7, 1.6), (.9, .55, .15))
root = bpy.data.objects.new("char_root", None)
scene.collection.objects.link(root)
camera_data = bpy.data.cameras.new("char_camera")
camera = bpy.data.objects.new("char_camera", camera_data)
scene.collection.objects.link(camera)
camera.parent = root
camera.location.z = 1.6
camera.rotation_euler.x = math.radians(90)
camera_data.lens = 24
scene.camera = camera
light = bpy.data.lights.new("Sun", "SUN")
light.energy = 3
sun = bpy.data.objects.new("Sun", light)
scene.collection.objects.link(sun)
sun.rotation_euler = (math.radians(30), math.radians(-25), 0)
scene.world = bpy.data.worlds.new("Sky")
scene.world.color = (.4, .4, .4)

# City coordinates match the boxes exactly.
city = {"name": "Foundation Test Yard", "bounds": [-6, 6, -6, 6],
        "spawn": [0, 0, 0], "ground_z": 0,
        "blockers": [[-1, 2.25, 1, 2.75], [2.15, 1.15, 2.85, 1.85]]}
(out / "city.json").write_text(json.dumps(city), encoding="utf-8")
if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(out / "world.blend")):
    raise RuntimeError("Blender export failed: bpy.ops.wm.save_as_mainfile")
