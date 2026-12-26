"""One resident's bounded expectations. Only physical outcomes supply evidence."""
import math


def update(expected, observed, rate):
    """Prediction error update shared with the event reducer."""
    return expected + rate * (observed - expected)


def identity(obj):
    return obj.get("preference_key", obj["name"])


def learn(memory, obj, pose, now, before, after, restored):
    key = identity(obj)
    if not key:
        return {}
    changes = {}
    for need in ("hunger", "thirst"):
        token = need + "/" + key
        old = memory.get(token)
        # A different successful action on a multi-use object is inconclusive.
        if need not in restored and (restored or not old or before[need] <= .2):
            continue
        relief = max(0., before[need] - after[need])
        if not old and not relief:
            continue
        expected = old["relief"] if old else relief
        memory[token] = dict(key=key, name=obj["name"], need=need,
                             pose=list(pose), at=now, checked=now,
                             relief=update(expected, relief, .6),
                             count=(old["count"] if old else 0) + 1,
                             misses=0, retry=now + (35 if relief else 120),
                             outcome="helped" if relief else "no_effect")
        changes[need] = dict(expected=round(expected, 4) if old else None,
                             observed=round(relief, 4), revised=round(memory[token]["relief"], 4))
    while len(memory) > 64:
        del memory[min(memory, key=lambda k: (memory[k]["at"], k))]
    return changes


def candidates(memory, values, now, xy, pending):
    ranked = []
    for token, item in memory.items():
        urgency = values[item["need"]]
        distance = math.dist(xy, item["pose"][:2])
        if (now < item["retry"] or urgency < (.45 if token == pending else .6)
                or distance > 14 or item["relief"] < .05):
            continue
        confidence = .5 ** (item["misses"] + (now-item["at"])/1800)
        score = urgency * min(1., item["relief"]/.35) * confidence
        if score >= .14:
            ranked.append((score - .012*distance + .08*(token == pending), token))
    return [k for _, k in sorted(ranked, reverse=True)]


def recall(memory, token):
    item = memory.get(token)
    if item is None:
        return None
    return dict(name=item["name"], need=item["need"], last_effect=item["outcome"],
                last_interaction_s=item["at"], status="unverified_at_present")
