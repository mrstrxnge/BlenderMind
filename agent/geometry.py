"""2D-Geometrie der Hof-Ebene: Raycast und Kreis-Kollision. Kein bpy."""
import math


def _ray_box(ox, oy, dx, dy, xmin, xmax, ymin, ymax, max_dist):
    tmin, tmax = 0.0, max_dist
    for o, d, lo, hi in ((ox, dx, xmin, xmax), (oy, dy, ymin, ymax)):
        if abs(d) < 1e-9:
            if o < lo or o > hi:
                return None
        else:
            t1 = (lo - o) / d
            t2 = (hi - o) / d
            if t1 > t2:
                t1, t2 = t2, t1
            tmin = max(tmin, t1)
            tmax = min(tmax, t2)
            if tmin > tmax:
                return None
    return tmin


def _ray_circle(ox, oy, dx, dy, cx, cy, r, max_dist):
    fx, fy = ox - cx, oy - cy
    b = 2.0 * (fx * dx + fy * dy)
    c = fx * fx + fy * fy - r * r
    disc = b * b - 4.0 * c
    if disc < 0:
        return None
    sq = math.sqrt(disc)
    for t in ((-b - sq) / 2.0, (-b + sq) / 2.0):
        if 0.0 <= t <= max_dist:
            return t
    return None


class ColliderIndex:
    """Raumindex für viele Rechteck-/Kreis-Kollider (Bucket-Raster 2 m). Iterierbar wie die Liste."""

    PAD = 1.5

    def __init__(self, cols, cell=2.0):
        self.cols = list(cols)
        self.cell = cell
        self.grid = {}
        for c in self.cols:
            if c[0] == "box":
                x0, x1, y0, y1 = c[1] - self.PAD, c[2] + self.PAD, c[3] - self.PAD, c[4] + self.PAD
            else:
                r = c[3] + self.PAD
                x0, x1, y0, y1 = c[1] - r, c[1] + r, c[2] - r, c[2] + r
            for ix in range(int(math.floor(x0 / cell)), int(math.floor(x1 / cell)) + 1):
                for iy in range(int(math.floor(y0 / cell)), int(math.floor(y1 / cell)) + 1):
                    self.grid.setdefault((ix, iy), []).append(c)

    def near(self, x, y, r=0.0):
        """Kollider, die den Kreis (x, y, r) berühren könnten (Kandidatenliste)."""
        cell = self.cell
        out, seen = [], set()
        for ix in range(int(math.floor((x - r) / cell)), int(math.floor((x + r) / cell)) + 1):
            for iy in range(int(math.floor((y - r) / cell)), int(math.floor((y + r) / cell)) + 1):
                for c in self.grid.get((ix, iy), ()):
                    k = id(c)
                    if k not in seen:
                        seen.add(k)
                        out.append(c)
        return out

    def __iter__(self):
        return iter(self.cols)

    def __len__(self):
        return len(self.cols)


def raycast(ox, oy, yaw_deg, colliders, max_dist=30.0):
    """Abstand bis zum ersten Treffer entlang yaw (0=+y, 90=+x); max_dist wenn frei."""
    a = math.radians(yaw_deg)
    dx, dy = math.sin(a), math.cos(a)
    best = max_dist
    for c in colliders:
        if c[0] == "box":
            t = _ray_box(ox, oy, dx, dy, c[1], c[2], c[3], c[4], max_dist)
        else:
            t = _ray_circle(ox, oy, dx, dy, c[1], c[2], c[3], max_dist)
        if t is not None and t < best:
            best = t
    return best


RAY_OFFSETS = [("geradeaus", 0), ("schraeg_links", -30), ("links", -60),
               ("schraeg_rechts", 30), ("rechts", 60)]


def five_rays(x, y, yaw_deg, colliders, max_dist=30.0):
    return {key: raycast(x, y, yaw_deg + off, colliders, max_dist) for key, off in RAY_OFFSETS}


def circle_blocked(x, y, r, colliders):
    """True, wenn ein Kreis (x, y, r) einen Kollider überlappt."""
    # Buckets already include each obstacle expanded by PAD on every side.
    if type(colliders) is ColliderIndex and 0 <= r <= colliders.PAD:
        cell = colliders.cell
        cands = colliders.grid.get((math.floor(x/cell), math.floor(y/cell)), ())
    else:
        cands = colliders.near(x, y, r) if hasattr(colliders, "near") else colliders
    for c in cands:
        if c[0] == "box":
            _, xmin, xmax, ymin, ymax = c
            nx = min(max(x, xmin), xmax)
            ny = min(max(y, ymin), ymax)
            if math.hypot(x - nx, y - ny) < r - 1e-9:
                return True
        else:
            _, cx, cy, cr = c
            if math.hypot(x - cx, y - cy) < r + cr - 1e-9:
                return True
    return False


def swept_box_hit(x, y, tx, ty, radius, colliders):
    """Sweep a circle against the native projection, including rounded box corners."""
    dx, dy = tx-x, ty-y
    length = math.hypot(dx, dy)
    if not length:
        return circle_blocked(x, y, radius, colliders)
    dx, dy = dx/length, dy/length
    r = radius-1e-9
    candidates = (colliders.near((x+tx)/2, (y+ty)/2, length/2+radius)
                  if isinstance(colliders, ColliderIndex) else colliders)
    for kind, *coords in candidates:
        if kind != 'box':
            continue
        left, right, bottom, top = coords
        if (_ray_box(x,y,dx,dy,left-r,right+r,bottom,top,length) is not None or
                _ray_box(x,y,dx,dy,left,right,bottom-r,top+r,length) is not None or
                any(_ray_circle(x,y,dx,dy,u,v,r,length) is not None
                    for u in (left,right) for v in (bottom,top))):
            return True
    return False
