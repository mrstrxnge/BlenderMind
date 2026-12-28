"""Bounded single-surface projection in metres. No scene mutation or visual export."""
from math import ceil, floor, isfinite

MAX_SIDE = 420
MAX_POINTS = 2_000_000
MAX_TRIANGLES = 2_000_000
MAX_COVERAGE = 3_000_000
MAX_FLOOR_VISITS = 12_000_000
MAX_BOXES = 30_000
MIN_NORMAL_Z = .9  # grade below 49%


def ground(city, x, y):
    """Interpolate the four measured corners. Only valid on supported cells."""
    grid = city.get("terrain")
    if not grid:
        return city["ground_z"]
    x0, _, y0, _ = city["bounds"]
    u, v = (x-x0)/grid["step"], (y-y0)/grid["step"]
    i, j = floor(u), floor(v)
    rows = grid["mm"]
    if not (0 <= j < len(rows)-1 and 0 <= i < len(rows[0])-1):
        raise ValueError("Außerhalb der Bodenmessung.")
    a,b = rows[j][i:i+2]
    c,d = rows[j+1][i:i+2]
    if None in (a,b,c,d):
        raise ValueError("Kein eindeutiger Boden.")
    u, v = u-i, v-j
    return ((a*(1-u)+b*u)*(1-v) + (c*(1-u)+d*u)*v)/1000


def geometry(deps, scale, props=()):
    """Pack evaluated instances once. No per-vertex tuples or decimation."""
    try:
        import numpy as np
    except ImportError as exc:
        raise ValueError("Blenders Python fehlt NumPy für die Kartenprüfung.") from exc
    # Two fixed 24 MB buffers. Floors grow from the front, other faces
    # from the back. The unused slices are never passed to Blender.
    verts = np.empty((MAX_POINTS, 3), dtype=np.float32)
    faces = np.empty((MAX_TRIANGLES, 3), dtype=np.int32)
    offset = floor_count = count = 0
    end = MAX_TRIANGLES
    floor_ranges, ranges = [], []
    largest = (0, "")
    for instance in deps.object_instances:
        obj = instance.object
        if not instance.show_self or obj.type not in {'MESH','CURVE','SURFACE','FONT','META'}:
            continue
        if not instance.is_instance and not obj.original.visible_get():
            continue
        if obj.original in props:
            if instance.is_instance:
                raise ValueError("Bewegliche Objekte dürfen nicht instanziert sein.")
            continue
        count += 1
        if count > 20_000:
            raise ValueError(f"Zu viele Geometrieinstanzen bei {obj.name}: {count}/20000.")
        matrix = instance.matrix_world.copy()
        # The dependency graph already owns the evaluated mesh, including
        # modifiers. Only non-mesh types need a temporary conversion.
        temporary = obj.type != 'MESH'
        mesh = obj.to_mesh() if temporary else obj.data
        try:
            if not mesh:
                continue
            n = len(mesh.vertices)
            # Blender triangulates each polygon with k corners into k-2 faces.
            m = len(mesh.loops) - 2*len(mesh.polygons)
            points = offset+n
            triangles = floor_count + MAX_TRIANGLES-end + m
            name = obj.name
            if points > MAX_POINTS or triangles > MAX_TRIANGLES:
                hint = f" Größter bisheriger Beitrag: {largest[1]}." if largest[0] > n+m else ""
                raise ValueError(
                    f"Geometriebudget bei {name}: {points}/{MAX_POINTS} Punkte, "
                    f"{triangles}/{MAX_TRIANGLES} Dreiecke inkl. Instanzen."
                    f"{hint} Unterteilung oder Instanzen in einer Kopie reduzieren.")
            if n+m > largest[0]:
                largest = (n+m,name)
            if not n:
                continue
            xyz = verts[offset:points]
            mesh.vertices.foreach_get("co", xyz.ravel())
            linear = np.asarray(matrix.to_3x3(), dtype=np.float32)
            xyz[:] = np.einsum('ij,kj->ki', linear, xyz)
            xyz += np.asarray(matrix.translation, dtype=np.float32)
            xyz *= scale
            if not np.isfinite(xyz).all() or xyz.max() >= 100000 or xyz.min() <= -100000:
                raise ValueError(f"Ungültige Geometrie bei {name}. Maßstab prüfen.")
            if m:
                tris = mesh.loop_triangles
                if len(tris) != m:
                    raise ValueError(f"Ungültige Dreiecke bei {name}.")
                indices = np.empty((m,3), dtype=np.int32)
                normals = np.empty((m,3), dtype=np.float32)
                tris.foreach_get("vertices", indices.ravel())
                tris.foreach_get("normal", normals.ravel())
                indices += offset
                normal = np.asarray(matrix.to_3x3().inverted_safe().transposed(), dtype=np.float32)
                normals = np.einsum('ij,kj->ki', normal, normals)
                lengths = np.linalg.norm(normals, axis=1)
                up = (lengths > 0) & (normals[:,2] >= MIN_NORMAL_Z*lengths)
                stop = floor_count + int(np.count_nonzero(up))
                start = end - (m - (stop-floor_count))
                if stop > floor_count:
                    faces[floor_count:stop] = indices[up]
                    floor_ranges.append((name,faces[floor_count:stop]))
                if start < end:
                    faces[start:end] = indices[~up]
                    ranges.append((name,faces[start:end]))
                floor_count,end = stop,start
                del indices, normals, lengths, up
            offset = points
        finally:
            if temporary:
                obj.to_mesh_clear()
    if not floor_count:
        raise ValueError("Keine gültige Bodenfläche. Maße und Flächennormalen prüfen.")
    return verts[:offset], faces[:floor_count], floor_ranges, ranges


def check_floor_overlap(verts, floor_ranges, step):
    """Bound dense stacks before building the BVH. Two sampling lattices
    (corners and centers) and at most two downward casts per location.
    Count candidate hits conservatively, never remove a floor or a ray.
    """
    import numpy as np
    visits = 0
    for name, faces in floor_ranges:
        for first in range(0,len(faces),32768):
            xy = verts[faces[first:first+32768],:2]
            span = xy.max(axis=1).astype(np.float64) - xy.min(axis=1)
            samples = np.floor(span/step).astype(np.int64)+1
            visits += 4*int(np.prod(samples,axis=1).sum())
            if visits > MAX_FLOOR_VISITS:
                raise ValueError(f"Bodenbudget bei {name}: bis zu {visits}/{MAX_FLOOR_VISITS} "
                                 "Strahltests. Überlagerte oder lange Bodenflächen prüfen.")


def obstacle_ranges(verts, solids, x0, y0, step, w, h):
    """Limit temporary arrays and charge coverage before iterating covered cells."""
    import numpy as np
    coverage = 0
    for name, faces in solids:
        for first in range(0,len(faces),32768):
            corners = verts[faces[first:first+32768]]
            low = corners.min(axis=1).astype(np.float64)
            high = corners.max(axis=1).astype(np.float64)
            lo = np.maximum(0, np.floor((low[:,:2]-(x0,y0))/step)).astype(np.int64)
            hi = np.minimum((w-1,h-1), np.floor((high[:,:2]-(x0,y0))/step)).astype(np.int64)
            coverage += int(np.prod(hi-lo+1,axis=1).sum())
            if coverage > MAX_COVERAGE:
                raise ValueError(f"Hindernisbudget bei {name}: {coverage}/{MAX_COVERAGE} Zellbesuche. "
                                 "Überlappende Flächen in einer Kopie prüfen.")
            # Convert only one bounded batch for the scalar grid loop.
            yield from zip(lo.tolist(),hi.tolist(),(low[:,2]*1000).tolist(),(high[:,2]*1000).tolist())


def boxes(mask, x0, y0, step):
    """Coalesce equal spans across consecutive rows before building the Live index."""
    rects = []
    active = {}
    for j, row in enumerate(mask):
        prev, active = active, {}
        i = 0
        while i < len(row):
            if not row[i]:
                i += 1
                continue
            start = i
            while i < len(row) and row[i]:
                i += 1
            key = (start,i)
            if key in prev:
                rect = prev[key]
                rect[3] = y0+(j+1)*step
            else:
                rect = [x0+start*step,y0+j*step,x0+i*step,y0+(j+1)*step]
                rects.append(rect)
                if len(rects) > MAX_BOXES:
                    raise ValueError("Zu viele getrennte Sperrflächen.")
            active[key] = rect
    if sum((4+(c-a)/2)*(4+(d-b)/2) for a,b,c,d in rects) > 1_500_000:
        raise ValueError("Kollisionsindex zu groß.")
    return rects


def project_surface(deps, scale, props=()):
    from mathutils.bvhtree import BVHTree
    verts, floors, floor_ranges, solids = geometry(deps, scale, props)
    low = verts.min(axis=0).tolist()
    high = verts.max(axis=0).tolist()
    step = .25 if max(high[k]-low[k] for k in (0,1)) <= 100 else .5
    x0, y0 = (floor(low[k]/step)*step for k in (0,1))
    w, h = (ceil((high[k]-base)/step) for k,base in enumerate((x0,y0)))
    if not (0 < w <= MAX_SIDE and 0 < h <= MAX_SIDE):
        raise ValueError(f"Karte zu groß ({w*step:g} × {h*step:g} m). Maximal 420 Rasterzellen je Achse.")
    check_floor_overlap(verts, floor_ranges, step)
    tree = BVHTree.FromPolygons(verts, floors, all_triangles=True)
    top = high[2]+1
    down = (0,0,-1)

    def sample(x, y):
        pt = tree.ray_cast((x,y,top), down)[0]
        if pt is None:
            return None
        # Never select between stacked floors. Coplanar triangles share a surface.
        if pt.z > low[2]+.005 and tree.ray_cast((x,y,pt.z-.005),down)[0] is not None:
            return None
        return round(pt.z*1000)

    rows = [[sample(x0+i*step,y0+j*step) for i in range(w+1)] for j in range(h+1)]
    mask = [bytearray(w) for _ in range(h)]
    # A center alone can miss a discontinuity. Require four supported corners
    # and a center compatible with a single gently sloping surface.
    for j, row in enumerate(mask):
        for i in range(w):
            z = rows[j][i:i+2]+rows[j+1][i:i+2]
            center = sample(x0+(i+.5)*step, y0+(j+.5)*step)
            if (None in z or center is None or abs(center-sum(z)/4) > 35 or
                    max(z)-min(z) > 700*step+2):
                row[i] = 1

    # Project steep and downward faces as conservative ranges, including thin,
    # vertical surfaces between rays. Bound work before visiting their cells.
    del tree
    for (a,c),(b,d),bottom,upper in obstacle_ranges(verts,solids,x0,y0,step,w,h):
        for j in range(c,d+1):
            for i in range(a,b+1):
                if mask[j][i]:
                    continue
                z = rows[j][i:i+2]+rows[j+1][i:i+2]
                if upper > min(z)+20 and bottom < max(z)+1850:
                    mask[j][i] = 1

    if all(all(row) for row in mask):
        raise ValueError("Keine eindeutig begehbare Fläche.")
    first = next(v for row in rows for v in row if v is not None)
    city = dict(bounds=[x0,x0+w*step,y0,y0+h*step], ground_z=first/1000,
                blockers=boxes(mask,x0,y0,step), scale=scale,
                raster=dict(width=w,height=h,step=step))
    if any(v is not None and v != first for row in rows for v in row):
        city["terrain"] = dict(step=step,mm=rows)
    return city
