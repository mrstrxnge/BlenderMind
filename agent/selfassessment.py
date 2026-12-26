"""Descriptive choice patterns only. No inference about motives or consciousness."""
from collections import defaultdict


def status(history, previous):
    recent = history[-12:]
    wins = sum(r["selected"] for r in recent)
    if previous in ("supported", "stable", "challenged"):
        if not any(r["selected"] for r in recent[-5:]):
            return "retired"
        if sum(r["selected"] for r in recent[-4:]) <= 1:
            return "challenged"
    if previous == "retired" and not recent[-1]["selected"]:
        return previous
    if len(recent) >= 8 and wins >= .75*len(recent):
        contexts = {r["context"] for r in recent if r["selected"]}
        if len(recent) == 12 and len(contexts) >= 2 and wins >= 10:
            return "stable"
        return "supported"
    if len(recent) >= 3 and wins > len(recent)/2:
        return "tentative"
    return "unknown"


def assess(samples):
    """Replay the retained window. One observation per subject per choice."""
    histories = defaultdict(list)
    transitions = defaultdict(list)
    states = {}
    seen = set()
    for sample in samples:
        ident = sample["decision_id"]
        options = set(sample["options"])
        if ident in seen or len(options) < 2 or sample["choice"] not in options:
            continue
        seen.add(ident)
        for key in sorted(options):
            rows = histories[key]
            rows.append(dict(decision_id=ident, selected=key == sample["choice"],
                             context=sample["context"], at=sample["at"]))
            previous = states.get(key, "unknown")
            current = status(rows, previous)
            if current != previous:
                transitions[key].append(dict(decision_id=ident, status=current))
            states[key] = current
    result = {}
    for key, rows in histories.items():
        window = rows[-12:]
        positive = [r["decision_id"] for r in window if r["selected"]]
        negative = [r["decision_id"] for r in window if not r["selected"]]
        result[key] = dict(status=states[key], opportunities=len(window),
                           chosen=len(positive), counterexamples=len(negative),
                           support_ids=positive, counter_ids=negative,
                           contexts=sorted({r["context"] for r in window}),
                           last_observed=rows[-1]["at"], transitions=transitions[key])
    return result
