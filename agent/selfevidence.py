"""Capture only options actually evaluated by the resident controller."""


def objects(options, visible, chosen, threshold, outcomes, now):
    candidates = []
    for score, key in options:
        obj = visible[key]
        uid = obj.get("preference_key") or ""
        candidates.append(dict(subject="object/"+uid if uid.startswith("bm:") else None,
            name=obj["name"], distance=round(obj["distance"], 4),
            reachable=obj["distance"] <= 1.65, eligible=score >= threshold,
            score=round(score, 6), chosen=key == chosen,
            expected={m["need"]: m["relief"] for m in outcomes.values()
                      if m["key"] == uid and m["retry"] <= now}))
    candidates.sort(key=lambda c: (not c["chosen"], -c["score"]))
    return dict(domain="object", complete=len(candidates) <= 8, options=candidates[:8])


def classify(row):
    """Reasons are explicit. Only comparable multi-option selections count."""
    if row["owner"] != "local" or row["influence"]:
        return "constrained"
    if row["stage"] != "select":
        return "continuation"
    if row["outcome"] in ("obstructed", "interrupted", "timeout"):
        return "interrupted"
    domain = row.get("domain")
    if domain not in ("place", "object"):
        return "no_comparison"
    if not row["complete"]:
        return "incomplete"
    if domain == "object" and row["outcome"] != "interaction":
        return "not_in_reach"
    if domain == "place" and row["outcome"] != "arrived":
        return "unfinished"
    options = [o for o in row["options"] if o["eligible"] and o["reachable"]]
    if len(options) < 2:
        return "single_option"
    keys = [o["subject"] for o in options]
    if not all(keys) or len(set(keys)) != len(keys):
        return "ambiguous"
    selected = [o for o in options if o["chosen"]]
    if len(selected) != 1:
        return "ambiguous"
    winner = selected[0]
    if any(o is not winner and o["score"] >= winner["score"] for o in options):
        return "tie"
    if any(abs(winner["distance"] - o["distance"]) > (.5 if domain == "object" else 2.)
           for o in options):
        return "distance"
    if domain == "object" and any(o["expected"] for o in options):
        return "learned_utility"
    return "comparable"


def sample(row):
    opts = [o for o in row["options"] if o["eligible"] and o["reachable"]]
    return dict(decision_id=row["id"], at=row["at"], options=[o["subject"] for o in opts],
                choice=next(o["subject"] for o in opts if o["chosen"]),
                context="lower_energy" if row["before"]["energy"] < .55 else "higher_energy")
