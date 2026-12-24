"""Welt-Layout als gemeinsame Quelle: Blender-Szene (world.blend) und SceneKit-Game-Fenster
(App) entstehen beide hieraus. Kein bpy.

Koordinaten: Blender (x ost, y nord, z hoch). SceneKit-Abbildung: (x, y, z) -> (x, z, -y).
Primitives mit "group":"char" stehen in lokalen Koordinaten relativ zum Charakter (Füße = Ursprung).
Die Tür ist nicht in primitives(): sie steht in dynamic().door (Scharnier!).
"""
import math

from . import worlddata as W

COLORS = {
    "grass": [0.30, 0.42, 0.22],
    "path": [0.52, 0.47, 0.38],
    "wall": [0.78, 0.74, 0.66],
    "wood": [0.45, 0.30, 0.15],
    "crate": [0.60, 0.42, 0.20],
    "trunk": [0.25, 0.16, 0.08],
    "crown": [0.10, 0.36, 0.10],
    "body": [0.75, 0.80, 0.88],
    "eye": [0.02, 0.02, 0.02],
    "door": [0.36, 0.22, 0.10],
    "ball_red": [0.85, 0.05, 0.05],
    "ball_blue": [0.05, 0.15, 0.80],
}


def _box(name, center, size, color, rot_z_deg=0.0, group=None):
    d = {"kind": "box", "name": name, "center": list(center), "size": list(size), "color": color}
    if rot_z_deg:
        d["rot_z_deg"] = rot_z_deg
    if group:
        d["group"] = group
    return d


def _sphere(name, center, radius, color, group=None):
    d = {"kind": "sphere", "name": name, "center": list(center), "radius": radius, "color": color}
    if group:
        d["group"] = group
    return d


def _cyl(name, center, radius, height, color, group=None):
    d = {"kind": "cylinder", "name": name, "center": list(center), "radius": radius, "height": height, "color": color}
    if group:
        d["group"] = group
    return d


def primitives():
    """Alle sichtbaren Teile der Welt (ohne Tür, ohne Licht/Kameras)."""
    prims = []
    half, thick, h, dw = W.ARENA_HALF, W.WALL_THICK, W.WALL_HEIGHT, W.DOOR_HALF_WIDTH

    # Boden + Weg
    prims.append(_box("floor", (0.0, 0.0, -0.05), (44.0, 44.0, 0.1), COLORS["grass"]))
    prims.append(_box("path", (1.25, 0.5, 0.005), (1.2, 6.0, 0.012), COLORS["path"], rot_z_deg=-40.0))

    # Wände
    prims.append(_box("wall_n", (0.0, half + thick / 2, h / 2), (2 * half + thick, thick, h), COLORS["wall"]))
    prims.append(_box("wall_s_w", (-(half + dw) / 2, -half - thick / 2, h / 2),
                      (half - dw + thick / 2, thick, h), COLORS["wall"]))
    prims.append(_box("wall_s_o", ((half + dw) / 2, -half - thick / 2, h / 2),
                      (half - dw + thick / 2, thick, h), COLORS["wall"]))
    prims.append(_box("wall_s_oben", (0.0, -half - thick / 2, 2.6), (2 * dw, thick, 0.8), COLORS["wall"]))
    prims.append(_box("wall_e", (half + thick / 2, 0.0, h / 2), (thick, 2 * half + thick, h), COLORS["wall"]))
    prims.append(_box("wall_w", (-half - thick / 2, 0.0, h / 2), (thick, 2 * half + thick, h), COLORS["wall"]))

    # Kammer hinter der Tür
    ax, ay = W.ALCOVE_X, W.ALCOVE_Y_FAR
    cy, sy = (ay - half - thick) / 2, abs(half + thick + ay)   # 3.0 m lange Kammerwände
    prims.append(_box("alcove_o", (ax + 0.075, cy, h / 2), (0.15, sy, h), COLORS["wall"]))
    prims.append(_box("alcove_w", (-ax - 0.075, cy, h / 2), (0.15, sy, h), COLORS["wall"]))
    prims.append(_box("alcove_s", (0.0, ay - 0.075, h / 2), (2 * ax + 0.3, 0.15, h), COLORS["wall"]))

    # Tisch (Platte + 4 Beine; Oberkante 0.79)
    tx, ty = W.OBJECTS["table"]["pos"]
    prims.append(_box("table", (tx, ty, 0.75), (1.6, 0.9, 0.08), COLORS["wood"]))
    i = 0
    for sx in (-0.68, 0.68):
        for sy_ in (-0.33, 0.33):
            i += 1
            prims.append(_box(f"table_leg_{i}", (tx + sx, ty + sy_, 0.355), (0.08, 0.08, 0.71), COLORS["wood"]))

    # Kisten
    for name in ("crate_1", "crate_2"):
        o = W.OBJECTS[name]
        sx_, sy_, sz_ = o["size"]
        prims.append(_box(name, (o["pos"][0], o["pos"][1], sz_ / 2), (sx_, sy_, sz_), COLORS["crate"]))

    # Baum
    tree_x, tree_y = W.OBJECTS["tree"]["pos"]
    prims.append(_cyl("tree_trunk", (tree_x, tree_y, 1.3), 0.35, 2.6, COLORS["trunk"]))
    prims.append(_sphere("tree_crown", (tree_x, tree_y, 3.3), 1.4, COLORS["crown"]))
    prims.append(_sphere("tree_crown2", (tree_x + 0.6, tree_y - 0.4, 2.6), 0.9, COLORS["crown"]))

    # Bälle
    for name, key in (("red_ball", "ball_red"), ("blue_ball", "ball_blue")):
        px, py = W.OBJECTS[name]["pos"]
        prims.append(_sphere(name, (px, py, W.BALL_RADIUS), W.BALL_RADIUS, COLORS[key]))

    # Charakter (lokal, Blick nach +y)
    prims.append(_cyl("char_body", (0.0, 0.0, 0.85), 0.26, 1.3, COLORS["body"], group="char"))
    prims.append(_sphere("char_head", (0.0, 0.0, 1.5), 0.2, COLORS["body"], group="char"))
    prims.append(_sphere("char_eye_l", (-0.07, 0.19, 1.53), 0.035, COLORS["eye"], group="char"))
    prims.append(_sphere("char_eye_r", (0.07, 0.19, 1.53), 0.035, COLORS["eye"], group="char"))
    return prims


def dynamic():
    """Bewegliche/parametrische Teile: Tür (Scharnier), Bälle, Charakter, Auge."""
    dw = W.DOOR_HALF_WIDTH
    return {
        "balls": list(W.BALL_NAMES),
        "spawn": [W.SPAWN[0], W.SPAWN[1], W.SPAWN[2]],
        "char": {"radius": 0.26, "eye_height": W.EYE_HEIGHT, "height": 1.7},
        "door": {"hinge": [-dw, W.DOOR_Y, 1.1], "center": [0.0, W.DOOR_Y, 1.1],
                 "size": [2 * dw, 0.06, 2.2], "knob": [2 * dw - 0.15, -0.05, 0.0], "color": COLORS["door"]},
        "camera": {"pos": [0.0, 0.0, W.EYE_HEIGHT], "forward": [0.0, 0.26, W.EYE_HEIGHT],
                   "pitch_deg": -8.0, "lens_mm": 14.0, "sensor_mm": 36.0},
        "arena_half": W.ARENA_HALF,
        "wall_height": W.WALL_HEIGHT,
        "table_top": {"x": list(W.TABLE_TOP["x"]), "y": list(W.TABLE_TOP["y"]), "z": W.TABLE_TOP["z"]},
    }


def as_dict():
    return {"primitives": primitives(), "dynamic": dynamic()}
