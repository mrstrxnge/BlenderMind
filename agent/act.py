"""Aktionsausführung: Kinematik, Kollision, freies Laufen. Kein bpy, keine Zielobjekte.

Aktionen (alle selbstgewählt, nichts vorgegeben): gehen (vorwärts/rückwärts/seitlich relativ
zum Blick), drehen, warten.
"""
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


def _walk(state, world, richtung_grad, dauer_s):
    import math
    n = max(1, int(round(dauer_s * W.STEP_HZ)))
    step = W.SPEED * dauer_s / n
    dx, dy = _fwd(state.yaw + richtung_grad)
    colliders = W.all_colliders(world)
    moved = 0.0
    collided = False
    for _ in range(n):
        nx, ny = state.x + dx * step, state.y + dy * step
        if not W.in_bounds(nx, ny, 0.35) or G.circle_blocked(nx, ny, W.CHAR_RADIUS, colliders):
            collided = True
            break
        state.x, state.y = nx, ny
        moved += step
        world.visited_cells.add(W.cell_of(nx, ny))
        world.max_spawn_dist = max(world.max_spawn_dist, math.hypot(nx - W.SPAWN[0], ny - W.SPAWN[1]))
    world.moved_total += moved
    if collided:
        world.collided_ticks += 1
        msg = f"gehen {dauer_s:.1f} s → {moved:.1f} m gelaufen, gegen Hindernis gestoppt"
    else:
        msg = f"gehen {dauer_s:.1f} s → {moved:.1f} m gelaufen, nicht kollidiert"
    return {"moved_m": round(moved, 3), "collided": collided, "message": msg}


def apply_action(state, world, action):
    """Eine validierte Aktion ausführen. Rückgabe: {moved_m, collided, message}."""
    akt = action.get("aktion", "warten")
    richtung = float(action.get("richtung_grad") or 0)
    dauer = min(3.0, max(0.25, float(action.get("dauer_s") or 1.0)))

    if akt == "gehen":
        return _walk(state, world, richtung, dauer)
    if akt == "zu_beobachter":
        import math
        obs = action.get("_obs")
        if not obs:
            return {"moved_m": 0.0, "collided": False, "message": "Beobachter gerade nicht erreichbar – bleibt stehen."}
        dx = float(obs["x"]) - state.x
        dy = float(obs["y"]) - state.y
        dist = math.hypot(dx, dy)
        if dist <= 1.2:
            if dist > 1e-6:
                state.yaw = normalize_yaw(math.degrees(math.atan2(dx, dy)))
            return {"moved_m": 0.0, "collided": False, "message": f"Beim Beobachter angekommen ({dist:.1f} m)."}
        state.yaw = normalize_yaw(math.degrees(math.atan2(dx, dy)))
        n = max(1, int(round(dauer * W.STEP_HZ)))
        step = W.SPEED * dauer / n
        colliders = W.all_colliders(world)
        moved = 0.0
        collided = False
        for _ in range(n):
            dx, dy = float(obs["x"]) - state.x, float(obs["y"]) - state.y
            dn = math.hypot(dx, dy)
            if dn <= 1.2:
                break
            ux, uy = dx / dn, dy / dn
            nx, ny = state.x + ux * step, state.y + uy * step
            if not W.in_bounds(nx, ny, 0.35) or G.circle_blocked(nx, ny, W.CHAR_RADIUS, colliders):
                collided = True
                break
            state.x, state.y = nx, ny
            moved += step
            world.visited_cells.add(W.cell_of(nx, ny))
            world.max_spawn_dist = max(world.max_spawn_dist, math.hypot(nx - W.SPAWN[0], ny - W.SPAWN[1]))
        world.moved_total += moved
        if collided:
            world.collided_ticks += 1
        dx, dy = float(obs["x"]) - state.x, float(obs["y"]) - state.y
        dn = math.hypot(dx, dy)
        if dn > 1e-6:
            state.yaw = normalize_yaw(math.degrees(math.atan2(dx, dy)))
        if collided:
            msg = f"zu Beobachter: {moved:.1f} m gelaufen, gegen Hindernis gestoppt (noch {dn:.1f} m)."
        elif dn <= 1.2:
            msg = f"Beim Beobachter angekommen ({dn:.1f} m)."
        else:
            msg = f"zu Beobachter: {moved:.1f} m gelaufen, noch {dn:.1f} m — weiter mit zu_beobachter."
        return {"moved_m": round(moved, 3), "collided": collided, "message": msg}
    if akt == "drehen":
        state.yaw = normalize_yaw(state.yaw + richtung)
        return {"moved_m": 0.0, "collided": False, "message": f"gedreht auf {state.yaw:.0f}°."}
    return {"moved_m": 0.0, "collided": False, "message": "gewartet."}
