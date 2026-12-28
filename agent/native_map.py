"""Blender main thread only. Static, single-level collision projection, no visual export."""
from pathlib import Path
from math import ceil, floor, degrees, isfinite
import os

STEP = .25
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
    for collection in (bpy.data.libraries, bpy.data.images, bpy.data.movieclips,
                       bpy.data.fonts, bpy.data.sounds, bpy.data.volumes, bpy.data.cache_files):
        for data in collection:
            if data.library or getattr(data, 'packed_file', None):
                continue
            path = data.filepath
            if path.startswith("//"):
                data.filepath = bpy.path.abspath(path, start=str(source.parent))
    if any(block.is_missing for group in (bpy.data.objects, bpy.data.meshes, bpy.data.materials)
           for block in group):
        raise ValueError("Missing linked data")
    return bpy.context.scene


def save_version(source, confirmed):
    """Exclusive sibling, same directory for relative paths. Never save over an existing file."""
    import bpy
    import uuid
    from .native_actor import require_editor
    require_editor()
    if not confirmed or bpy.context.mode != 'OBJECT' or bpy.data.filepath:
        raise ValueError("Only a confirmed, untitled document in Object Mode may be saved")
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
    from mathutils.bvhtree import BVHTree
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
    verts, faces = [], []
    for instance in deps.object_instances:
        obj = instance.object
        if not instance.show_self or obj.type not in {'MESH', 'CURVE', 'SURFACE', 'FONT', 'META'}:
            continue
        if not instance.is_instance and not obj.original.visible_get():
            continue
        mesh = obj.to_mesh()
        try:
            if not mesh:
                continue
            if len(verts) + len(mesh.vertices) > 500000 or len(faces) + len(mesh.polygons) > 500000:
                raise ValueError("Native prototype geometry limit")
            offset = len(verts)
            verts.extend(tuple(instance.matrix_world @ v.co) for v in mesh.vertices)
            faces.extend(tuple(offset + i for i in p.vertices) for p in mesh.polygons)
        finally:
            obj.to_mesh_clear()
    if not faces or not all(isfinite(v) and abs(v) < 100000 for pt in verts for v in pt):
        raise ValueError("Empty or invalid geometry")
    # Ray hits test both the floor and overhead obstacles. Thin vertical walls
    # between samples are covered conservatively by projected face bounds.
    tree = BVHTree.FromPolygons(verts, faces)
    left, bottom = (floor(min(p[k] for p in verts) / STEP) for k in (0,1))
    right, top = (ceil(max(p[k] for p in verts) / STEP) for k in (0,1))
    if not (0 < right-left <= 400 and 0 < top-bottom <= 400):
        raise ValueError("Maximum footprint 100 x 100 m")
    walls = set()
    for face in faces:
        pts = [verts[i] for i in face]
        if max(p[2] for p in pts) <= z+.06 or min(p[2] for p in pts) >= z+1.85:
            continue
        xs, ys, _ = zip(*pts)
        walls.add((min(xs), min(ys), max(xs), max(ys)))
        if len(walls) > 30000:
            raise ValueError("Too many collision faces")
    # Merge unsupported cells along each row.
    for j in range(bottom, top):
        start = None
        for i in range(left, right+1):
            hit = None if i == right else tree.ray_cast(((i+.5)*STEP, (j+.5)*STEP, z+.061),
                                                        (0,0,-1), .12)[0]
            if hit is None and i < right:
                if start is None:
                    start = i
            elif start is not None:
                walls.add((start*STEP,j*STEP,i*STEP,(j+1)*STEP))
                start = None
    if sum((4 + (c-a)/2)*(4 + (d-b)/2) for a,b,c,d in walls) > 1500000:
        raise ValueError("Collision index limit")
    return dict(native_version=1, revision=revision, name="Blender", spawn=[x,y,yaw],
                bounds=[left*STEP,right*STEP,bottom*STEP,top*STEP], ground_z=z, blockers=sorted(walls))


def valid_pose(city, pose):
    from math import isfinite
    x, y, yaw = pose
    if not all(type(v) in (float,int) and isfinite(v) for v in pose):
        return False
    a,b,c,d = city["bounds"]
    return (a+.3 <= x <= b-.3 and c+.3 <= y <= d-.3 and
            all((x-min(max(x,l),r))**2 + (y-min(max(y,u),v))**2 > .22**2
                for l,u,r,v in city["blockers"]))


def sight(scene, pose, ground_z):
    """Sparse first hits inside the current eye frustum. No object metadata crosses the bridge."""
    import bpy
    from mathutils import Vector
    from math import cos, sin, radians
    x, y, yaw = pose
    from .native_actor import require_clear_view
    require_clear_view()
    origin = Vector((x, y, ground_z + EYE_HEIGHT))
    deps = bpy.context.evaluated_depsgraph_get()
    hits = {}
    for pitch in (-8, -22, 8):
        for offset in (0, -16, 16, -32, 32):
            bearing = (yaw + offset) % 360
            angle, up = radians(bearing), radians(pitch)
            ray = Vector((sin(angle)*cos(up), cos(angle)*cos(up), sin(up)))
            hit, location, _, _, obj, _ = scene.ray_cast(deps, origin, ray, distance=12)
            if (not hit or location.z <= ground_z+.06 or obj.hide_render or
                    not obj.visible_camera or not obj.visible_get()):
                continue
            distance = round((location-origin).length, 3)
            key = obj.as_pointer()
            if .05 <= distance <= 12 and (key not in hits or hits[key]['distance'] > distance):
                hits[key] = dict(source='geometry', name='Oberfläche', distance=distance,
                                 bearing=round(bearing, 2), confidence=1.0)
    return sorted(hits.values(), key=lambda item: item['distance'])[:8]
