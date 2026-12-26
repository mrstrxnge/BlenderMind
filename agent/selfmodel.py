"""Independent, bounded observation log for one Foundation profile."""
from . import selfcontext, selfevidence
from .selfassessment import assess


def empty():
    return dict(version=1, sequence=0, decisions=[], samples=[])


def finish(model, row, outcome, now, episodes=()):
    row.update(outcome=outcome, ended=now, episode_ids=row.get("episode_ids", []) + list(episodes))
    row["assessment"] = selfevidence.classify(row)
    if row["assessment"] == "comparable":
        sample = selfevidence.sample(row)
        if "history" not in model:
            model["history"] = selfcontext.history_for(model)
        selfcontext.accumulate(model["history"], sample)
        model["samples"].append(sample)
        del model["samples"][:-96]


def interrupt(model, now):
    rows = model["decisions"]
    if rows and rows[-1]["outcome"] == "pending":
        finish(model, rows[-1], "interrupted", now)


def record(model, start, now, before, trace, comparison, influence, target, episodes, moving, after, result):
    rows = model["decisions"]
    ongoing = rows and rows[-1]["outcome"] == "pending"
    if ongoing and trace["stage"] == "continue" and trace["reason"] == rows[-1]["reason"]:
        row = rows[-1]
        row["steps"] += 1
    else:
        interrupt(model, start)
        model["sequence"] += 1
        row = dict(id=model["sequence"], at=start, before=before, steps=1,
                   owner=trace["owner"], reason=trace["reason"], stage=trace["stage"],
                   action=trace["action"], influence=influence, target=target,
                   outcome="pending", assessment="unfinished", **comparison)
        rows.append(row)
        del rows[:-64]
    row["after"] = {k: round(v,4) for k,v in after.items()}
    row["moved_m"] = round(row.get("moved_m", 0) + result.get("moved_m",0), 4)
    row["failures"] = [k for k in ("blocked","collided","stuck") if result.get(k)]
    ids = []
    for i, episode in enumerate(episodes):
        episode["event_id"] = f'{row["id"]}.{row["steps"]}.{i}'
        ids.append(episode["event_id"])
    if trace["outcome"] != "step" or not moving:
        outcome = trace["outcome"]
        if outcome == "step" and trace["action"] == "geh_zu":
            outcome = "timeout"
        finish(model, row, outcome, now, ids)
    elif ids:
        row.setdefault("episode_ids", []).extend(ids)
    return row


def report(model):
    return dict(version=model["version"], sequence=model["sequence"],
                hypotheses=assess(model["samples"]), decisions=model["decisions"],
                samples=model["samples"], history=selfcontext.history_for(model))
