"""Time-separated descriptive evidence. No writes on dialogue or inspection."""
import re
from .selfquery import intent

GAP = 30
STALE = 1800
MAX_SUBJECTS = 64


def accumulate(history, sample):
    """Fold one ordered sample. Adjacent choices share one observation per subject."""
    options = set(sample["options"])
    if len(options) < 2 or sample["choice"] not in options:
        return
    for key in sorted(options):
        entry = history.setdefault(key, dict(earlier=[0,0], recent=[], grouped=0))
        recent = entry["recent"]
        if recent and sample["at"] - recent[-1][0] < GAP:
            entry["grouped"] += 1
            continue
        recent.append([sample["at"], int(key == sample["choice"]), sample["decision_id"]])
        if len(recent) > 12:
            _, win, _ = recent.pop(0)
            entry["earlier"][0] += win
            entry["earlier"][1] += 1
    while len(history) > MAX_SUBJECTS:
        del history[min(history, key=lambda k: (history[k]["recent"][-1][0], k))]


def history_for(model):
    # Older profiles have raw samples only. Reconstruct from those, never from chat.
    if "history" in model:
        return model["history"]
    result = {}
    for sample in model["samples"]:
        accumulate(result, sample)
    return result


def describe(entry, now):
    recent = entry["recent"]
    n = len(recent)
    wins = sum(r[1] for r in recent)
    old_wins, old_n = entry["earlier"]
    stale = now - recent[-1][0] > STALE
    quality = "historical_only" if stale else "limited" if n < 4 else "mixed"
    if not stale and n >= 4:
        if wins/n >= .75:
            quality = "often_selected"
        elif wins/n <= .25:
            quality = "rarely_selected"
    trend = "unknown"
    if not stale and old_n >= 6 and n >= 6:
        delta = wins/n - old_wins/old_n
        trend = "more" if delta >= .25 else "less" if delta <= -.25 else "similar"
    return dict(observation=quality, recent_selected=wins, recent_other=n-wins,
                earlier_selected=old_wins, earlier_other=old_n-old_wins, trend=trend)


def query(model, episodes, question, now):
    topic = intent(question)
    if not topic:
        return None
    answer = dict(topic=topic, patterns=[])
    if topic == "unsupported_trait":
        return answer
    words = set(re.findall(r"\w+", question.casefold()))
    labels, named, repeats = {}, set(), {}
    for e in episodes:
        key = e["subject"]
        if e["name"]:
            labels[key] = e["name"][:64]
            tokens = set(re.findall(r"\w+", e["name"].casefold()))
            if tokens and tokens <= words:
                named.add(key)
        if e["kind"] in ("interaction","visit"):
            count, _ = repeats.get(key, (0,0))
            repeats[key] = (count+1, e["at"])
    if topic == "habit":
        candidates = sorted(repeats, key=lambda k: repeats[k], reverse=True)
    else:
        history = history_for(model)
        candidates = sorted(history, key=lambda k: history[k]["recent"][-1][0], reverse=True)
    places = words & {"platz", "orte", "ort", "lieblingsort", "lieblingsplatz", "lieblingsorte"}
    if topic == "change":
        candidates.sort(key=lambda k: describe(history[k], now)["trend"] not in ("more","less"))
    elif topic == "choice":
        candidates.sort(key=lambda k: describe(history[k], now)["observation"] != "often_selected")
    shown = set()
    for key in candidates:
        if named and key not in named:
            continue
        place = key.startswith("place/")
        if not named and places and not place:
            continue
        if not place and key not in labels:
            continue
        row = dict(subject="vertrauter Ort" if place else labels[key])
        if row["subject"] in shown:
            continue
        if topic == "habit":
            count, last = repeats[key]
            if count < 2:
                continue
            row.update(recorded_encounters=count, historical_only=now-last > STALE)
        else:
            row.update(describe(history[key], now))
        shown.add(row["subject"])
        answer["patterns"].append(row)
        if len(answer["patterns"]) == 2:
            break
    return answer
