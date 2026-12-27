"""Create only a new synthetic Blender input for native runtime tests."""
import sys
from pathlib import Path
import bpy

out = Path(sys.argv[-1])
assert not out.exists()
bpy.ops.wm.read_factory_settings(use_empty=True)
scene = bpy.context.scene
bpy.ops.mesh.primitive_plane_add(size=14)
bpy.context.object.name = "Floor"
bpy.ops.mesh.primitive_cube_add(size=1, location=(0,3,.5))
wall = bpy.context.object
wall.name = "Wall"
wall.scale = (3,.4,1)
wall.modifiers.new('Bevel','BEVEL').width = .05
mat = bpy.data.materials.new("Brick")
mat.diffuse_color = (.75,.1,.05,1)
wall.data.materials.append(mat)
bpy.ops.mesh.primitive_cube_add(size=1,location=(0,0,.5))
hidden = bpy.context.object
hidden.name = "Hidden"
hidden.hide_viewport = hidden.hide_render = True
bpy.ops.object.light_add(type="AREA", location=(0,1,5))
bpy.context.object.data.energy = 700
assert 'FINISHED' in bpy.ops.wm.save_as_mainfile(filepath=str(out))
