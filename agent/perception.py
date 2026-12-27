"""Planar, occlusion-tested observations. Never forward the full scene to cognition."""
import math
from collections import defaultdict
from .geometry import raycast


class Eyes:
    def __init__(self, objects, colliders):
        self.bins = defaultdict(list)
        self.colliders = colliders
        self.ids = set()
        self.positions = {}
        for o in objects:
            key = o.get("uuid") or f"legacy:{o['name']}:{o['x']}:{o['y']}:{o.get('h')}"
            self.ids.add(key)
            self.positions[key] = (o["x"],o["y"])
            self.bins[self.bin(o)].append((key, o))

    @staticmethod
    def bin(o):
        return math.floor(o["x"]/12), math.floor(o["y"]/12)

    def scan(self, pose, known):
        x, y, yaw = pose

        nearby = self.colliders.near(x, y, 13)

        def visible(o, absent=False):
            dx, dy = o["x"]-x, o["y"]-y
            d = math.hypot(dx, dy)
            if not .1 < d <= 12:
                return
            a = math.degrees(math.atan2(dx, dy))
            off = abs((a-yaw+180) % 360-180)
            if off > 60:
                return
            reach = d if absent else max(0, d-min(.4, o.get("r", 0)))
            if raycast(x, y, a, nearby, reach) < reach-1e-6:
                return
            return ((1-d/12) * (.95 if off <= 10 else .75 if off <= 30 else .45), d, a)

        i, j = self.bin(dict(x=x, y=y))
        seen = []
        for u in range(i-1, i+2):
            for v in range(j-1, j+2):
                for key, o in self.bins.get((u, v), ()):
                    d = math.hypot(o["x"]-x, o["y"]-y)
                    if .1 < d <= 12 and abs((math.degrees(math.atan2(o["x"]-x,o["y"]-y))-yaw+180)%360-180) <= 60 and o.get("r", 0) <= 12:
                        seen.append((d, key, o))
        out = {}
        for _, key, o in sorted(seen, key=lambda a: a[:2])[:80]:
            observation = visible(o)
            if observation is not None:
                confidence, distance, bearing = observation
                out[key] = dict(o, confidence=round(confidence, 3), source="geometry",
                                distance=round(distance,3), bearing=round(bearing,3))
        missing = [k for k, o in known.items() if k not in out
                   and (k not in self.ids or math.dist(self.positions[k],(o["x"],o["y"])) > max(.1,o.get("r",0)))
                   and (not o.get("missing") or o.get("checking"))
                   and visible(o, True) is not None]
        return out, missing
