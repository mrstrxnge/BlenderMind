"""Lokale Erkundung. Kein Blender, kein LLM, keine Änderung an der Welt."""
import math


def pick_goal(nav, x, y, visited, cell_of, excluded):
    # Cache only center geometry for the last pose. Walkability, visits and
    # temporary exclusions are read again even when the resident stays still.
    key = (x, y, nav.step, getattr(nav, "x0", None), getattr(nav, "y0", None))
    cached = getattr(nav, "_goal_geometry", None)
    if cached is not None and cached[0] == key:
        candidates = cached[1]
    else:
        i0, j0 = nav.ij(x, y)
        radius = math.ceil(8 / nav.step)
        if cached is not None:
            nav._goal_geometry = cached = None
        candidates = []
        left, right = i0-radius, i0+radius+1
        bottom, top = j0-radius, j0+radius+1
        if hasattr(nav, "w") and hasattr(nav, "h"):
            left, right = max(0,left), min(nav.w,right)
            bottom, top = max(0,bottom), min(nav.h,top)
        for i in range(left, right):
            for j in range(bottom, top):
                tx, ty = nav.center(i, j)
                d = math.hypot(tx - x, ty - y)
                if 2 <= d <= 8:
                    candidates.append((abs(d - 4), tx, ty, i, j))
        candidates.sort()
        if len(candidates) <= 4096 and hasattr(nav, "__dict__"):
            nav._goal_geometry = (key, candidates)
    seen = set()
    for _, tx, ty, i, j in candidates:
        if not nav.ok(i, j):
            continue
        cell = cell_of(tx, ty)
        if cell in visited or cell in excluded:
            continue
        if cell in seen:
            continue
        if len(seen) == 12:
            break
        seen.add(cell)
        path = nav.path(x, y, tx, ty, max_nodes=2500)
        if path:
            length = sum(math.dist(a, b) for a, b in zip([(x, y)] + path, path))
            if length <= 12:
                return tx, ty, length
    return None


def choose(v, goal, repeats, bonus=0.0):
    rest = max(v["muedigkeit"], v["ruhe"]) - .1 * min(repeats, 3)
    explore = v["neugier"] - .02 * goal[2] + bonus if goal else -math.inf
    if max(rest, explore) < .45:
        return None
    # Mathematischer Gleichstand trotz binärer Gleitkommafehler.
    return "rest" if rest >= explore or math.isclose(rest, explore, abs_tol=1e-15, rel_tol=0) else "explore"


def action(goal=None):
    move = goal is not None
    a = dict(aktion="geh_zu" if move else "warten", dauer_s=3.0, richtung_grad=0,
             denken="", sagen="", motiv="erkunden" if move else "ruhen", notiz="", merk="", plan=[])
    if move:
        a.update(_ziel=goal, _tol=.5)
    return a


class Pilot:
    """Nur für die aktuelle Welt und Sitzung. Auftrag und Plan bleiben separat."""
    def __init__(self):
        self.excluded = {}
        self.completed = set()
        self.still = self.repeats = 0
        self.cancel()

    def cancel(self):
        self.goal = None
        self.goal_kind = "explore"
        self.model_goal = False
        self.failures = self.moves = 0
        self.rest_until = 0.0

    def candidate(self, nav, state, world, cell_of, tick):
        self.excluded = {c: end for c, end in self.excluded.items() if end > tick}
        args = nav, state.x, state.y, world.visited_cells, cell_of, self.completed.union(self.excluded)
        return pick_goal(*args) or frontier(*args)

    def select(self, v, candidate, bonus):
        if self.goal is None:
            goal = candidate()
            kind = choose(v, goal, self.repeats, bonus)
            if kind is None:
                return None
            if kind == "explore":
                self.goal = goal[:2]
        return action(self.goal)

    def record(self, source, result, tick, cell_of, end, *, model_goal=False):
        if source != "autopilot":
            self.model_goal = model_goal
            self.still = self.repeats = 0
            if not model_goal:
                self.cancel()
                return {}
        else:
            self.still += 1
        goal = self.goal
        kind = self.goal_kind
        initiated_by_model = self.model_goal
        if goal is None:
            self.repeats += 1
            self.rest_until = end
            status = "rest"
        else:
            self.repeats = 0
            self.moves += 1
            if result.get("arrived"):
                if kind == "revisit":
                    self.excluded[cell_of(*goal)] = tick + 40
                else:
                    self.completed.add(cell_of(*goal))
                status = "arrived"
                self.cancel()
            else:
                bad = any(result.get(k) for k in ("blocked", "stuck", "collided")) or result.get("moved_m", 0) < .05
                self.failures = self.failures + 1 if bad else 0
                status = "retry" if bad else "moving"
                if self.failures >= 2 or self.moves >= 6:
                    self.excluded[cell_of(*goal)] = tick + 10
                    self.cancel()
                    status = "aborted"
        return dict(auto_intent="rest" if goal is None else kind,
                    auto_goal_xy=goal, auto_result=status, auto_model_goal=initiated_by_model)


def frontier(nav, x, y, visited, cell_of, excluded):
    """Expand from known cells when the local sampler runs out of candidates."""
    fringe = set()
    for i, j in visited:
        if abs(i-x) > 16 or abs(j-y) > 16:
            continue
        for c in ((i-1,j),(i+1,j),(i,j-1),(i,j+1)):
            if c not in visited and c not in excluded:
                fringe.add(c)
    points = []
    for i,j in fringe:
        tx,ty = nav.center(*nav.ij(i+.5,j+.5))
        distance = math.hypot(tx-x,ty-y)
        if (2 <= distance <= 15 and nav.ok(*nav.ij(tx,ty))
                and cell_of(tx,ty) == (i,j)):
            points.append((distance,tx,ty))
    for _,tx,ty in sorted(points)[:6]:
        route = nav.path(x,y,tx,ty,max_nodes=2500)
        if route:
            length = sum(map(math.dist,route,route[1:]))
            if length <= 17:
                return tx,ty,length
    return None
