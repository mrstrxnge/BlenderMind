"""Isolated Blender process with tests/native_fixture.py as the only map."""
from pathlib import Path
import sys
from types import SimpleNamespace
from unittest.mock import patch

import bpy
from mathutils import Vector

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import lila_model, native, native_actor, native_map, native_view


def groups():
    return bpy.data.objects, bpy.data.collections, bpy.data.meshes, bpy.data.materials


def inventory():
    return {item.as_pointer() for group in groups() for item in group}


def names():
    return [sorted(group.keys()) for group in groups()]


def expect_blocked(fn, *args):
    try:
        fn(*args)
    except RuntimeError:
        return
    raise AssertionError("Runtime geometry escaped the observer view")


def pixels(path):
    image = bpy.data.images.load(str(path), check_existing=False)
    try:
        return image.pixels[:]
    finally:
        bpy.data.images.remove(image)


args = native.options(sys.argv[sys.argv.index('--')+1:])
s = native.Session(args)
scene = s.scene
# Coincidences with runtime names must preserve the user's actual IDs and values.
user = bpy.data.collections.new("Lila")
scene.collection.children.link(user)
for name in ("lila_root", "BlenderMind Runtime"):
    user.objects.link(bpy.data.objects.new(name, None))
wall = scene.objects["Wall"]
wall.data.name = "lila_body"
wall.active_material.name = "LilaBody"
wall.active_material.diffuse_color = (0, 1, 0, 1)
material = wall.active_material
before = inventory()
assert native_map.EYE_HEIGHT == lila_model.EYE_HEIGHT
s.city = native_map.project(scene, "v1")
original_hits = native_map.sight(scene, (0,0,0), 0)
assert len(original_hits) == 1 and original_hits[0]['distance'] > 2.7
pose = dict(x=0., y=0., yaw=180.)
actor = native_actor.Actor(scene)
assert not actor.warning, actor.warning
actor.show(pose, 0)
bpy.context.view_layer.update()
collection = actor.instance.instance_collection
assert collection != user and len(collection.objects) == 31
assert sum(len(o.data.loop_triangles) for o in collection.objects if o.type == 'MESH') == 1728
assert scene.ray_cast(bpy.context.evaluated_depsgraph_get(), (0,-3,.5), (0,1,0), distance=3)[0]
expect_blocked(native_map.sight, scene, (0,0,0), 0)
expect_blocked(native_map.project, scene, "v2")
expect_blocked(native_map.save_version, args.map, True)
expect_blocked(native.background_frame, s, (0,0,0), args.root/"leak.png")

# Actual observer render from outside, then the same view with the instance detached.
cam = bpy.data.cameras.new("Test")
camera = bpy.data.objects.new("Test", cam)
scene.collection.objects.link(camera)
camera.location = (0,-3,1.0)
camera.rotation_euler = (Vector((0,0,.55))-camera.location).to_track_quat('-Z','Y').to_euler()
scene.camera = camera
scene.render.resolution_x, scene.render.resolution_y = 192, 144
scene.render.resolution_percentage = 100
if hasattr(scene, "eevee") and hasattr(scene.eevee, "taa_render_samples"):
    scene.eevee.taa_render_samples = 1


def observer(name):
    path = args.root / name
    scene.render.filepath = str(path)
    assert 'FINISHED' in bpy.ops.render.render(write_still=True)
    return pixels(path)


seen = observer("observer.png")
s.request = dict(token="eye")
player = SimpleNamespace(actor=actor,debug=True,geometry=True,rendering=True)
# A nested POST_PIXEL callback inside GPUOffScreen must not draw even one HUD primitive.
native_view._session = s
with patch.object(native_view,"label") as label, patch.object(native_view,"debug_view") as debug:
    native_view.BM_OT_Play.draw_hud(player)
    label.assert_not_called()
    debug.assert_not_called()
native_view._session = None
rays = []
assert native_view.BM_OT_Play.request_frame(player,s,(0,0,0),args.root/"eye.png") is False
assert not actor.linked
expect_blocked(native_map.save_version, args.map, True)
assert native_map.sight(scene,(0,0,0),0,rays=rays) == original_hits and 0 < len(rays) <= 15
empty = observer("empty.png")
changed = sum(abs(a-b) > .02 for a,b in zip(seen,empty))
assert changed > 500, changed
print("OBSERVER_CHANGED_CHANNELS", changed)
scene.camera = None
bpy.data.objects.remove(camera, do_unlink=True)
bpy.data.cameras.remove(cam)
native.background_frame(s,(0,0,0),args.root/"eye.png")
actor.show(dict(x=1.,y=2.,yaw=90.,body=dict(lean=.03,sway=.01)),.25)
bpy.context.view_layer.update()
assert tuple(actor.instance.location) == (1.,2.,.25)
assert (actor.instance.matrix_world.to_3x3() @ Vector((0,1,0))).x > .99
actor.close()
actor.close()
assert inventory() == before and wall.active_material == material
assert tuple(material.diffuse_color) == (0,1,0,1)
native.background_frame(s,(0,0,0),args.root/"reference.png")
assert pixels(args.root/"eye.png") == pixels(args.root/"reference.png")
assert native_map.project(scene,"v1") == s.city

# Fail after allocation. Fallback may not leave partial IDs behind.
with patch.object(lila_model.Builder, "make_ellipsoid", side_effect=RuntimeError("synthetic")):
    fallback = native_actor.Actor(scene)
    assert fallback.warning and fallback.instance is None and inventory() == before
    fallback.close()

expected = names()
version = native_map.save_version(args.map, True)
assert inventory() == before and not bpy.data.filepath
scene = native_map.load(version)
assert names() == expected, (names(), expected)
assert scene.objects['Wall'].active_material.name == "LilaBody"
assert tuple(scene.objects['Wall'].active_material.diffuse_color) == (0,1,0,1)
print("ACTOR_OK")
