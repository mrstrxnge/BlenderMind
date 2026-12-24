"""Weltdaten v4 „Städtchen": Objekte, Kollider, Weltzustand — alles aus world/city.json. Kein bpy!

Koordinaten: x nach Osten, y nach Norden. yaw in Grad, 0 = +y, 90 = +x.
Die Map ist das fertig gestaltete CC0-Städtchen (assets/city/…), gebaut von world/build_city.py.
"""
import copy
import json
import math
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
_CITY_PATH = os.path.normpath(os.path.join(_HERE, "..", "world", "city.json"))
with open(_CITY_PATH, encoding="utf-8") as _f:
    CITY = json.load(_f)

NAME = CITY.get("name", "Waldlager")
HALF = float(CITY.get("half", 20.0))
WALK_LIM = float(CITY.get("walk_lim", 18.9))
CHAR_RADIUS = 0.3
EYE_HEIGHT = 1.6
SPEED = 1.2
STEP_HZ = 30
SPAWN = tuple(CITY["spawn"])
BALL_RADIUS = float(CITY.get("ball_radius", 0.16))
MAX_DIST = 30.0

OBJECTS = {}
for _k, _o in CITY["objects"].items():
    _bx = tuple(float(v) for v in _o["box"])
    OBJECTS[_k] = {"pos": (float(_o["x"]), float(_o["y"])), "box": _bx, "name": _o["name"],
                   "kind": "ball" if _o.get("ball") else "box"}
BALL_NAMES = tuple(k for k, o in OBJECTS.items() if o["kind"] == "ball")
OBJECT_NAMES = tuple(OBJECTS.keys())
DISPLAY_NAMES = {k: o["name"] for k, o in OBJECTS.items()}
SIGHT_OBJECTS = tuple(CITY.get("sight", list(OBJECTS.keys())))
BLOCKERS = tuple(tuple(float(v) for v in b) for b in CITY.get("blockers", []))

# Stichwörter für die Beschreibungs-Auswertung (klein geschrieben)
DESCRIBE_KEYWORDS = {
    "red_ball": ["roter ball", "rote kugel", "roten ball", "rote ball"],
    "blue_ball": ["blauer ball", "blaue kugel", "blauen ball", "blaue ball"],
    "huette": ["hütte", "huette", "hütte"],
    "zelt": ["zelt", "zelte", "zelten"],
    "feuerstelle": ["feuerstelle", "feuer", "lagerfeuer"],
    "tisch": ["tisch"],
    "fass": ["fass", "fässer"],
    "kiste": ["kiste", "kisten", "truhe"],
    "baum": ["baum", "bäume"],
    "zielscheibe": ["zielscheibe", "scheibe"],
    "fahne": ["fahne", "flagge"],
    "fels": ["fels", "felsen", "stein", "steine"],
}


def cell_of(x, y):
    """Rasterzelle (1 m) für die Abdeckungs-Statistik."""
    return int(math.floor(x)), int(math.floor(y))


def static_boxes():
    """Achsenparallele Boxen (xmin, ymin, xmax, ymax) der festen Welt (Häuser, Mauer, Möbel …)."""
    return list(BLOCKERS)


def box_colliders(world):
    return [("box", b[0], b[2], b[1], b[3]) for b in BLOCKERS]


def circle_colliders(world):
    cols = []
    for name, b in world.balls.items():
        cols.append(("circle", b["x"], b["y"], BALL_RADIUS))
    return cols


def all_colliders(world):
    return box_colliders(world) + circle_colliders(world)


class World:
    """Veränderlicher Weltzustand (Bälle, Statistik)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.balls = {}
        for n in BALL_NAMES:
            x, y = OBJECTS[n]["pos"]
            self.balls[n] = {"x": x, "y": y, "z": BALL_RADIUS}
        self.door_open = False
        self.moved_total = 0.0
        self.max_spawn_dist = 0.0
        self.collided_ticks = 0
        self.ticks = 0
        self.visited_cells = set()
        self._reachable = None

    # --- Kopien für Benchmarks ---
    def snapshot(self):
        return copy.deepcopy({
            "balls": self.balls, "door_open": self.door_open,
            "moved_total": self.moved_total, "collided_ticks": self.collided_ticks,
            "max_spawn_dist": self.max_spawn_dist,
            "ticks": self.ticks, "visited_cells": sorted(self.visited_cells),
        })

    def restore(self, d):
        self.balls = copy.deepcopy(d["balls"])
        self.door_open = d["door_open"]
        self.moved_total = d["moved_total"]
        self.max_spawn_dist = d.get("max_spawn_dist", 0.0)
        self.collided_ticks = d["collided_ticks"]
        self.ticks = d["ticks"]
        self.visited_cells = set(tuple(c) for c in d["visited_cells"])

    # --- Abdeckung ---
    def reachable_cells(self):
        if self._reachable is None:
            from . import geometry as G
            cells = set()
            cols = all_colliders(self)
            lim = int(WALK_LIM)
            for ix in range(-lim, lim):
                for iy in range(-lim, lim):
                    if not G.circle_blocked(ix + 0.5, iy + 0.5, CHAR_RADIUS, cols):
                        cells.add((ix, iy))
            self._reachable = cells
        return self._reachable

    def coverage(self):
        reach = self.reachable_cells()
        return len(self.visited_cells & reach) / max(1, len(reach))

    # --- Prädikate ---
    def predicate(self, name, transcript=""):
        if name == "beschreiben":
            low = transcript.lower()
            found = {key for key, words in DESCRIBE_KEYWORDS.items() if any(w in low for w in words)}
            return len(found) >= 4
        if name == "freilauf":
            collision_ratio = self.collided_ticks / max(1, self.ticks)
            cells = len(self.visited_cells & self.reachable_cells())
            return (self.moved_total >= 25.0 and collision_ratio < 0.2
                    and cells >= 10 and self.max_spawn_dist >= 8.0)
        raise KeyError(f"unbekanntes Prädikat: {name}")

    @staticmethod
    def describe_objects(text):
        low = text.lower()
        return sorted(key for key, words in DESCRIBE_KEYWORDS.items() if any(w in low for w in words))


# --- Navigation (gehe_nach) --------------------------------------------------

def target_points(name, world):
    """Annäherungspunkte (x, y, yaw) für gehe_nach — frei, mit Blick aufs Objekt."""
    from . import geometry as G
    cols = all_colliders(world)
    lim = WALK_LIM - 0.25

    def ok(x, y):
        return abs(x) <= lim and abs(y) <= lim and not G.circle_blocked(x, y, CHAR_RADIUS, cols)

    pts = []
    if name in BALL_NAMES:
        b = world.balls[name]
        cx, cy = b["x"], b["y"]
        for k in range(8):
            a = math.radians(k * 45.0)
            x, y = cx + math.sin(a) * 0.55, cy + math.cos(a) * 0.55
            pts.append((x, y, math.degrees(math.atan2(cx - x, cy - y))))
    elif name in OBJECTS:
        x0, y0, x1, y1 = OBJECTS[name]["box"]
        cx, cy = (x0 + x1) / 2.0, (y0 + y1) / 2.0
        hx, hy = max((x1 - x0) / 2.0, 0.05), max((y1 - y0) / 2.0, 0.05)
        clear = 0.6
        for k in range(16):
            a = math.radians(k * 22.5)
            dx, dy = math.sin(a), math.cos(a)
            t = 1.0 / max(abs(dx) / hx, abs(dy) / hy)   # Schnittpunkt mit dem Rechteckrand
            x, y = cx + dx * (t + clear), cy + dy * (t + clear)
            pts.append((x, y, math.degrees(math.atan2(cx - x, cy - y))))
    return [(round(x, 3), round(y, 3), float(yaw)) for (x, y, yaw) in pts if ok(x, y)]


def find_path(world, start, goal, cell=0.5, max_expand=6000):
    """A*-Pfad auf 0,5-m-Raster (8 Nachbarn, kein Ecken-Schneiden).

    Rückgabe: Liste (x, y) ab dem Startpunkt bis genau goal, oder None."""
    import heapq
    from . import geometry as G

    cols = all_colliders(world)
    lim = WALK_LIM - 0.3

    def free(x, y):
        return lim >= abs(x) and lim >= abs(y) and not G.circle_blocked(x, y, CHAR_RADIUS, cols)

    def cell_of(x, y):
        return int(round(x / cell)), int(round(y / cell))

    def centre(ix, iy):
        return ix * cell, iy * cell

    sx, sy = cell_of(start[0], start[1])
    gx, gy = cell_of(goal[0], goal[1])
    if not free(*centre(gx, gy)):
        best = None
        for r in range(1, 5):
            for ddx in range(-r, r + 1):
                for ddy in range(-r, r + 1):
                    if max(abs(ddx), abs(ddy)) != r:
                        continue
                    cx2, cy2 = centre(gx + ddx, gy + ddy)
                    if free(cx2, cy2):
                        d = (cx2 - goal[0]) ** 2 + (cy2 - goal[1]) ** 2
                        if best is None or d < best[0]:
                            best = (d, gx + ddx, gy + ddy)
            if best:
                break
        if not best:
            return None
        gx, gy = best[1], best[2]
    goal_cell = (gx, gy)
    if (sx, sy) == goal_cell:
        return [(float(goal[0]), float(goal[1]))]
    nbrs = [(1, 0, 1.0), (-1, 0, 1.0), (0, 1, 1.0), (0, -1, 1.0),
            (1, 1, 1.4142), (1, -1, 1.4142), (-1, 1, 1.4142), (-1, -1, 1.4142)]

    def h(a, b):
        dx, dy = abs(a[0] - b[0]), abs(a[1] - b[1])
        return max(dx, dy) + 0.4142 * min(dx, dy)

    openq = [(h((sx, sy), goal_cell), 0.0, (sx, sy))]
    came = {}
    gcost = {(sx, sy): 0.0}
    seen = 0
    found = False
    while openq and seen < max_expand:
        _, gc, cur = heapq.heappop(openq)
        if cur == goal_cell:
            found = True
            break
        seen += 1
        for ddx, ddy, cost in nbrs:
            nx, ny = cur[0] + ddx, cur[1] + ddy
            if not free(*centre(nx, ny)):
                continue
            if ddx != 0 and ddy != 0:
                if not (free(*centre(cur[0] + ddx, cur[1])) and free(*centre(cur[0], cur[1] + ddy))):
                    continue
            ng = gc + cost
            if ng < gcost.get((nx, ny), 1e18):
                gcost[(nx, ny)] = ng
                came[(nx, ny)] = cur
                heapq.heappush(openq, (ng + h((nx, ny), goal_cell), ng, (nx, ny)))
    if not found:
        return None
    cells = []
    cur = goal_cell
    while cur != (sx, sy):
        cells.append(cur)
        cur = came[cur]
    cells.reverse()
    pts = [centre(ix, iy) for (ix, iy) in cells]
    pts[-1] = (float(goal[0]), float(goal[1]))
    # Sichtlinien-Glättung: weiteste sichtbare Wegpunkte anspringen
    out = []
    ax, ay = start[0], start[1]
    i = 0
    while i < len(pts):
        j = len(pts) - 1
        while j > i:
            if _line_free(ax, ay, pts[j][0], pts[j][1], cols):
                break
            j -= 1
        out.append(pts[j])
        ax, ay = pts[j]
        i = j + 1
    return out


def _line_free(x0, y0, x1, y1, cols):
    from . import geometry as G
    d = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(d / 0.15))
    for k in range(1, n + 1):
        t = k / n
        if G.circle_blocked(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, CHAR_RADIUS, cols):
            return False
    return True
