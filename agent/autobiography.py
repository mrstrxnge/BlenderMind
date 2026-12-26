"""Bounded personal history. Only the simulator writes episodes."""
import re
from copy import deepcopy

LIMIT = 96


def remember(book, now, subject, name, kind, xy, **facts):
    if subject is None:
        return
    row = dict(at=now, subject=subject, name=name, kind=kind,
               xy=list(xy), **facts)
    book.append(row)
    if len(book) <= LIMIT:
        return
    # Shed routine repetitions before losing a first encounter or a reversal.
    first, last = {}, {}
    for i, event in enumerate(book):
        key = event["subject"]
        first.setdefault(key, i)
        last[key] = i
    for i, event in enumerate(book):
        key = event["subject"]
        if first[key] < i < last[key] and not changed(event):
            del book[i]
            return
    del book[0]


def changed(event):
    return event["kind"] == "not_seen" or any(
        item["expected"] is not None and abs(item["observed"] - item["expected"]) >= .1
        for item in event.get("effects", {}).values())


def recall(book, question, now, active=None):
    """Select past evidence, never turn a remembered position into a current fact."""
    words = set(re.findall(r"\w+", question.casefold()))
    named = set()
    for event in book:
        tokens = set(re.findall(r"\w+", event["name"].casefold()))
        if tokens and tokens <= words:
            named.add(event["subject"])
    needs = set()
    if words & {"durst", "wasser", "trinken", "getrunken", "durstig"}:
        needs.add("thirst")
    if words & {"hunger", "essen", "gegessen", "hungrig"}:
        needs.add("hunger")
    matching = {e["subject"] for e in book if needs.intersection(e.get("effects", {}))}
    places = bool(words & {"ort", "orte", "platz", "lieblingsort", "lieblingsorte"})
    if named:
        subjects = named
    elif needs:
        subjects = matching
    elif places:
        subjects = {e["subject"] for e in book if e["kind"] == "visit"}
    elif words & {"erlebt", "erinnerst", "erinnerungen", "früher", "damals",
                  "vorlieben", "magst", "verändert", "passiert", "gelernt", "erinnern", "erinnerung"}:
        subjects = {e["subject"] for e in book}
    elif active and words & {"warum", "wohin", "weshalb", "wieso"}:
        subjects = {"object/" + active}
    else:
        return []
    hits = [i for i, e in enumerate(book) if e["subject"] in subjects]
    if not hits:
        return []
    latest = hits[-1]
    related = [i for i in hits if book[i]["subject"] == book[latest]["subject"]]
    chosen = {latest, related[0]}
    for i in reversed(hits):
        if changed(book[i]) and i not in chosen:
            chosen.add(i)
            break
    for i in reversed(hits):
        if len(chosen) == 3:
            break
        if book[i]["subject"] not in {book[j]["subject"] for j in chosen}:
            chosen.add(i)
    result = []
    labels = {}
    for i in sorted(chosen):
        event = book[i]
        # Labels link renamed objects within this answer without exposing UUIDs.
        label = labels.setdefault(event["subject"], len(labels)+1)
        fact = {k: deepcopy(v) for k, v in event.items() if k not in ("subject","xy","at","event_id")}
        fact.update(subject=label, seconds_ago=round(now-event["at"], 1))
        result.append(fact)
    return result
