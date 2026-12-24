"""Weltdaten: Objekte, Kollider, Weltzustand, Erfolgsprädikate. Kein bpy!

Koordinaten: x nach Osten, y nach Norden. yaw in Grad, 0 = +y, 90 = +x.
"""
import copy
import json
import math

# --- Konstanten (Spec §4/§5) ---
ARENA_HALF = 12.0
WALL_THICK = 0.3
WALL_INNER = 11.85
WALL_HEIGHT = 3.0
CHAR_RADIUS = 0.3
EYE_HEIGHT = 1.6
SPEED = 1.2
STEP_HZ = 30
SPAWN = (0.0, -1.5, 0.0)
DOOR_HALF_WIDTH = 0.6
DOOR_Y = -12.0
DOOR_REACH = 1.5
BALL_RADIUS = 0.15
REACH = 1.0
PLACE_DIST = 0.6
TABLE_TOP = {"x": (1.7, 3.3), "y": (2.55, 3.45), "z": 0.79}
MAX_DIST = 30.0

# Kammer hinter der Tür (damit niemand aus der Welt fällt)
ALCOVE_X = 1.5
ALCOVE_Y_FAR = -15.3

OBJECTS = {
    "red_ball": {"kind": "ball", "pos": (0.6, 1.6), "radius": 0.15, "color": (0.85, 0.05, 0.05), "movable": True},
    "blue_ball": {"kind": "ball", "pos": (-1.2, 4.2), "radius": 0.15, "color": (0.05, 0.15, 0.8), "movable": True},
    "table": {"kind": "box", "pos": (2.5, 3.0), "size": (1.6, 0.9, 0.79)},
    "crate_1": {"kind": "box", "pos": (-1.5, 2.2), "size": (0.7, 0.7, 0.7)},
    "crate_2": {"kind": "box", "pos": (-0.6, 2.6), "size": (0.6, 0.6, 0.6)},
    "tree": {"kind": "cylinder", "pos": (5.0, 6.0), "radius": 0.35},
    "door": {"kind": "door", "pos": (0.0, DOOR_Y), "width": 1.2},
}
OBJECT_NAMES = tuple(OBJECTS.keys())
BALL_NAMES = tuple(n for n, o in OBJECTS.items() if o["kind"] == "ball")

DISPLAY_NAMES = {
    "red_ball": "roter Ball",
    "blue_ball": "blauer Ball",
    "table": "Tisch",
    "crate_1": "Kiste 1",
    "crate_2": "Kiste 2",
    "tree": "Baum",
    "door": "Tür",
}

# Stichwörter für die Beschreibungs-Auswertung (Objekt -> Stichwörter, klein geschrieben)
DESCRIBE_KEYWORDS = {
    "red_ball": ["roter ball", "rote kugel", "roten ball", "rote ball", "roten kugel"],
    "blue_ball": ["blauer ball", "blaue kugel", "blauen ball", "blaue ball", "blauen kugel"],
    "table": ["tisch"],
    "crate": ["kiste", "kisten", "karton", "kartons", "würfel", "wuerfel"],
    "tree": ["baum"],
    "door": ["tür", "tuer"],
}


def load_tasks(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def static_boxes():
    """Achsenparallele Boxen (xmin, xmax, ymin, ymax) der festen Welt."""
    return [
        (-ARENA_HALF, ARENA_HALF, WALL_INNER, ARENA_HALF + WALL_THICK),              # wall_n
        (-ARENA_HALF, -DOOR_HALF_WIDTH, -ARENA_HALF - WALL_THICK, -WALL_INNER),      # wall_s west
        (DOOR_HALF_WIDTH, ARENA_HALF, -ARENA_HALF - WALL_THICK, -WALL_INNER),        # wall_s ost
        (WALL_INNER, ARENA_HALF + WALL_THICK, -ARENA_HALF, ARENA_HALF),              # wall_e
        (-ARENA_HALF - WALL_THICK, -WALL_INNER, -ARENA_HALF, ARENA_HALF),            # wall_w
        (ALCOVE_X, ALCOVE_X + 0.15, ALCOVE_Y_FAR, -ARENA_HALF - WALL_THICK),         # Kammer ost
        (-ALCOVE_X - 0.15, -ALCOVE_X, ALCOVE_Y_FAR, -ARENA_HALF - WALL_THICK),       # Kammer west
        (-ALCOVE_X - 0.15, ALCOVE_X + 0.15, ALCOVE_Y_FAR - 0.15, ALCOVE_Y_FAR),      # Kammer süd
        (1.7, 3.3, 2.55, 3.45),                                                      # Tisch
        (-1.85, -1.15, 1.85, 2.55),                                                  # crate_1
        (-0.9, -0.3, 2.3, 2.9),                                                      # crate_2
    ]


def box_colliders(world):
    boxes = static_boxes()
    if not world.door_open:
        boxes.append((-DOOR_HALF_WIDTH, DOOR_HALF_WIDTH, DOOR_Y - 0.15, DOOR_Y + 0.15))
    return [("box",) + tuple(b) for b in boxes]


def circle_colliders(world):
    cols = [("circle", 5.0, 6.0, 0.35)]  # Baumstamm
    for name, b in world.balls.items():
        if b["support"] == "ground":
            cols.append(("circle", b["x"], b["y"], BALL_RADIUS))
    return cols


def all_colliders(world):
    return box_colliders(world) + circle_colliders(world)


class World:
    """Veränderlicher Weltzustand (Bälle, Tür, Statistik)."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.balls = {}
        for n in BALL_NAMES:
            x, y = OBJECTS[n]["pos"]
            self.balls[n] = {"x": x, "y": y, "z": BALL_RADIUS, "support": "ground"}
        self.held = None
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
            "balls": self.balls, "held": self.held, "door_open": self.door_open,
            "moved_total": self.moved_total, "collided_ticks": self.collided_ticks,
            "max_spawn_dist": self.max_spawn_dist,
            "ticks": self.ticks, "visited_cells": sorted(self.visited_cells),
        })

    def restore(self, d):
        self.balls = copy.deepcopy(d["balls"])
        self.held = d["held"]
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
            closed = World()
            closed.door_open = False
            cols = all_colliders(closed)
            for ix in range(-12, 12):
                for iy in range(-12, 12):
                    if not G.circle_blocked(ix + 0.5, iy + 0.5, CHAR_RADIUS, cols):
                        cells.add((ix, iy))
            self._reachable = cells
        return self._reachable

    def coverage(self):
        reach = self.reachable_cells()
        return len(self.visited_cells & reach) / max(1, len(reach))

    # --- Prädikate ---
    def predicate(self, name, transcript=""):
        if name == "ball_auf_tisch":
            b = self.balls["red_ball"]
            return (self.held is None and b["support"] == "table"
                    and TABLE_TOP["x"][0] <= b["x"] <= TABLE_TOP["x"][1]
                    and TABLE_TOP["y"][0] <= b["y"] <= TABLE_TOP["y"][1])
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
    import math
    from . import geometry as G
    cols = all_colliders(world)

    def ok(x, y):
        return not G.circle_blocked(x, y, CHAR_RADIUS, cols)

    pts = []
    if name == "table":
        cx, cy = OBJECTS["table"]["pos"]
        hx, hy = 0.8, 0.45
        off = PLACE_DIST - 0.02   # 2 cm näher an die Platte → Ablagepunkt (0,6 m voraus) sicher auf dem Tisch
        pts = [(cx, cy - hy - off, 0.0), (cx, cy + hy + off, 180.0),
               (cx - hx - off, cy, 90.0), (cx + hx + off, cy, -90.0)]
    elif name == "door":
        pts = [(0.0, DOOR_Y + 0.9, 180.0)]
    elif name in BALL_NAMES:
        b = world.balls[name]
        cx, cy = b["x"], b["y"]
        if b["support"] == "table":
            return target_points("table", world)
        for k in range(8):
            a = math.radians(k * 45.0)
            x, y = cx + math.sin(a) * 0.55, cy + math.cos(a) * 0.55
            pts.append((x, y, math.degrees(math.atan2(cx - x, cy - y))))
    else:
        o = OBJECTS[name]
        cx, cy = o["pos"]
        r = max(o.get("size", (0.6, 0.6, 0))[0], o.get("radius", 0.35)) / 2.0 + 0.65
        for k in range(8):
            a = math.radians(k * 45.0)
            x, y = cx + math.sin(a) * r, cy + math.cos(a) * r
            pts.append((x, y, math.degrees(math.atan2(cx - x, cy - y))))
    return [(round(x, 3), round(y, 3), float(yaw)) for (x, y, yaw) in pts if ok(x, y)]


def find_path(world, start, goal, cell=0.5, max_expand=4000):
    """A*-Pfad auf 0,5-m-Raster (8 Nachbarn, kein Ecken-Schneiden).

    Rückgabe: Liste (x, y) ab dem Startpunkt bis genau goal, oder None."""
    import heapq
    import math
    from . import geometry as G

    cols = all_colliders(world)
    lim = ARENA_HALF - 0.3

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
    import math
    from . import geometry as G
    d = math.hypot(x1 - x0, y1 - y0)
    n = max(1, int(d / 0.15))
    for k in range(1, n + 1):
        t = k / n
        if G.circle_blocked(x0 + (x1 - x0) * t, y0 + (y1 - y0) * t, CHAR_RADIUS, cols):
            return False
    return True
