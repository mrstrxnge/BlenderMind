"""Create a synthetic dense floor without linked data or downloaded assets."""
from pathlib import Path
import sys
import bpy

out = Path(sys.argv[-1])
assert not out.exists()
bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.ops.mesh.primitive_grid_add(x_subdivisions=768, y_subdivisions=768, size=8)
grid = bpy.context.object
grid.name = "DenseFloor"
points = len(grid.data.vertices)
triangles = len(grid.data.loop_triangles)
assert points > 500_000 and triangles > 1_000_000
print("DENSE_COUNTS", points, triangles)
assert "FINISHED" in bpy.ops.wm.save_as_mainfile(filepath=str(out), copy=True)
