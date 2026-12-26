"""Deterministic reducer. All knowledge comes from recorded observations."""
import math
from collections import Counter
from . import episodic
from .experience import update


def clamp(x, low=0):
    return min(1., max(low, x))


def region(x, y):
    return f"{math.floor(x/6)},{math.floor(y/6)}"


def initial():
    return dict(seconds=0, completed=[], mood=0., arousal=.3, control=.5, mental=0., fatigue=0.,
                regions={}, objects={}, beliefs=[], interests={}, habits={}, history=[], episodes=[],
                confidence=.5, successes=0, attempts=0, goal=None, focus=None,
                surprise=0., questions=[], changes=[], social={}, sleep=False,
                curiosity=.5, persistence=.5, events=0, previous=None, boredom=0.)


def observe(s, tick, seen, missing):
    changes = []
    best = -1
    s["focus"] = None
    for key, o in seen.items():
        prev = s["objects"].get(key, {})
        n = prev.get("views", 0)
        kinds = []
        if not prev or prev.get("missing"):
            kinds.append("noticed")
        else:
            for label, fields in (("moved", ("x","y","z")), ("resized", ("r","h","size")),
                                  ("rotated", ("rotation",)), ("reparented", ("parent_uuid",))):
                if any(prev.get(k) != o.get(k) for k in fields):
                    kinds.append(label)
        score = (.35*math.exp(-n/8) + .25*o["confidence"] + .25*bool(kinds)
                 + .15*s["interests"].get(o["name"], 0))
        if score > best:
            best, s["focus"] = score, key
        s["objects"][key] = dict(o, views=n+1, last=tick)
        changes.extend([key, kind] for kind in kinds)
    for key in missing:
        if key in seen or key not in s["objects"]:
            continue
        s["objects"][key]["missing"] = True
        changes.append([key, "absent"])
    for key, kind in changes:
        if kind == "absent" and not any(q["key"] == key and q["status"] == "open" for q in s["questions"]):
            s["questions"].append(dict(key=key, tick=tick, status="open", attempts=0, xy=[s["objects"][key]["x"],s["objects"][key]["y"]]))
        elif kind == "noticed":
            for q in s["questions"]:
                if q["key"] == key:
                    q["status"] = "resolved"
    s["questions"] = s["questions"][-32:]
    s["changes"] = changes
    return best


def reduce_event(s, e):
    dt = max(0, e["dt"])
    s["seconds"] += dt
    s["events"] += 1
    for name, base, half in (("mood",0,300), ("arousal",.3,30), ("control",.5,900)):
        s[name] = base + (s[name]-base)*.5**(dt/half)
    s["mental"] *= .5**(dt/600)
    if e["type"] == "offline":
        s["sleep"] = False
        s["fatigue"] = max(0, s["fatigue"] - .01*dt)
        s["goal"] = None
        return
    tick = e["tick"]
    s["last_tick"], s["last_needs"] = tick,e["needs"]
    x, y, yaw = e["pose"]
    s["pose"] = e["pose"]
    s["fatigue"] = e["needs"]["muedigkeit"]
    if e["source"] == "modell":
        s["mental"] = clamp(s["mental"]+.03)
    focus = observe(s, tick, e["seen"], e["missing"])
    for q in s["questions"]:
        if q["status"] != "open":
            continue
        if e.get("cancel"):
            q["status"] = "cancelled"
            continue
        check = e.get("check") or {}
        if q["key"] == check.get("key"):
            q["attempts"] += 1
            if check["kind"] == "inspect":
                q["status"] = "confirmed_absent" if q["key"] in e["missing"] else "uncertain"
            elif check["kind"] == "failed" or q["attempts"] >= 5:
                q["status"] = "uncertain"
    s["arousal"] = clamp(s["arousal"] + max(0, focus-.55)*.25)
    for msg in e["messages"]:
        speaker, text = msg
        s["social"][speaker] = s["social"].get(speaker, 0)+1
        s["beliefs"].append(dict(text=text[:250], source=speaker, tick=tick, verified=False))
    s["beliefs"] = s["beliefs"][-32:]
    r = region(x, y)
    place = s["regions"].setdefault(r, dict(visits=0, value=.5, last=tick, xy=[x,y]))
    if s.get("region") != r:
        place["visits"] += 1
    s["region"], place["last"] = r, tick
    for belief in s["beliefs"]:
        if belief["text"] == "Ich war in Region "+r:
            # Only the existence of this place is verified, never the claimed visit.
            belief["location_seen"] = tick
    if e["messages"]:
        s["mood"] = clamp(s["mood"]+.02,-1)
    status = e.get("status")
    if status == "aborted" and (e.get("cancel") or e["messages"]):
        s["goal"] = None  # An interruption is not a failed expedition.
    elif status in ("arrived","aborted"):
        success = int(status == "arrived")
        if success and e.get("intent") != "revisit":
            s.setdefault("completed",[]).append(e["target"])
        target = region(*e["target"])
        expected = s["habits"].get(target, .5)
        error = success - expected
        s["surprise"] = abs(error)
        s["habits"][target] = update(expected, success, .2)
        s["attempts"] += 1
        s["successes"] += success
        s["confidence"] += .1*(success-s["confidence"])
        s["control"] = clamp(s["control"]+.15*error)
        s["mood"] = clamp(s["mood"]+(.12 if success else -.15), -1)
        place["value"] += .1*(success-place["value"])
        s["persistence"] = clamp(s["persistence"]+.002*error)
        if success and s["focus"]:
            name = s["objects"][s["focus"]]["name"]
            v = s["interests"].get(name, 0)
            s["interests"][name] = v+.08*(1-v)
        s["curiosity"] = clamp(s["curiosity"]+.001*(success-.5))
        s["goal"] = None
    elif e.get("target"):
        previous = s.get("goal") or {}
        same = previous.get("target") == e["target"] and previous.get("intent") == e.get("intent","explore")
        s["goal"] = dict(target=e["target"], status="active", tick=tick,
                         started=previous.get("started",tick) if same else tick,
                         intent=e.get("intent","explore"))
    elif e["source"] == "kommando" or e.get("cancel") or e["messages"]:
        s["goal"] = None
    elif s["goal"]:
        s["goal"]["status"] = "paused"
    if s["goal"] and tick-s["goal"].get("started",s["goal"]["tick"]) > 12:
        s["goal"] = None
    sleep = (e["action"] == "warten" and not e["messages"] and not e.get("cancel")
             and e["source"] != "kommando" and s["fatigue"] > (.45 if s["sleep"] else .85))
    s["sleep"] = sleep
    if sleep and e["action"] == "warten":
        s["mental"] *= .5**(dt/60)
    episodic.encode(s,e)
    history = (s["history"]+[e["action"]])[-12:]
    s["history"] = history
    freq = Counter(history)
    entropy = -sum((n/len(history))*math.log2(n/len(history)) for n in freq.values())
    loop = len(history) >= 6 and history[-2:]*3 == history[-6:]
    s["boredom"] = clamp((1-entropy/2)*.5 + .5*loop) if len(history) >= 6 and not e["new"] else 0.


def forecast(s, needs, goal):
    fatigue = needs["muedigkeit"]
    scores = {"rest": max(fatigue, needs["ruhe"])+.07*s["mental"]}
    if goal:
        x,y,length = goal
        r = region(x,y)
        chance = s["habits"].get(r,.5)
        visits = s["regions"].get(r,{}).get("visits",0)
        novelty = math.exp(-visits/8)
        scores["explore"] = (needs["neugier"]-.02*length+.15*(chance-.5)
                             + .04*(novelty-1) + .06*s["mood"] + .08*s["boredom"]*max(0,2*chance-1)
                             + .1*(s["curiosity"]-.5) - .08*max(0,fatigue-.7))
    return scores
