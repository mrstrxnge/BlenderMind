"""Small derived memory index; the immutable journal holds the full evidence."""
import math


def _entry(tick, seconds, kind, text, pose, salience, origin="world"):
    return dict(tick=tick, seconds=seconds, kind=kind, text=text[:240],
                xy=list(pose[:2]), importance=salience, origin=origin)


def encode(state, event):
    """Only store facts supplied by the reducer's observation or action result."""
    tick, now, pose = event["tick"], state["seconds"], event["pose"]
    entries = []
    status = event.get("status")
    if status in ("arrived", "aborted"):
        text = ("Ankunft bei " + str([round(v, 2) for v in pose[:2]]) if status == "arrived"
                else "Ziel aufgegeben " + str(event.get("target")))
        entries.append(_entry(tick, now, status, text, pose, .8))
    # Cap per-tick observations in working memory. Full scan remains in the journal.
    for key, kind in sorted(state["changes"], key=lambda pair: pair[1] == "noticed")[:3]:
        o = state["objects"][key]
        label = dict(noticed="gesehen", moved="an anderer Stelle gesehen",
                     absent="am bekannten Ort nicht gefunden", rotated="anders ausgerichtet",
                     resized="mit veränderten Maßen", reparented="mit anderer Gruppierung")
        entries.append(_entry(tick, now, kind, o["name"] + " " + label[kind], pose,
                              .45 if kind == "noticed" else .95))
    for speaker, text in event["messages"][:3]:
        entries.append(_entry(tick, now, "statement", text, pose, .65, "statement:"+speaker))
    for entry in entries:
        entry["event_id"] = event.get("event_id")
    memories = state.setdefault("episodes", [])
    memories.extend(entries)
    # Retain greatest decayed importance, deterministic tie break.
    if len(memories) > 256:
        memories[:] = sorted(memories, key=lambda m: (strength(m, now), m["tick"]), reverse=True)[:256]
    return entries


def strength(memory, now):
    # High-salience memories age slower. No source event is deleted.
    half_life = 600 + 86400 * memory["importance"]**3
    return memory["importance"] * .5**(max(0, now-memory["seconds"])/half_life)


def recall(state, query="", xy=None, limit=4):
    words = set(query.casefold().split())
    now = state["seconds"]
    def score(m):
        relevance = len(words.intersection(m["text"].casefold().split())) / max(1,len(words))
        spatial = math.exp(-math.dist(xy, m["xy"])/8) if xy is not None else 0
        return strength(m, now)*.55 + relevance*.35 + spatial*.1
    rows = sorted(state.get("episodes", []), key=lambda m: (score(m), m["tick"]), reverse=True)
    return [dict(m, strength=round(strength(m,now),4)) for m in rows[:max(0,min(limit,8))]]
