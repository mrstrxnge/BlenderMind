"""Bounded single-surface projection in metres. No scene mutation or visual export."""
from math import ceil, floor, isfinite

MAX_SIDE = 420
MAX_TRIANGLES = 500_000
MAX_COVERAGE = 3_000_000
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
    verts, floors, solids = [], [], []
    count = 0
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
            raise ValueError("Zu viele Geometrieinstanzen.")
        matrix = instance.matrix_world.copy()
        normal = matrix.to_3x3().inverted_safe().transposed()
        mesh = obj.to_mesh()
        try:
            if not mesh:
                continue
            if (len(verts)+len(mesh.vertices) > 500_000 or
                    len(floors)+len(solids)+len(mesh.loop_triangles) > MAX_TRIANGLES):
                raise ValueError("Geometriebudget überschritten (500.000 Punkte oder Dreiecke).")
            offset = len(verts)
            verts.extend(tuple((matrix @ v.co)*scale) for v in mesh.vertices)
            for tri in mesh.loop_triangles:
                face = tuple(offset+k for k in tri.vertices)
                if (normal @ tri.normal).normalized().z >= MIN_NORMAL_Z:
                    floors.append(face)
                else:
                    solids.append(face)
        finally:
            obj.to_mesh_clear()
    if not floors or not all(isfinite(v) and abs(v) < 100000 for pt in verts for v in pt):
        raise ValueError("Keine gültige Bodenfläche. Maße und Flächennormalen prüfen.")
    return verts, floors, solids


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
    verts, floors, solids = geometry(deps, scale, props)
    low = [min(p[k] for p in verts) for k in range(3)]
    high = [max(p[k] for p in verts) for k in range(3)]
    step = .25 if max(high[k]-low[k] for k in (0,1)) <= 100 else .5
    x0, y0 = (floor(low[k]/step)*step for k in (0,1))
    w, h = (ceil((high[k]-base)/step) for k,base in enumerate((x0,y0)))
    if not (0 < w <= MAX_SIDE and 0 < h <= MAX_SIDE):
        raise ValueError(f"Karte zu groß ({w*step:g} × {h*step:g} m). Maximal 420 Rasterzellen je Achse.")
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
    coverage = 0
    for face in solids:
        xs,ys,zs = zip(*(verts[k] for k in face))
        a,b = max(0,floor((min(xs)-x0)/step)), min(w-1,floor((max(xs)-x0)/step))
        c,d = max(0,floor((min(ys)-y0)/step)), min(h-1,floor((max(ys)-y0)/step))
        coverage += (b-a+1)*(d-c+1)
        if coverage > MAX_COVERAGE:
            raise ValueError("Zu viele überlappende Hindernisflächen.")
        bottom, upper = min(zs)*1000, max(zs)*1000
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
