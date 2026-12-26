"""Navigationsraster + A* (pur, kein bpy): begehbare Zellen aus der Welt, kürzester Weg.

Raster: STEP (0,5 m) über BOUNDS; Zelle begehbar, wenn in_bounds(margin), Kreis (CHAR_RADIUS) frei
von Blockern und die Bodenhöhe (Höhenkarte) zu den Nachbarn keine zu große Stufe hat.
"""
import heapq
import math

SQRT2 = math.sqrt(2.0)
_NEIGHBORS = ((1,0,1.), (-1,0,1.), (0,1,1.), (0,-1,1.),
              (1,1,SQRT2), (1,-1,SQRT2), (-1,1,SQRT2), (-1,-1,SQRT2))


class NavGrid:
    def __init__(self, x0, y0, step, w, h, walk):
        self.x0, self.y0, self.step, self.w, self.h = float(x0), float(y0), float(step), int(w), int(h)
        self.walk = walk                     # bytearray(w*h): 1 = begehbar

    # --- Zellen ---
    def ij(self, x, y):
        return int(math.floor((x - self.x0) / self.step)), int(math.floor((y - self.y0) / self.step))

    def center(self, i, j):
        return self.x0 + (i + 0.5) * self.step, self.y0 + (j + 0.5) * self.step

    def ok(self, i, j):
        return 0 <= i < self.w and 0 <= j < self.h and self.walk[j * self.w + i] == 1

    def nearest_cell(self, i, j, max_r=8.0):
        """Nächste begehbare Zelle (Ring-Suche) oder None."""
        if self.ok(i, j):
            return i, j
        rmax = int(math.ceil(max_r / self.step))
        for r in range(1, rmax + 1):
            best = None
            for di in range(-r, r + 1):
                for dj in (-r, r) if abs(di) != r else range(-r, r + 1):
                    ii, jj = i + di, j + dj
                    if self.ok(ii, jj):
                        cx, cy = self.center(ii, jj)
                        tx, ty = self.center(i, j)
                        d = (cx - tx) ** 2 + (cy - ty) ** 2
                        if best is None or d < best[0]:
                            best = (d, ii, jj)
            if best is not None:
                return best[1], best[2]
        return None

    def nearest(self, x, y, max_r=6.0):
        """Begehbares Plätzchen (Zellmitte) nahe (x, y) innerhalb max_r oder None."""
        i, j = self.ij(x, y)
        c = self.nearest_cell(i, j, max_r=max_r + self.step)
        if c is None:
            return None
        cx, cy = self.center(*c)
        if math.hypot(cx - x, cy - y) > max_r + 1e-6:
            return None
        return cx, cy

    # --- A* ---
    def path(self, sx, sy, tx, ty, max_nodes=150000):
        """Weg als Liste von (x, y)-Punkten (Start → Ziel) oder None, wenn unerreichbar."""
        si, sj = self.ij(sx, sy)
        ti, tj = self.ij(tx, ty)
        cs = self.nearest_cell(si, sj, 3.0)
        ct = self.nearest_cell(ti, tj, 6.0)
        if cs is None or ct is None:
            return None
        si, sj = cs
        ti, tj = ct
        if (si, sj) == (ti, tj):
            return [(float(sx), float(sy)), self.center(ti, tj)]

        W = self.w
        start = sj * W + si
        goal = tj * W + ti

        def h(i, j):
            dx = abs(i - ti)
            dy = abs(j - tj)
            return (dx + dy) + (SQRT2 - 2.0) * min(dx, dy)

        g = {start: 0.0}
        came = {}
        heap = [(h(si, sj), 0.0, sj * W + si)]
        walk, height = self.walk, self.h
        closed = set()
        expanded = 0
        ok = self.ok
        while heap:
            _f, _gcur, cur = heapq.heappop(heap)
            if cur in closed:
                continue
            closed.add(cur)
            expanded += 1
            if cur == goal:
                break
            if expanded > max_nodes:
                return None
            cj, ci = divmod(cur, W)
            current_cost = g[cur]
            for dj, di, cost in _NEIGHBORS:
                ni, nj = ci + di, cj + dj
                if not (0 <= ni < W and 0 <= nj < height):
                    continue
                nidx = nj * W + ni
                if walk[nidx] != 1:
                    continue
                # Both adjacent cardinal cells must be clear for a diagonal.
                if dj and di and (walk[cur+di] != 1 or walk[nidx-di] != 1):
                    continue
                ng = current_cost + cost
                if ng < g.get(nidx, 1e18):
                    g[nidx] = ng
                    came[nidx] = cur
                    heapq.heappush(heap, (ng + h(ni, nj), ng, nidx))
        if goal not in came and start != goal:
            return None
        # Weg rekonstruieren
        cells = [goal]
        cur = goal
        while cur != start:
            cur = came[cur]
            cells.append(cur)
        cells.reverse()
        pts = [(float(sx), float(sy))] if ok(si, sj) and self.ij(sx, sy) == (si, sj) else []
        pts += [self.center(idx % W, idx // W) for idx in cells]
        # Zielpunkt exakt anhängen, wenn er in einer begehbaren Zelle liegt
        if self.ij(tx, ty) == (ti, tj) and not any((abs(tx - p[0]) < 1e-6 and abs(ty - p[1]) < 1e-6) for p in pts):
            pts.append((float(tx), float(ty)))
        return pts


def build_grid(bounds, colliders, in_bounds_fn, circle_blocked_fn, radius, height_at_fn=None,
               step=0.5, margin=0.35, max_slope=0.55):
    """Raster über bounds (-Kollisionen + Höhenkarte) bauen und als NavGrid liefern."""
    x0, x1, y0, y1 = bounds
    w = max(1, int(round((x1 - x0) / step)))
    h = max(1, int(round((y1 - y0) / step)))
    walk = bytearray(w * h)

    def hgt(x, y):
        if height_at_fn is None:
            return 0.0
        try:
            return float(height_at_fn(x, y))
        except Exception:  # noqa: BLE001
            return -99.0

    for j in range(h):
        cy = y0 + (j + 0.5) * step
        for i in range(w):
            cx = x0 + (i + 0.5) * step
            if not in_bounds_fn(cx, cy, margin):
                continue
            if circle_blocked_fn(cx, cy, radius, colliders):
                continue
            if height_at_fn is not None:
                z = hgt(cx, cy)
                if z <= -50.0:
                    continue
                if (abs(hgt(cx + step, cy) - z) > max_slope and abs(hgt(cx - step, cy) - z) > max_slope
                        and abs(hgt(cx, cy + step) - z) > max_slope and abs(hgt(cx, cy - step) - z) > max_slope):
                    continue
            walk[j * w + i] = 1
    return NavGrid(x0, y0, step, w, h, walk)
