"""Blender main thread only. Static, 2.5D collision projection, no visual export."""
from pathlib import Path
from math import degrees, isfinite
import os

from .native_terrain import ground, project_surface
# Eye center of the unrigged Lila model. This module is also imported without bpy.
EYE_HEIGHT = .802


def load(source):
    import bpy
    if bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError("Start Blender with --factory-startup -Y")
    if source.suffix.lower() != ".blend" or not source.is_file():
        raise ValueError("Expected an existing .blend")
    # Load as an untitled document, preserving factory UI. Never bind Ctrl-S to the source.
    if 'FINISHED' not in bpy.ops.wm.read_homefile(filepath=str(source), load_ui=False):
        raise RuntimeError("Cannot load map")
    if bpy.data.filepath or bpy.context.preferences.filepaths.use_scripts_auto_execute:
        raise RuntimeError("Unsafe document state")
    resources(source, check=False)
    return bpy.context.scene


def resources(source, *, check=True):
    """Resolve against the owning .blend, never rewrite linked or packed assets."""
    import bpy
    for group in (bpy.data.libraries, bpy.data.images, bpy.data.movieclips,
                  bpy.data.fonts, bpy.data.sounds, bpy.data.volumes, bpy.data.cache_files):
        for data in group:
            if getattr(data, 'packed_file', None) or getattr(data, 'packed_files', None):
                continue
            if getattr(data, 'source', None) in {'GENERATED', 'VIEWER'}:
                continue
            path = data.filepath
            if not path or path == '<builtin>':
                continue
            owner = data.parent if isinstance(data, bpy.types.Library) else data.library
            if path.startswith("//"):
                if owner:
                    path = bpy.path.abspath(path, library=owner)
                else:
                    path = bpy.path.abspath(path, start=str(source.parent))
                    data.filepath = path
            if not check or (not data.users and not isinstance(data, bpy.types.Library)):
                continue
            paths = [path]
            if "<UDIM>" in path and hasattr(data, "tiles"):
                paths = [path.replace("<UDIM>", str(tile.number)) for tile in data.tiles]
            for filename in paths:
                if not os.path.isabs(filename) or not os.path.isfile(filename):
                    raise ValueError("Externe Ressource fehlt oder nicht auflösbar: " + Path(filename).name)
    if check and any(block.is_missing for group in (
            bpy.data.collections, bpy.data.objects, bpy.data.meshes, bpy.data.materials,
            bpy.data.images, bpy.data.node_groups) for block in group):
        raise ValueError("Verknüpfte Daten fehlen. Bibliothek prüfen.")


def save_version(source, confirmed):
    """Exclusive sibling, same directory for relative paths. Never save over an existing file."""
    import bpy
    import uuid
    from .native_actor import require_editor
    require_editor()
    from .native_items import require_clean
    require_clean()
    if not confirmed or bpy.context.mode != 'OBJECT' or bpy.data.filepath:
        raise ValueError("Only a confirmed, untitled document in Object Mode may be saved")
    resources(source)
    # Blender writes to a fresh staging directory. A hard link publishes without replacing.
    import tempfile
    target = source.with_name(source.stem + "-" + uuid.uuid4().hex[:12] + ".blend")
    with tempfile.TemporaryDirectory(dir=source.parent) as temp:
        staged = Path(temp) / target.name
        result = bpy.ops.wm.save_as_mainfile(filepath=str(staged), copy=True, relative_remap=False)
        if "FINISHED" not in result or not staged.stat().st_size:
            raise RuntimeError("Save cancelled")
        os.link(staged, target)
    return target


def project(scene, revision):
    import bpy
    from .native_actor import require_editor
    require_editor()
    if scene != bpy.context.scene or bpy.context.mode != 'OBJECT' or bpy.data.filepath:
        raise ValueError("Original session and Object Mode required")
    bpy.context.view_layer.update()
    deps = bpy.context.evaluated_depsgraph_get()
    marker = scene.objects.get("BM_Spawn")
    if marker and marker.type != "EMPTY":
        raise ValueError("BM_Spawn must be an Empty")
    if marker:
        matrix = marker.evaluated_get(deps).matrix_world
        x, y, z = matrix.translation
        yaw = -degrees(matrix.to_euler().z)
    else:
        x = y = z = yaw = 0.
    if not all(isfinite(v) and abs(v) < 100000 for v in (x,y,z,yaw)):
        raise ValueError("Invalid start")
    units = scene.unit_settings
    scale = float(units.scale_length) if units.system != "NONE" else 1.
    if not isfinite(scale) or not .0001 <= scale <= 1000:
        raise ValueError("Ungültiger Längenmaßstab.")
    scale = float(f"{scale:.7g}")
    from .native_items import tagged, require_clean
    require_clean()
    city = project_surface(deps, scale, set(tagged(scene).values()))
    x,y,z = x*scale,y*scale,z*scale
    city.update(native_version=1, revision=revision, name="Blender", spawn=[x,y,yaw])
    if marker and valid_pose(city, city["spawn"]) and abs(ground(city,x,y)-z) > .15:
        raise ValueError("BM_Spawn muss auf Fußhöhe über dem Boden liegen.")
    return city


def valid_pose(city, pose):
    if not isinstance(pose, (list,tuple)) or len(pose) != 3:
        return False
    x, y, yaw = pose
    if not all(type(v) in (float,int) and isfinite(v) for v in pose):
        return False
    a,b,c,d = city["bounds"]
    return (a+.3 <= x <= b-.3 and c+.3 <= y <= d-.3 and
            all((x-min(max(x,l),r))**2 + (y-min(max(y,u),v))**2 >= (.22-1e-9)**2
                for l,u,r,v in city["blockers"]))


def sight(scene, pose, ground_z, scale=1., *, rays=None):
    """Sparse first hits inside the current eye frustum. No object metadata crosses the bridge."""
    import bpy
    from mathutils import Vector
    from math import cos, sin, radians
    x, y, yaw = pose
    from .native_actor import require_clear_view
    require_clear_view()
    origin = Vector((x, y, ground_z + EYE_HEIGHT))/scale
    deps = bpy.context.evaluated_depsgraph_get()
    hits = {}
    for pitch in (-8, -22, 8):
        for offset in (0, -16, 16, -32, 32):
            bearing = (yaw + offset) % 360
            angle, up = radians(bearing), radians(pitch)
            ray = Vector((sin(angle)*cos(up), cos(angle)*cos(up), sin(up)))
            hit, location, _, _, obj, _ = scene.ray_cast(deps, origin, ray, distance=12/scale)
            if (not hit or location.z*scale <= ground_z+.06 or obj.hide_render or
                    not obj.visible_camera or not obj.visible_get()):
                continue
            distance = round((location-origin).length*scale, 3)
            if rays is not None and .05 <= distance <= 12:
                rays.append((tuple(origin*scale), tuple(location*scale)))
            key = obj.as_pointer()
            if .05 <= distance <= 12 and (key not in hits or hits[key]['distance'] > distance):
                hits[key] = dict(source='geometry', name='Oberfläche', distance=distance,
                                 bearing=round(bearing, 2), confidence=1.0)
    return sorted(hits.values(), key=lambda item: item['distance'])[:8]
