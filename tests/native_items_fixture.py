"""Disposable native prop scene. Never reads existing project data."""
from pathlib import Path
import sys
import time
import bpy
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import native_items as I, native_map as M

target = Path(sys.argv[-1])
assert not target.exists()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.mesh.primitive_plane_add(size=10)
floor = bpy.context.object
bpy.ops.mesh.primitive_cube_add(size=.14, location=(0,.9,.07))
box = bpy.context.object
box.name = "Testbox"
mat = bpy.data.materials.new("Orange")
# Newer Blender builds may create node materials by default. Viewport
# diffuse_color alone leaves the shader grey when nodes are already active.
if not mat.use_nodes:
    mat.use_nodes = True
mat.diffuse_color = (1,.25,0,1)
shader = next(n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
shader.inputs["Base Color"].default_value = mat.diffuse_color
box.data.materials.append(mat)
bpy.ops.object.light_add(type="AREA",location=(0,0,4))
bpy.context.object.data.energy = 600
pose = [0.,0.,0.]
frame = dict(revision="test",token="1",pose=pose)
def rejected(f,*args):
    try:
        f(*args)
    except (ValueError, RuntimeError):
        return
    raise AssertionError("Expected rejection")
def setup(saved=None):
    city = M.project(scene,"test")
    items = I.Items(scene,city,pose,saved)
    items.activate(pose)
    return items
def act(items):
    items.capture(frame)
    return items.interact(frame,time.monotonic()+2)

assert act(setup()) == "none"
rejected(I.toggle, floor, scene)
box.modifiers.new("Bevel","BEVEL")
rejected(I.toggle, box, scene)
box.modifiers.clear()
from agent import native_view
from types import SimpleNamespace
native_view._session=SimpleNamespace(scene=scene,worker=None)
for cls in (native_view.BM_OT_Movable,native_view.BM_PT_Items):
    bpy.utils.register_class(cls)
bpy.context.view_layer.objects.active=box
box.select_set(True)
assert "FINISHED" in bpy.ops.object.bm_movable()
native_view._session=None
key = box[I.KEY]
dup = box.copy()
scene.collection.objects.link(dup)
rejected(I.tagged,scene)
bpy.data.objects.remove(dup,do_unlink=True)
box[I.KEY]="bad"
rejected(I.tagged,scene)
box[I.KEY]=key
box.name="Renamed"
assert I.tagged(scene)[key]==box
assert "FINISHED" in bpy.ops.wm.save_as_mainfile(filepath=str(target),copy=True)
items = setup()
assert not M.valid_pose(items.city,(0,.9,0))
items.capture(frame)
assert items.interact(frame,time.monotonic()-1)=="none"
items.capture(frame)
assert items.interact(dict(frame,token="old"), time.monotonic()+1)=="none"
items.capture(frame)
assert items.interact(dict(frame,revision="old"), time.monotonic()+1)=="none"
items.capture(frame)
items.sample=(frame,time.monotonic()-60,key)
assert items.interact(frame,time.monotonic()+1)=="none"
assert act(items)=="up"
assert items.interact(frame,time.monotonic()+1)=="none"
import json
carried = json.loads(json.dumps(items.city["item_state"]))
I.restore()
items=setup(carried)
assert items.status == ""
assert items.held == key and M.valid_pose(items.city,(0,.9,0))
assert abs(box.location.y-.51)<.001 and abs(box.location.z-.57)<.001
rejected(M.save_version,target,True)
pose[1]=.3
items.follow(pose)
bpy.context.view_layer.update()
assert abs(box.location.y-.81)<.001
assert act(items)=="down"
assert not M.valid_pose(items.city,(0,1.2,0))
assert abs(box.location.y-1.2)<.001
saved=json.loads(json.dumps(items.city["item_state"]))
I.restore()
assert abs(box.location.y-.9)<.001
items=setup(saved)
assert abs(box.location.y-1.2)<.001
I.restore()
saved["locations"][key]=[100,100]
rejected(setup,saved)
version=M.save_version(target,True)
scene=M.load(version)
box=scene.objects["Renamed"]
assert box[I.KEY]==key and abs(box.location.y-.9)<.001
pose[1]=0
bpy.ops.mesh.primitive_cube_add(size=.1,location=(0,.42,.45))
wall=bpy.context.object
wall.scale=(6,1,9)
items=setup()
assert act(items)=="none"
I.restore()
# Test a blocked drop with the prop still visibly carried.
wall.location.y=1.45
wall.scale.y=1
items=setup()
assert act(items)=="up"
pose[1]=.51
items.follow(pose)
bpy.context.view_layer.update()
assert act(items)=="none" and items.held == key
I.restore()
pose[1]=0.
wall.location.x=2
items=setup()
pose[1]=-2
assert act(items)=="none"
I.restore()
print("ITEMS_OK")
