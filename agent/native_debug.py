"""Bounded, one-way observer telemetry. Never feed these values back into Live."""
from math import isfinite
from os import getpid

LIMIT = 64
SOURCES = {"modell": "Modell", "queue": "Plan", "autopilot": "Autopilot",
           "kommando": "Kommando", "investigation": "Prüfung", "background": "Hintergrund",
           "intent": "Modellabsicht / Controller", "error": "Modellfehler"}


def point(p):
    return (isinstance(p, (list, tuple)) and len(p) == 2 and
            all(type(v) in (float, int) and abs(v) <= 1e7 and isfinite(v) for v in p))


def requested(action):
    if action.get("aktion") == "geh_zu":
        p = action.get("_ziel")
    elif action.get("aktion") == "zu_beobachter" and isinstance(action.get("_obs"), dict):
        obs = action["_obs"]
        p = (obs.get("x"), obs.get("y"))
    else:
        return None
    return list(p) if point(p) else None


class Observer:
    def __init__(self):
        self.last_block = None
        self.step = None

    def begin(self, playback, source, tick):
        result = playback.last_result
        reason = next((name for key, name in (("collided", "Kollision"), ("blocked", "Weg gesperrt"),
                                              ("stuck", "Festgefahren")) if result.get(key)), "")
        self.step = dict(source=SOURCES.get(source, "–"), number=tick, goal=requested(playback.last_action),
                         state="läuft", issue=reason, arrived=False)

    def finish(self, playback, completed):
        if not completed:
            self.step.update(state="abgebrochen", goal=None, issue="")
            return
        self.step.update(state="beendet", arrived=bool(playback.last_result.get("arrived")))
        if self.step["issue"]:
            self.last_block = [self.step["number"], self.step["issue"], playback.b[:2]]

    def snapshot(self, playback, now, busy, health, stopped):
        out = dict(pid=getpid(), busy=busy and not stopped, health=health, last_block=self.last_block,
                   done=[], planned=[], stopped=stopped)
        if not self.step:
            return out
        out.update(self.step)
        if stopped or out["state"] == "abgebrochen":
            out["goal"] = None
            return out
        if out["state"] == "beendet":
            out["goal"] = None
        start, end = playback.a[:2], playback.b[:2]
        segs = playback.segs
        if segs and len(segs) > LIMIT:
            out["limited"] = True  # Never replace a detour with a straight line.
            return out
        if not segs and start == end:
            return out
        points = [start] + ([seg[5:7] for seg in segs] if segs else [end])
        if not all(point(p) for p in points):
            return out
        if out["state"] == "beendet" or playback.done(now):
            out["done"] = points
            return out
        elapsed = playback.visual_time(now) - playback.t0
        idx = next((i for i, seg in enumerate(segs or ()) if elapsed <= seg[1]+1e-9), len(points)-2)
        here = playback.visual_pose(now)[:2]
        if point(here):
            out["done"] = points[:idx+1] + [here]
            out["planned"] = [here] + points[idx+1:]
        return out


def checked(status, revision, pid):
    info = status.get("observer_debug")
    if (status.get("revision") != revision or not isinstance(info, dict)
            or info.get("pid") != pid or type(pid) is not int or pid <= 0):
        return None
    for key in ("done", "planned"):
        points = info.get(key)
        if not isinstance(points, list) or len(points) > LIMIT+1 or not all(point(p) for p in points):
            return None
    if info.get("goal") is not None and not point(info["goal"]):
        return None
    return info


def nearby(city, x, y):
    """Plan view of nearby collider footprints only. Called at most twice a second."""
    boxes = []
    for a,b,c,d in city["blockers"]:
        if a <= x+8 and c >= x-8 and b <= y+8 and d >= y-8:
            boxes.append((max(a,x-8), max(b,y-8), min(c,x+8), min(d,y+8)))
            if len(boxes) == 32:
                break
    return boxes
