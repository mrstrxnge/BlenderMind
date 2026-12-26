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


def read_jsonl(path):
    out = []
    if not path or not os.path.exists(path):
        return out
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
                out.append(obj)
    return out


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
    exact, same_claim, conflict, similar_other = 0, 0, 0, 0
    reasons = {}
    examples = []
    dsu = _DSU(n)
    flagged = set()
    for i in range(n):
        for j in range(i):
            a, b = rows[i]["text"], rows[j]["text"]
            if " ".join(a.lower().split()) == " ".join(b.lower().split()):
                exact += 1
                dsu.union(i, j)
                flagged.add(i)
                flagged.add(j)
                continue
            rep = SIM.compare_claims(a, b, jaccard_min=jaccard_same, trigram_min=trigram_same)
            if rep["same_claim"]:
                same_claim += 1
                dsu.union(i, j)
                flagged.add(i)
                flagged.add(j)
                if len(examples) < 6:
                    examples.append({"kind": "same_claim", "jaccard": rep["jaccard"], "a": a[:80], "b": b[:80]})
            elif rep["similar"] and rep["meaning_conflict"]:
                conflict += 1
                for r in rep["reasons"]:
                    reasons[r] = reasons.get(r, 0) + 1
            elif rep["similar"]:
                similar_other += 1
    groups = {}
    for k in range(n):
        groups.setdefault(dsu.find(k), []).append(k)
    merge_groups = sorted([len(v) for v in groups.values() if len(v) > 1], reverse=True)
    mergeable_entries = sum(merge_groups)
    total_pairs = n * (n - 1) // 2
    return {"entries": n, "pairs": total_pairs, "exact_duplicate_pairs": exact,
            "same_claim_pairs": same_claim, "similar_but_meaning_conflict_pairs": conflict,
            "similar_other_pairs": similar_other, "conflict_reasons": reasons,
            "entries_with_any_near_duplicate": _count_entries_with_dup(rows, jaccard_same, trigram_same),
            "mergeable_entries": mergeable_entries, "mergeable_groups": len(merge_groups),
            "mergeable_largest_groups": merge_groups[:5],
            "potential_reduction_entries": max(0, mergeable_entries - len(merge_groups)),
            "distinct_claim_clusters": len(groups),
            "examples": examples}


def _count_entries_with_dup(rows, jaccard_same, trigram_same):
    flagged = set()
    for i in range(len(rows)):
        for j in range(i):
            if i in flagged and j in flagged:
                continue
            rep = SIM.compare_claims(rows[i]["text"], rows[j]["text"], jaccard_min=jaccard_same, trigram_min=trigram_same)
            if rep["same_claim"] or rep["similar"]:
                flagged.add(i)
                flagged.add(j)
    return len(flagged)


def _error_classes(logs):
    """Zählt Inferenzfehler je Klasse (neues Feld llm_fehler_art; alte Logs per Textklassifikation)."""
    try:
        from . import brain as B
    except Exception:  # noqa: BLE001
        B = None
    out = {}
    for e in logs or []:
        if not e.get("llm_fehler"):
            continue
        cls = e.get("llm_fehler_art") or ((e.get("llm_diag") or {}).get("error_class"))
        if not cls:
            cls = B.classify_error_text(e.get("llm_fehler")) if B is not None else "unknown"
        out[cls] = out.get(cls, 0) + 1
    return out


def gate_summary(events):
    ev = [e for e in (events or []) if isinstance(e, dict)]
    acts, kinds, tries = {}, {}, []
    published_texts = []
    for e in ev:
        a = e.get("action", "?")
        acts[a] = acts.get(a, 0) + 1
        k = e.get("kind")
        if k:
            kinds[k] = kinds.get(k, 0) + 1
        if a in ("published", "published_after_max_tries") and isinstance(e.get("retries"), int):
            tries.append(e["retries"])
        if a in ("published", "published_after_max_tries") and isinstance(e.get("published"), str):
            published_texts.append(e["published"])
    # grobe Themenvielfalt: verschiedene Content-Tokens über alle veröffentlichten Antworten
    theme_tokens = set()
    try:
        for t in published_texts:
            theme_tokens.update(SIM.content_tokens(t))
    except Exception:  # noqa: BLE001
        pass
    return {"events": len(ev), "by_action": acts, "kinds": kinds,
            "published": acts.get("published", 0), "published_after_max_tries": acts.get("published_after_max_tries", 0),
            "discarded_attempts": acts.get("discard_retry", 0), "no_answer_ticks": acts.get("no_answer", 0),
            "retries_on_published": _stats(tries),
            "responses_replaced_by_gate": acts.get("discard_retry", 0),
            "published_theme_tokens_unique": len(theme_tokens)}


def build_run_summary(run_dir, mind=None, policy=None):
    rd = os.path.abspath(run_dir)
    logs = read_jsonl(os.path.join(rd, "log.jsonl"))
    audits = read_jsonl(os.path.join(rd, "context_audit.jsonl"))
    loops = read_jsonl(os.path.join(rd, "loop_events.jsonl"))
    gates = read_jsonl(os.path.join(rd, "chat_gate.jsonl"))
    pol_events = read_jsonl(os.path.join(rd, "memory_policy.jsonl"))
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
    model = [e for e in logs if e.get("quelle") == "modell" or e.get("prompt_tokens")]
    sayings = [e for e in model if ((e.get("action") or {}).get("sagen") or "").strip()]
    chat_yes = sum(1 for e in logs if e.get("chat_antwort"))
    summary = {
        "schema": 1,
        "run": os.path.basename(rd),
        "generated_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
        "policy": {"preset": (snap or {}).get("preset", (policy or {}).get("preset")),
                   "sha256": (snap or {}).get("sha256") or (POL.snapshot(policy)["sha256"] if policy else None),
                   "version": (snap or {}).get("version", (policy or {}).get("version"))},
        "meta": {"model": meta.get("model"), "duration_s": meta.get("dauer_s"), "scripted": meta.get("scripted"),
                 "error": bool(meta.get("error"))},
        "ticks": {"total": len(logs), "model": len(model),
                  "queue": sum(1 for e in logs if e.get("quelle") == "queue"),
                  "autopilot": sum(1 for e in logs if e.get("quelle") == "autopilot"),
                  "kommando": sum(1 for e in logs if e.get("quelle") == "kommando"),
                  "chat_antworten": chat_yes, "model_sagen_nonempty": len(sayings),
                  "model_sagen_ohne_chat_antwort": sum(1 for e in sayings if not e.get("chat_antwort")),
                  "llm_fehler": sum(1 for e in logs if e.get("llm_fehler")),
                  "llm_fehler_by_class": _error_classes(logs)},
        "tokens": {"prompt_tokens": _stats([e.get("prompt_tokens") for e in logs]),
                   "out_tokens": _stats([e.get("out_tokens") for e in logs]),
                   "latency_s": _stats([e.get("latency_s") for e in logs]),
                   "state_text_chars": _stats([len(e.get("state_text") or "") for e in logs if e.get("state_text")])},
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
            summary["memory"]["mentions_archived"] = len(read_jsonl(mp_path)) if os.path.exists(mp_path) else 0
            if isinstance(getattr(mind, "self_data", None), dict):
                sd = mind.self_data
                summary["memory"]["self_preferences"] = {
                    "mag": len(sd.get("mag") or []), "mag_nicht": len(sd.get("mag_nicht") or []),
                    "interessen": len(sd.get("interessen") or []), "vorhaben": len(sd.get("vorhaben") or []),
                    "eigenschaften": len(sd.get("eigenschaften") or []),
                    "selbstbild_chars": len(sd.get("selbstbild") or "")}
            arch_path = os.path.join(mind.dir, "memory_archiv.jsonl")
            summary["memory"]["archive_lines"] = len(read_jsonl(arch_path)) if os.path.exists(arch_path) else 0
        except Exception as e:  # noqa: BLE001
            summary["memory"] = {"error": str(e)[:120]}
    return summary


def policy_events_summary(events):
    ev = [e for e in (events or []) if isinstance(e, dict)]
    actions, reasons = {}, {}
    ms = []
    for e in ev:
        a = e.get("action", "?")
        actions[a] = actions.get(a, 0) + 1
        r = e.get("reason")
        if r:
            reasons[r] = reasons.get(r, 0) + 1
        if isinstance(e.get("ms"), (int, float)):
            ms.append(e["ms"])
    return {"events": len(ev), "actions": actions, "reasons": reasons,
            "mentioned_duplicates": actions.get("mention", 0),
            "new_entries": actions.get("new", 0),
            "kept_separate": actions.get("separate", 0),
            "policy_ms": _stats(ms)}


def write_run_summary(run_dir, mind=None, policy=None):
    s = build_run_summary(run_dir, mind=mind, policy=policy)
    path = os.path.join(os.path.abspath(run_dir), "run_summary.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(s, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return s
