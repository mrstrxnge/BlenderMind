"""Weltdaten v6 „Creek Village": Kollider, Höhenkarte, Weltzustand — alles aus world/city.json. Kein bpy!

Objekte dienen der Orientierung. Es gibt keine festen Ziele: die KI sieht ihr Kamerabild (POV) und bewegt sich
frei (gehen/drehen/warten). Die Welt liefert nur Physik: Kollider, Kartenrand, Bodenhöhe.
Koordinaten: x nach Osten, y nach Norden. yaw in Grad, 0 = +y, 90 = +x.
"""
import copy
import json
import math
import os

_HERE = os.path.dirname(os.path.abspath(__file__))
# Welt-Ordner: von der App per BM_WORLD_DIR gesetzt (Karten-Startmenü), sonst ../world (Repo/Standard)
_WORLD_DIR = os.environ.get("BM_WORLD_DIR") or os.path.normpath(os.path.join(_HERE, "..", "world"))
_CITY_PATH = os.path.join(_WORLD_DIR, "city.json")
with open(_CITY_PATH, encoding="utf-8") as _f:
    CITY = json.load(_f)

# Kartenobjekte (Name, Position, Radius, Höhe) für "geh zu <Name>" — reine Geometrie, keine Aufgaben
_OBJ_PATH = os.path.join(_WORLD_DIR, "objekte.json")


def load_objects(path, *, strict=False):
    with open(path, encoding="utf-8") as f:
        objects = json.load(f)
    if strict:
        if not isinstance(objects,list) or not objects:
            raise ValueError("Empty or invalid object export")
        uuids = set()
        for obj in objects:
            if not isinstance(obj,dict) or not isinstance(obj.get("name"),str):
                raise ValueError("Invalid object")
            for key in ("x","y","r","h"):
                value = obj.get(key,0 if key in ("r","h") else None)
                if type(value) not in (int,float) or not math.isfinite(value):
                    raise ValueError("Invalid object geometry")
                if key in ("r","h") and value < 0:
                    raise ValueError("Invalid object extent")
            uid = obj.get("uuid")
            if uid is not None:
                if not isinstance(uid,str) or not uid or uid in uuids:
                    raise ValueError("Invalid or duplicate UUID")
                uuids.add(uid)
    ids = {o["id"] for o in objects if "id" in o}
    for obj in objects:
        if obj.get("parent_id") not in ids or obj.get("parent_id") == obj.get("id"):
            obj["parent_id"] = None
    return objects


try:
    OBJECTS = load_objects(_OBJ_PATH, strict=True)
    OBJECTS_READY = True
except Exception:  # noqa: BLE001
    OBJECTS = []
    OBJECTS_READY = False

_NAV = None


def nav_grid():
    """Navigationsraster (0,5 m, gecacht) aus Bounds + Blockern + Höhenkarte."""
    global _NAV
    if _NAV is None:
        from . import geometry as G
        from . import navgrid as NG
        import math as _m
        cols = all_colliders()
        # 0,5-m-Raster; sehr große Karten automatisch gröber (max ~420 Zellen/Achse)
        _longest = max(BOUNDS[1] - BOUNDS[0], BOUNDS[3] - BOUNDS[2])
        _step = 0.5 if _longest / 0.5 <= 420 else _m.ceil(_longest / 420.0 * 2) / 2.0
        _NAV = NG.build_grid(BOUNDS, cols, in_bounds, G.circle_blocked, CHAR_RADIUS + 0.02,
                             height_at_fn=height_at if _HEIGHTMAP else None, step=_step,
                             max_slope=0.55 * _step / 0.5)
    return _NAV

NAME = CITY.get("name", "Creek Village")
BOUNDS = tuple(CITY.get("bounds") or (-10.0, 10.0, -10.0, 10.0))
GROUND_Z = float(CITY.get("ground_z", 0.0))
_HEIGHTMAP = CITY.get("heightmap")
CHAR_RADIUS = .65 if (CITY.get("item_state") or {}).get("held") else .22
EYE_HEIGHT = 1.6
SPEED = 1.2
STEP_HZ = 30
SPAWN = tuple(CITY["spawn"])
MAX_DIST = 30.0
BLOCKERS = tuple(tuple(float(v) for v in b) for b in CITY.get("blockers", []))


def update_native_items(state, boxes, result):
    """Replace just the dynamic tail, invalidate both navigation and collider caches."""
    global BLOCKERS, CHAR_RADIUS, _NAV
    prior = CITY["item_state"]
    if (state.get("layout") != prior["layout"] or state["locations"].keys() != prior["locations"].keys()
            or not 1 <= len(state["locations"]) <= 16
            or bool(prior["held"]) != (result == "down")
            or (result == "up" and state["held"] not in prior["locations"])
            or (result == "down" and state["held"] is not None)
            or len(boxes) != len(prior["locations"])-int(result=="up")
            or any(len(b)!=4 or not all(type(v) in (int,float) and abs(v)<100000 for v in b)
                   or b[0]>=b[2] or b[1]>=b[3] for b in boxes)):
        raise ValueError("Invalid native collider update")
    CITY["item_state"] = state
    CITY["blockers"][CITY["item_base"]:] = boxes
    BLOCKERS = BLOCKERS[:CITY["item_base"]] + tuple(map(tuple,boxes))
    CHAR_RADIUS = .65 if state["held"] else .22
    _NAV = None


def in_bounds(x, y, margin=0.3):
    """Innerhalb der Kartenfläche (mit Randabstand margin)?"""
    margin = max(margin, CHAR_RADIUS) if CITY.get("item_state") else margin
    x0, x1, y0, y1 = BOUNDS
    return (x0 + margin) <= x <= (x1 - margin) and (y0 + margin) <= y <= (y1 - margin)


def height_at(x, y):
    """Bodenhöhe (bilinear aus der Höhenkarte; sonst ground_z). Für Figur/Kamera in Blender + App."""
    if CITY.get("native_version") == 1 and CITY.get("terrain"):
        from .native_terrain import ground
        return ground(CITY, x, y)
    hm = _HEIGHTMAP
    if not hm:
        return GROUND_Z
    fx = (x - hm["x0"]) / hm["step"] - 0.5
    fy = (y - hm["y0"]) / hm["step"] - 0.5
    w, h = hm["w"], hm["h"]
    z = hm["z"]
    i0, j0 = math.floor(fx), math.floor(fy)
    if 0 <= i0 < w-1 and 0 <= j0 < h-1:
        i1, j1 = i0+1, j0+1
        tx, ty = fx-i0, fy-j0
    else:
        i1 = min(w-1, max(0, i0+1))
        j1 = min(h-1, max(0, j0+1))
        i0 = min(w-1, max(0, i0))
        j0 = min(h-1, max(0, j0))
        tx = min(1., max(0., fx-i0))
        ty = min(1., max(0., fy-j0))

    def v(j, i):
        val = z[j][i]
        return val if isinstance(val, (int, float)) and val > -50 else GROUND_Z

    a = v(j0, i0) * (1 - tx) + v(j0, i1) * tx
    b = v(j1, i0) * (1 - tx) + v(j1, i1) * tx
    return a * (1 - ty) + b * ty


def cell_of(x, y):
    """Rasterzelle (1 m) für die Abdeckungs-Statistik."""
    return int(math.floor(x)), int(math.floor(y))


def static_boxes():
    """Achsenparallele Boxen (xmin, ymin, xmax, ymax) der festen Welt (Häuser, Wasser, Hänge …)."""
    return list(BLOCKERS)


def box_colliders(world=None):
    return [("box", b[0], b[2], b[1], b[3]) for b in BLOCKERS]


_INDEX = None
_INDEX_SOURCE = None


def all_colliders(world=None):
    global _INDEX, _INDEX_SOURCE
    from . import geometry as G
    if BLOCKERS is not _INDEX_SOURCE or not isinstance(BLOCKERS, tuple):
        _INDEX = G.ColliderIndex(box_colliders())
        _INDEX_SOURCE = BLOCKERS
    return _INDEX


class World:
    """Veränderlicher Weltzustand (Statistik, besuchte Zellen). Keine Objekte, keine Bälle."""

    def __init__(self):
        self.reset()

    def reset(self):
        self.moved_total = 0.0
        self.max_spawn_dist = 0.0
        self.collided_ticks = 0
        self.ticks = 0
        self.visited_cells = set()
        self._reachable = None

    def snapshot(self):
        return copy.deepcopy({
            "moved_total": self.moved_total, "collided_ticks": self.collided_ticks,
            "max_spawn_dist": self.max_spawn_dist,
            "ticks": self.ticks, "visited_cells": sorted(self.visited_cells),
        })

    def restore(self, d):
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
            x0, x1, y0, y1 = BOUNDS
            for ix in range(int(math.floor(x0)), int(math.ceil(x1))):
                for iy in range(int(math.floor(y0)), int(math.ceil(y1))):
                    if in_bounds(ix + 0.5, iy + 0.5, CHAR_RADIUS) and not G.circle_blocked(ix + 0.5, iy + 0.5, CHAR_RADIUS, cols):
                        cells.add((ix, iy))
            self._reachable = cells
        return self._reachable

    def coverage(self):
        reach = self.reachable_cells()
        return len(self.visited_cells & reach) / max(1, len(reach))

    # --- Prädikat ---
    def predicate(self, name, transcript=""):
        if name == "freilauf":
            collision_ratio = self.collided_ticks / max(1, self.ticks)
            cells = len(self.visited_cells & self.reachable_cells())
            return (self.moved_total >= 25.0 and collision_ratio < 0.2
                    and cells >= 10 and self.max_spawn_dist >= 8.0)
        raise KeyError(f"unbekanntes Prädikat: {name}")
