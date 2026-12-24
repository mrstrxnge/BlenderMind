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


NAV_MAX_M = 9.0


def _navigate(state, world, ziel):
    """Läuft automatisch zum Zielobjekt (A*-Pfad, max. NAV_MAX_M Meter pro Schritt)."""
    import math
    if ziel not in W.OBJECTS:
        return {"moved_m": 0.0, "collided": False,
                "message": "gehe_nach braucht ziel: red_ball, blue_ball, table, crate_1, crate_2, tree oder door."}
    disp = W.DISPLAY_NAMES[ziel]
    targets = W.target_points(ziel, world)
    if not targets:
        return {"moved_m": 0.0, "collided": False, "message": f"Kein freier Platz bei {disp} gefunden."}
    for (tx, ty, tyaw) in targets:
        if math.hypot(tx - state.x, ty - state.y) <= 0.15:
            state.yaw = tyaw
            return {"moved_m": 0.0, "collided": False, "message": f"Du stehst schon bei {disp}."}
    best = None
    for (tx, ty, tyaw) in targets:
        path = W.find_path(world, (state.x, state.y), (tx, ty))
        if not path:
            continue
        length = 0.0
        px, py = state.x, state.y
        for (qx, qy) in path:
            length += math.hypot(qx - px, qy - py)
            px, py = qx, qy
        if best is None or length < best[0]:
            best = (length, path, tyaw)
    if best is None:
        return {"moved_m": 0.0, "collided": False, "message": f"Kein Weg zu {disp} gefunden."}
    _, path, tyaw = best
    colliders = W.all_colliders(world)
    waypoints = [(state.x, state.y, state.yaw)]
    moved = 0.0
    collided = False
    px, py = state.x, state.y
    remaining = 0.0
    for (qx, qy) in path:
        seg = math.hypot(qx - px, qy - py)
        if seg < 1e-9:
            continue
        if moved >= NAV_MAX_M - 1e-9:
            remaining += seg
            continue
        limit = min(seg, NAV_MAX_M - moved)
        steps = max(1, int(math.ceil(limit / 0.15)))
        dx, dy = (qx - px) / seg, (qy - py) / seg
        wx, wy = px, py
        for _ in range(steps):
            st = limit / steps
            nx, ny = state.x + dx * st, state.y + dy * st
            if G.circle_blocked(nx, ny, W.CHAR_RADIUS, colliders):
                collided = True
                break
            state.x, state.y = nx, ny
            wx, wy = nx, ny
            moved += st
            world.visited_cells.add((int((nx + 12.0) // 1) - 12, int((ny + 12.0) // 1) - 12))
            world.max_spawn_dist = max(world.max_spawn_dist, math.hypot(nx - W.SPAWN[0], ny - W.SPAWN[1]))
        if collided:
            remaining += math.hypot(qx - state.x, qy - state.y)
            break
        state.yaw = normalize_yaw(math.degrees(math.atan2(dx, dy)))
        waypoints.append((state.x, state.y, state.yaw))
        remaining += seg - limit
        px, py = qx, qy
    world.moved_total += moved
    if collided:
        world.collided_ticks += 1
    arrived = remaining <= 0.2 and not collided
    if arrived:
        state.yaw = tyaw
        waypoints.append((state.x, state.y, tyaw))
        msg = f"Bei {disp} angekommen ({moved:.1f} m gelaufen)."
    else:
        msg = f"Zu {disp} gelaufen: {moved:.1f} m, noch etwa {remaining:.1f} m — mit gehe_nach weiter."
    return {"moved_m": round(moved, 3), "collided": collided, "message": msg,
            "path": waypoints if moved > 0 else None}


def apply_action(state, world, action):
    """Eine validierte Aktion ausführen. Rückgabe: {moved_m, collided, message}."""
    akt = action.get("aktion", "warten")
    richtung = float(action.get("richtung_grad") or 0)
    dauer = min(3.0, max(0.25, float(action.get("dauer_s") or 1.0)))
    ziel = action.get("ziel")

    if akt == "gehen":
        return _walk(state, world, richtung, dauer)
    if akt == "gehe_nach":
        return _navigate(state, world, ziel)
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
