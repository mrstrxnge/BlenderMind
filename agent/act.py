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
        if (not W.in_bounds(nx, ny, 0.35) or G.circle_blocked(nx, ny, W.CHAR_RADIUS, colliders)
                or (W.CITY.get("item_state") and
                    G.swept_box_hit(state.x,state.y,nx,ny,W.CHAR_RADIUS,colliders))):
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
        obs = action.get("_obs")
        if not obs:
            return {"moved_m": 0.0, "collided": False, "message": "Beobachter gerade nicht erreichbar – bleibt stehen."}
        a2 = dict(action, aktion="geh_zu", _ziel=(float(obs["x"]), float(obs["y"])), _tol=1.2)
        return apply_action(state, world, a2)
    if akt == "geh_zu":
        import math
        ziel = action.get("_ziel")
        if not ziel:
            return {"moved_m": 0.0, "collided": False, "blocked": True, "message": "Kein Ziel bekannt."}
        tx, ty = float(ziel[0]), float(ziel[1])
        tol = float(action.get("_tol") or 0.8)
        nav = W.nav_grid()
        near = nav.nearest(tx, ty, 8.0)
        if near is None:
            return {"moved_m": 0.0, "collided": False, "blocked": True, "message": "Ziel nicht erreichbar (kein Boden)."}
        ax, ay = near
        d0 = math.hypot(ax - state.x, ay - state.y)
        if d0 > 1e-6:
            state.yaw = normalize_yaw(math.degrees(math.atan2(ax - state.x, ay - state.y)))
        if d0 <= max(tol, nav.step):
            return {"moved_m": 0.0, "collided": False, "arrived": True, "remaining_m": round(d0, 2),
                    "message": f"Am Ziel angekommen ({d0:.1f} m)."}
        path = nav.path(state.x, state.y, ax, ay)
        if not path:
            return {"moved_m": 0.0, "collided": False, "blocked": True,
                    "message": "Kein Weg zum Ziel gefunden."}
        budget = W.SPEED * dauer
        colliders = W.all_colliders(world)
        x, y = state.x, state.y
        pts = [(x, y, state.yaw)]
        moved = 0.0
        idx = 1
        hit = False
        while idx < len(path):
            px, py = path[idx]
            dx, dy = px - x, py - y
            d = math.hypot(dx, dy)
            if d < 1e-6:
                idx += 1
                continue
            step = min(d, budget - moved)
            if step <= 1e-9:
                break
            x2, y2 = x + dx / d * step, y + dy / d * step
            # The nearest grid cell can be on the other side of a gap. Playback
            # travels the entire link from the real pose, not just the grid nodes.
            if (not W.in_bounds(x2, y2, 0.3) or G.circle_blocked(x2, y2, W.CHAR_RADIUS, colliders)
                    or (W.CITY.get("native_version") and
                        G.swept_box_hit(x, y, x2, y2, W.CHAR_RADIUS, colliders))):
                hit = True
                break
            yaw = normalize_yaw(math.degrees(math.atan2(dx, dy)))
            state.x, state.y, state.yaw = x2, y2, yaw
            pts.append((x2, y2, yaw))
            moved += step
            world.visited_cells.add(W.cell_of(x2, y2))
            world.max_spawn_dist = max(world.max_spawn_dist, math.hypot(x2 - W.SPAWN[0], y2 - W.SPAWN[1]))
            x, y = x2, y2
            if step < d - 1e-9:
                break
            idx += 1
        world.moved_total += moved
        dn = math.hypot(ax - state.x, ay - state.y)
        arrived = dn <= max(tol, nav.step)
        if arrived:
            msg = f"Am Ziel angekommen ({dn:.1f} m)."
        elif moved < 0.05:
            msg = "Komme nicht vom Fleck (Weg blockiert)."
        else:
            msg = f"{moved:.1f} m Richtung Ziel gelaufen, noch {dn:.1f} m."
        out = {"moved_m": round(moved, 3), "collided": bool(hit), "arrived": arrived,
               "stuck": (not arrived) and moved < 0.05, "remaining_m": round(dn, 2), "message": msg}
        if len(pts) >= 2:
            out["path"] = pts
        return out
    if akt == "drehen":
        state.yaw = normalize_yaw(state.yaw + richtung)
        return {"moved_m": 0.0, "collided": False, "message": f"gedreht auf {state.yaw:.0f}°."}
    return {"moved_m": 0.0, "collided": False, "message": "gewartet."}
