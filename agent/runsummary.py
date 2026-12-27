"""Run-Zusammenfassung (pur): aggregiert Telemetriedateien eines Runs zu run_summary.json.

Quellen im Run-Verzeichnis (alle optional): log.jsonl, context_audit.jsonl, loop_events.jsonl,
chat_gate.jsonl, policy_snapshot.json, meta.json. Mind-Inventar optional aus mind_dir.
"""
import json
import os
import statistics
import time

from . import contextaudit as CA
from . import loopmonitor as LM
from . import policy as POL
from . import provenance as PV
from . import similarity as SIM


def iter_jsonl(path):
    if not path or not os.path.exists(path):
        return
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(obj, dict):
                yield obj


def read_jsonl(path):
    return list(iter_jsonl(path))


def _stats(vals):
    vals = [float(v) for v in vals if isinstance(v, (int, float))]
    if not vals:
        return None
    s = sorted(vals)
    return {"n": len(s), "min": round(s[0], 1), "median": round(statistics.median(s), 1),
            "p95": round(s[min(len(s) - 1, int(0.95 * (len(s) - 1)))], 1), "max": round(s[-1], 1),
            "mean": round(sum(s) / len(s), 1)}


class _DSU:
    def __init__(self, n):
        self.p = list(range(n))

    def find(self, x):
        while self.p[x] != x:
            self.p[x] = self.p[self.p[x]]
            x = self.p[x]
        return x

    def union(self, a, b):
        ra, rb = self.find(a), self.find(b)
        if ra != rb:
            self.p[rb] = ra


def duplicate_analysis(entries, *, jaccard_same=0.70, trigram_same=0.80):
    """Paarweise Bedeutungs-Analyse der Erinnerungen (deterministisch, O(n²)).

    Liefert getrennt: ähnliche Einträge, sicher zusammenführbare (exakt + same_claim) und Cluster
    (Zusammenhangskomponenten NUR über sichere Merge-Kanten — keine transitive Ähnlichkeitsverkettung)."""
    rows = [e for e in (entries or []) if isinstance(e, dict) and isinstance(e.get("text"), str)]
    n = len(rows)
    exact, same_claim, conflict = 0, 0, 0
    reasons = {}
    examples = []
    dsu = _DSU(n)
    flagged = set()
    claims = {}
    index = SIM.TrigramIndex()
    exact_keys = []
    by_word, by_exact = {}, {}
    for i, row in enumerate(rows):
        a = row["text"]
        claim = claims.get(a)
        if claim is None:
            claim = claims[a] = SIM.Claim(a)
        key = " ".join(a.lower().split())
        # Positive Jaccard requires a shared content token. Exact duplicates
        # can still be empty, punctuation-only or entirely stop words.
        candidates = set(by_exact.get(key, ()))
        for token in claim.content:
            candidates.update(by_word.get(token, ()))
            by_word.setdefault(token, []).append(i)
        by_exact.setdefault(key, []).append(i)
        for j in sorted(candidates) if jaccard_same > 0 else range(i):
            b = rows[j]["text"]
            other = claims[b]
            score = SIM.near_score(claim, other, jaccard_same, trigram_same, index=index)
            if score is not None:
                flagged.update((i, j))
            if key == exact_keys[j]:
                exact += 1
                dsu.union(i, j)
                continue
            if score is None:
                continue
            guards = SIM.conflicts(claim, other)
            if guards:
                conflict += 1
                for reason in guards:
                    reasons[reason] = reasons.get(reason, 0) + 1
            else:
                same_claim += 1
                dsu.union(i, j)
                if len(examples) < 6:
                    examples.append({"kind": "same_claim", "jaccard": round(score, 3),
                                     "a": a[:80], "b": b[:80]})
        exact_keys.append(key)
    groups = {}
    for k in range(n):
        groups.setdefault(dsu.find(k), []).append(k)
    merge_groups = sorted([len(v) for v in groups.values() if len(v) > 1], reverse=True)
    mergeable_entries = sum(merge_groups)
    total_pairs = n * (n - 1) // 2
    return {"entries": n, "pairs": total_pairs, "exact_duplicate_pairs": exact,
            "same_claim_pairs": same_claim, "similar_but_meaning_conflict_pairs": conflict,
            "similar_other_pairs": 0, "conflict_reasons": reasons,
            "entries_with_any_near_duplicate": len(flagged),
            "mergeable_entries": mergeable_entries, "mergeable_groups": len(merge_groups),
            "mergeable_largest_groups": merge_groups[:5],
            "potential_reduction_entries": max(0, mergeable_entries - len(merge_groups)),
            "distinct_claim_clusters": len(groups),
            "examples": examples}


def _error_class(row):
    cls = row.get("llm_fehler_art") or (row.get("llm_diag") or {}).get("error_class")
    if cls:
        return cls
    try:
        from . import brain
    except ImportError:
        return "unknown"
    return brain.classify_error_text(row["llm_fehler"])


def _error_classes(logs):
    counts = {}
    for row in logs or ():
        if row.get("llm_fehler"):
            cls = _error_class(row)
            counts[cls] = counts.get(cls, 0) + 1
    return counts


def log_stats(records, *, nonzero=False):
    """Single pass. Retain numeric series for exact quantiles, never whole prompts."""
    counts = dict(total=0, model=0, queue=0, autopilot=0, kommando=0, chat_antworten=0,
                  model_sagen_nonempty=0, model_sagen_ohne_chat_antwort=0, llm_fehler=0,
                  result_arrived=0, result_collided=0, result_arrived_and_collided=0,
                  llm_fehler_by_class={})
    values = dict(prompt_tokens=[], out_tokens=[], latency_s=[], state_text_chars=[])
    for row in records:
        counts["total"] += 1
        # Target tolerance and a collision can coincide. Count raw action flags
        # once per tick, independent of the pilot and decision classification.
        result = row.get("result")
        if isinstance(result, dict):
            arrived = result.get("arrived") is True
            collided = result.get("collided") is True
            counts["result_arrived"] += int(arrived)
            counts["result_collided"] += int(collided)
            counts["result_arrived_and_collided"] += int(arrived and collided)
        source = row.get("quelle")
        if source in ("queue","autopilot","kommando"):
            counts[source] += 1
        if row.get("chat_antwort"):
            counts["chat_antworten"] += 1
        if source == "modell" or row.get("prompt_tokens"):
            counts["model"] += 1
            if ((row.get("action") or {}).get("sagen") or "").strip():
                counts["model_sagen_nonempty"] += 1
                if not row.get("chat_antwort"):
                    counts["model_sagen_ohne_chat_antwort"] += 1
        if row.get("llm_fehler"):
            counts["llm_fehler"] += 1
            cls = _error_class(row)
            classes = counts["llm_fehler_by_class"]
            classes[cls] = classes.get(cls,0)+1
        for key in ("prompt_tokens","out_tokens","latency_s"):
            value = row.get(key)
            if isinstance(value, (int, float)) and (not nonzero or value):
                values[key].append(value)
        if row.get("state_text"):
            values["state_text_chars"].append(len(row["state_text"]))
    return counts, values


def gate_summary(events):
    count = 0
    acts, kinds, tries = {}, {}, []
    theme_tokens = set()
    for e in events or ():
        if not isinstance(e, dict):
            continue
        count += 1
        a = e.get("action", "?")
        acts[a] = acts.get(a, 0) + 1
        k = e.get("kind")
        if k:
            kinds[k] = kinds.get(k, 0) + 1
        if a in ("published", "published_after_max_tries") and isinstance(e.get("retries"), int):
            tries.append(e["retries"])
        if a in ("published", "published_after_max_tries") and isinstance(e.get("published"), str):
            theme_tokens.update(SIM.content_tokens(e["published"]))
    return {"events": count, "by_action": acts, "kinds": kinds,
            "published": acts.get("published", 0), "published_after_max_tries": acts.get("published_after_max_tries", 0),
            "discarded_attempts": acts.get("discard_retry", 0), "no_answer_ticks": acts.get("no_answer", 0),
            "retries_on_published": _stats(tries),
            "responses_replaced_by_gate": acts.get("discard_retry", 0),
            "published_theme_tokens_unique": len(theme_tokens)}


def build_run_summary(run_dir, mind=None, policy=None):
    rd = os.path.abspath(run_dir)
    ticks, series = log_stats(iter_jsonl(os.path.join(rd, "log.jsonl")))
    audits = iter_jsonl(os.path.join(rd, "context_audit.jsonl"))
    loops = iter_jsonl(os.path.join(rd, "loop_events.jsonl"))
    gates = iter_jsonl(os.path.join(rd, "chat_gate.jsonl"))
    pol_events = iter_jsonl(os.path.join(rd, "memory_policy.jsonl"))
    meta = {}
    mp = os.path.join(rd, "meta.json")
    if os.path.exists(mp):
        try:
            with open(mp, encoding="utf-8") as source:
                meta = json.load(source)
        except Exception:  # noqa: BLE001
            meta = {}
    snap = None
    sp = os.path.join(rd, "policy_snapshot.json")
    if os.path.exists(sp):
        try:
            with open(sp, encoding="utf-8") as source:
                snap = json.load(source)
        except Exception:  # noqa: BLE001
            snap = None
    if not isinstance(meta, dict):
        meta = {}
    if not isinstance(snap, dict):
        snap = {}
    summary = {
        "schema": 1,
        "run": os.path.basename(rd),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "policy": {"preset": (snap or {}).get("preset", (policy or {}).get("preset")),
                   "sha256": (snap or {}).get("sha256") or (POL.snapshot(policy)["sha256"] if policy else None),
                   "version": (snap or {}).get("version", (policy or {}).get("version"))},
        "meta": {"model": meta.get("model"), "duration_s": meta.get("dauer_s"), "scripted": meta.get("scripted"),
                 "error": bool(meta.get("error"))},
        "ticks": ticks,
        "tokens": {key: _stats(values) for key, values in series.items()},
        "context_audit": CA.summarize(audits),
        "loops": LM.summarize_records(loops),
        "chat_gate": gate_summary(gates),
        "memory_policy": policy_events_summary(pol_events),
    }
    if mind is not None:
        try:
            inv = PV.counts(mind.memory)
            inv["total_mention_count"] = sum(int(e.get("mention_count", 1) or 1) for e in mind.memory)
            inv["total_evidence_count"] = sum(int(e.get("evidence_count", 0) or 0) for e in mind.memory)
            inv["superseded_entries"] = sum(1 for e in mind.memory if e.get("superseded_by"))
            summary["memory"] = {"inventory": inv, "duplicates": duplicate_analysis(mind.memory)}
            mp_path = os.path.join(rd, "memory_mentions.jsonl")
            if not os.path.exists(mp_path):
                mp_path = os.path.join(mind.dir, "memory_mentions.jsonl")
            summary["memory"]["mentions_archived"] = sum(1 for _ in iter_jsonl(mp_path))
            if isinstance(getattr(mind, "self_data", None), dict):
                sd = mind.self_data
                summary["memory"]["self_preferences"] = {
                    "mag": len(sd.get("mag") or []), "mag_nicht": len(sd.get("mag_nicht") or []),
                    "interessen": len(sd.get("interessen") or []), "vorhaben": len(sd.get("vorhaben") or []),
                    "eigenschaften": len(sd.get("eigenschaften") or []),
                    "selbstbild_chars": len(sd.get("selbstbild") or "")}
            arch_path = os.path.join(mind.dir, "memory_archiv.jsonl")
            summary["memory"]["archive_lines"] = sum(1 for _ in iter_jsonl(arch_path))
        except Exception as e:  # noqa: BLE001
            summary["memory"] = {"error": str(e)[:120]}
    return summary


def policy_events_summary(events):
    count = 0
    actions, reasons = {}, {}
    ms = []
    for e in events or ():
        if not isinstance(e, dict):
            continue
        count += 1
        a = e.get("action", "?")
        actions[a] = actions.get(a, 0) + 1
        r = e.get("reason")
        if r:
            reasons[r] = reasons.get(r, 0) + 1
        if isinstance(e.get("ms"), (int, float)):
            ms.append(e["ms"])
    return {"events": count, "actions": actions, "reasons": reasons,
            "mentioned_duplicates": actions.get("mention", 0),
            "new_entries": actions.get("new", 0),
            "kept_separate": actions.get("separate", 0),
            "policy_ms": _stats(ms)}


def write_run_summary(run_dir, mind=None, policy=None, phase="complete"):
    s = build_run_summary(run_dir, mind=mind, policy=policy)
    s["phase"] = phase
    if phase == "complete":
        try:
            from .chatreport import analyze
            report = analyze(run_dir)
            s["dialogue"] = {k: report[k] for k in ("counts", "review", "status", "models", "malformed")}
        except (OSError, ValueError, TypeError, AttributeError, KeyError) as err:
            s["dialogue"] = {"error": type(err).__name__}
    path = os.path.join(os.path.abspath(run_dir), "run_summary.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return s
