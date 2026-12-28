"""Relative texture and linked collection next to a temporary native map."""
import hashlib
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent import native_map as maps, native_view

root = Path(sys.argv[-1])
source, lib, texture = root/"linked.blend", root/"external.blend", root/"color.png"
assert all(not p.exists() for p in (source,lib,texture))
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_cube_add(size=1)
cube = bpy.context.object
col = bpy.data.collections.new("Linked")
col.objects.link(cube)
bpy.data.libraries.write(str(lib), {col})
bpy.ops.wm.read_factory_settings(use_empty=True)
with bpy.data.libraries.load(str(lib),link=True) as (src, dst):
    dst.collections = ["Linked"]
instance = bpy.data.objects.new("Instance",None)
instance.instance_type = 'COLLECTION'
instance.instance_collection = dst.collections[0]
bpy.context.scene.collection.objects.link(instance)
instance.location = (-3,2,.5)
instance.scale = (2,1,1)
bpy.ops.mesh.primitive_plane_add(size=12)
mat = bpy.data.materials.new("FloorShader")
mat.use_nodes = True
texture.write_bytes(native_view.png(2,2,bytes([150,120,90,255])*4))
image = bpy.data.images.load(str(texture))
node = mat.node_tree.nodes.new('ShaderNodeTexImage')
node.image = image
mat.node_tree.links.new(node.outputs['Color'],mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
bpy.context.object.data.materials.append(mat)
image.filepath = "//color.png"
bpy.data.libraries[0].filepath = "//external.blend"
assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(source),relative_remap=False)


def hashes():
    return [hashlib.sha256(p.read_bytes()).digest() for p in (source,lib,texture)]


original = hashes()
scene = maps.load(source)
maps.resources(source)
city = maps.project(scene,"assets")
assert maps.valid_pose(city,(0,0,0))
assert not maps.valid_pose(city,(-3.7,2,0))
assert maps.valid_pose(city,(-1,2,0))
assert Path(bpy.data.images['color.png'].filepath) == texture
version = maps.save_version(source, True)
scene = maps.load(version)
maps.resources(version)
assert scene.objects["Instance"].instance_collection.library
assert not maps.valid_pose(maps.project(scene,"again"),(-3.7,2,0))
assert bpy.data.images['color.png'].size[:] == (2,2)
for resource in (texture,lib):
    hidden = root/"temporarily-missing"
    resource.rename(hidden)
    try:
        try:
            maps.save_version(version,True)
        except ValueError as exc:
            assert resource.name in str(exc), exc
        else:
            raise AssertionError("Broken reference published")
    finally:
        hidden.rename(resource)
assert hashes() == original
print("RESOURCES_OK")
