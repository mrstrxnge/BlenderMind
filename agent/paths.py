"""Bounded evidence of completed Live movements. No navigation or scene access."""
import heapq
import math
from collections import OrderedDict

LIMIT = 256


def xy(value):
    return (isinstance(value, (list, tuple)) and len(value) == 2
            and all(type(v) in (float, int) and abs(v) < 1e9 for v in value))


class Trail:
    def __init__(self, saved=None):
        self.nodes = OrderedDict()
        self.edges = set()
        self.serial = 0
        self.pending = None
        self.writable = saved is None
        if saved is None:
            return
        # Unknown versions and malformed caches stay untouched.
        try:
            if (saved["version"] != 1 or len(saved["nodes"]) > LIMIT
                    or len(saved["edges"]) > 2 * LIMIT):
                return
            serial = saved["serial"]
            if type(serial) is not int or not 0 <= serial < 10**18:
                return
            nodes = OrderedDict()
            for n, x, y in saved["nodes"]:
                if type(n) is not int or not 0 < n <= serial or n in nodes or not xy((x, y)):
                    return
                nodes[n] = (x, y)
            if len(set(nodes.values())) != len(nodes):
                return
            edges = set()
            for a, b in saved["edges"]:
                if (type(a) is not int or type(b) is not int or a >= b
                        or a not in nodes or b not in nodes):
                    return
                edges.add((a, b))
            if len(edges) > 2 * LIMIT:
                return
        except (KeyError, ValueError, TypeError):
            return
        self.nodes, self.edges, self.serial, self.writable = nodes, edges, serial, True

    def dump(self):
        return dict(version=1, serial=self.serial, nodes=self.points, edges=sorted(self.edges))

    @property
    def points(self):
        return tuple((n, *p) for n, p in self.nodes.items())

    def begin(self, playback):
        self.pending = None
        start, end = playback.a[:2], playback.b[:2]
        if not playback.active or start == end:
            return
        kind = playback.last_action.get("aktion")
        if kind == "gehen":
            points = (start, end)
        elif kind == "geh_zu" and playback.segs:
            points = (start,) + tuple(seg[5:7] for seg in playback.segs)
            if points[-1] != end or any(seg[2:4] != p for seg, p in zip(playback.segs, points)):
                return
        else:
            return
        # Never accept a jump inconsistent with the movement result.
        length = sum(math.dist(a, b) for a, b in zip(points, points[1:]))
        if (all(map(xy, points)) and length > 0
                and abs(length - playback.last_result.get("moved_m", 0)) <= .00051):
            self.pending = (playback.last_result, points)

    def finish(self, playback, now, cancelled=False):
        if not self.pending:
            return False
        token, points = self.pending
        if (cancelled or token is not playback.last_result or not playback.active
                or (playback.state.x, playback.state.y) != points[-1]):
            self.pending = None
            return False
        if not playback.done(now):
            return False
        self.pending = None
        previous = None
        lookup = {p: n for n, p in self.nodes.items()}
        for point in points:
            if point not in lookup:
                self.serial += 1
                lookup[point] = self.serial
            n = lookup[point]
            self.nodes[n] = point
            self.nodes.move_to_end(n)
            if previous is not None and n != previous:
                self.edges.add(tuple(sorted((previous, n))))
            previous = n
        while len(self.nodes) > LIMIT or len(self.edges) > 2 * LIMIT:
            old, _ = self.nodes.popitem(last=False)
            self.edges = {edge for edge in self.edges if old not in edge}
        return True


def route(points, edges, start, goal):
    coords = {n: (x, y) for n, x, y in points}
    if start not in coords or goal not in coords:
        return {"fehler": "Start oder Ziel unbekannt"}
    graph = {n: [] for n in coords}
    for a, b in edges:
        graph[a].append(b)
        graph[b].append(a)
    queue = [(0., start)]
    costs, parent = {start: 0.}, {start: None}
    while queue:
        cost, n = heapq.heappop(queue)
        if cost != costs[n]:
            continue
        if n == goal:
            path = []
            while n != start:
                path.append(tuple(round(v, 3) for v in coords[n]))
                n = parent[n]
            return dict(rueckweg=path[::-1][:12], meter=round(cost, 2),
                        gekuerzt=len(path) > 12, historisch=True)
        for other in graph[n]:
            new = cost + math.dist(coords[n], coords[other])
            if new < costs.get(other, math.inf):
                costs[other], parent[other] = new, n
                heapq.heappush(queue, (new, other))
    return {"fehler": "Keine bekannte Verbindung"}
