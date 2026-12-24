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
    for c in colliders:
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
