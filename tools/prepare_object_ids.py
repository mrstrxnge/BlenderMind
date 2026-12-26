"""blender -b source.blend -P tools/prepare_object_ids.py -- copy.blend"""
from pathlib import Path
import sys
import bpy

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from agent.object_identity import assign_ids

output, = sys.argv[sys.argv.index("--") + 1:]
path = Path(output).resolve()
if not bpy.data.filepath or path.suffix.lower() != ".blend" or path.exists():
    raise ValueError("Load a source scene and specify a new .blend output path")
changed = assign_ids(bpy.context.scene.objects)
if "FINISHED" not in bpy.ops.wm.save_as_mainfile(filepath=str(path), copy=True):
    raise RuntimeError("Could not save scene copy")
print(f"Assigned {changed} object IDs in {path}")
