"""Aktionsausführung: Kinematik, Kollision, Greifen/Ablegen/Tür. Kein bpy."""
from dataclasses import dataclass

from . import geometry as G
from . import worlddata as W


def normalize_yaw(a):
    """Winkel auf [-180, 180) bringen."""
    return (a + 180.0) % 360.0 - 180.0


@dataclass
class CharState:
    x: float = W.SPAWN[0]
    y: float = W.SPAWN[1]
    yaw: float = W.SPAWN[2]  # 0 = Norden (+y), 90 = Osten (+x)


def _fwd(yaw):
    import math
    a = math.radians(yaw)
    return math.sin(a), math.cos(a)


def _held_name(world):
    return W.DISPLAY_NAMES.get(world.held, world.held) if world.held else None


def _walk(state, world, richtung_grad, dauer_s):
    n = max(1, int(round(dauer_s * W.STEP_HZ)))
    step = W.SPEED * dauer_s / n
    dx, dy = _fwd(state.yaw + richtung_grad)
    colliders = W.all_colliders(world)
    moved = 0.0
    collided = False
    for _ in range(n):
        nx, ny = state.x + dx * step, state.y + dy * step
        if G.circle_blocked(nx, ny, W.CHAR_RADIUS, colliders):
            collided = True
            break
        state.x, state.y = nx, ny
        moved += step
        world.visited_cells.add((int((nx + 12.0) // 1) - 12, int((ny + 12.0) // 1) - 12))
        from math import hypot
        world.max_spawn_dist = max(world.max_spawn_dist, hypot(nx - W.SPAWN[0], ny - W.SPAWN[1]))
    world.moved_total += moved
    if collided:
        world.collided_ticks += 1
    if collided:
        msg = f"gehen {dauer_s:.1f} s → {moved:.1f} m gelaufen, gegen Hindernis gestoppt"
    else:
        msg = f"gehen {dauer_s:.1f} s → {moved:.1f} m gelaufen, nicht kollidiert"
    return {"moved_m": round(moved, 3), "collided": collided, "message": msg}


def _grab(state, world, ziel):
    if world.held:
        return {"moved_m": 0.0, "collided": False,
                "message": f"Du hältst bereits {_held_name(world)} — erst ablegen."}
    best, best_d = None, None
    for name, b in world.balls.items():
        if b["support"] not in ("ground", "table"):
            continue
        if ziel in W.BALL_NAMES and name != ziel:
            continue
        d = ((b["x"] - state.x) ** 2 + (b["y"] - state.y) ** 2) ** 0.5
        if d <= W.REACH + 1e-6 and (best_d is None or d < best_d):
            best, best_d = name, d
    if best is None:
        hint = f" ({W.DISPLAY_NAMES[ziel]} ist nicht in Reichweite)" if ziel in W.DISPLAY_NAMES else ""
        return {"moved_m": 0.0, "collided": False,
                "message": f"Nichts in Reichweite zum Greifen (max. 1.0 m){hint}."}
    world.held = best
    world.balls[best]["support"] = "held"
    return {"moved_m": 0.0, "collided": False, "message": f"{W.DISPLAY_NAMES[best]} gegriffen."}


def _place(state, world, ziel=None):
    if not world.held:
        return {"moved_m": 0.0, "collided": False, "message": "Du hältst nichts zum Ablegen."}
    name = world.held
    ball = world.balls[name]
    dx, dy = _fwd(state.yaw)
    px, py = state.x + dx * W.PLACE_DIST, state.y + dy * W.PLACE_DIST
    on_table = W.TABLE_TOP["x"][0] <= px <= W.TABLE_TOP["x"][1] and W.TABLE_TOP["y"][0] <= py <= W.TABLE_TOP["y"][1]
    if ziel == "table" and not on_table:
        return {"moved_m": 0.0, "collided": False,
                "message": ("Nicht abgelegt: Der Tisch ist nicht direkt vor dir. Du legst nur 0,6 m voraus ab — "
                            "stell dich 0,6 m vor den Tisch (er muss im Bild vor dir sein) und wähle dann ablegen.")}
    if on_table:
        ball.update(x=px, y=py, z=W.TABLE_TOP["z"] + W.BALL_RADIUS, support="table")
        world.held = None
        return {"moved_m": 0.0, "collided": False,
                "message": f"{W.DISPLAY_NAMES[name]} auf dem Tisch abgelegt."}
    colliders = W.all_colliders(world)  # enthält den getragenen Ball nicht
    if G.circle_blocked(px, py, W.BALL_RADIUS, colliders):
        return {"moved_m": 0.0, "collided": False,
                "message": "Kein Platz zum Ablegen — dort ist ein Hindernis. Erst woanders hinstellen."}
    ball.update(x=px, y=py, z=W.BALL_RADIUS, support="ground")
    world.held = None
    return {"moved_m": 0.0, "collided": False,
            "message": f"{W.DISPLAY_NAMES[name]} auf dem Boden abgelegt."}


def _open_door(state, world):
    if world.door_open:
        return {"moved_m": 0.0, "collided": False, "message": "Tür ist schon offen."}
    nx = min(max(state.x, -W.DOOR_HALF_WIDTH), W.DOOR_HALF_WIDTH)
    d = ((state.x - nx) ** 2 + (state.y - W.DOOR_Y) ** 2) ** 0.5
    if d <= W.DOOR_REACH:
        world.door_open = True
        return {"moved_m": 0.0, "collided": False, "message": "Tür geöffnet."}
    return {"moved_m": 0.0, "collided": False, "message": "Keine Tür in Reichweite (max. 1.5 m)."}


def apply_action(state, world, action):
    """Eine validierte Aktion ausführen. Rückgabe: {moved_m, collided, message}."""
    akt = action.get("aktion", "warten")
    richtung = float(action.get("richtung_grad") or 0)
    dauer = min(3.0, max(0.25, float(action.get("dauer_s") or 1.0)))
    ziel = action.get("ziel")

    if akt == "gehen":
        return _walk(state, world, richtung, dauer)
    if akt == "drehen":
        state.yaw = normalize_yaw(state.yaw + richtung)
        return {"moved_m": 0.0, "collided": False, "message": f"gedreht auf {state.yaw:.0f}°."}
    if akt == "greifen":
        return _grab(state, world, ziel)
    if akt == "ablegen":
        return _place(state, world, ziel)
    if akt == "oeffnen":
        return _open_door(state, world)
    return {"moved_m": 0.0, "collided": False, "message": "gewartet."}
