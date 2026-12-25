"""Longer-term motivation over previously visited places. No imagined coordinates."""
import math


def remembered_places(state, tick, pose):
    rows = []
    for key, place in state["regions"].items():
        xy = place["xy"]
        age = tick-place["last"]
        distance = math.dist(pose[:2],xy)
        if age >= 15 and 2 <= distance <= 12:
            value = .55*place["value"] + .25*min(age/100,1) + .20*(1-distance/12)
            rows.append(dict(region=key, xy=xy, value=value))
    return sorted(rows, key=lambda p: (-p["value"],p["region"]))[:6]


def revisit(nav, pose, places, cell_of, excluded):
    for place in places:
        xy = place["xy"]
        target = nav.nearest(*xy, max_r=1.)
        if target is None or cell_of(*target) in excluded or math.dist(pose[:2],target) < 2:
            continue
        path = nav.path(*pose[:2], *target, max_nodes=2500)
        if path:
            length = sum(map(math.dist,path,path[1:]))
            if length <= 14:
                return (*target,length)
    return None


def revisit_score(state, needs, length):
    return (.30*needs["neugier"] + .15*max(needs["ruhe"],needs["muedigkeit"])
            + .38*state["boredom"] + .1*max(0,-state["mood"]) + .28 - .012*length)
