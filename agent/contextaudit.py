"""Kontextquellen-Audit (pur): misst, welche Kanäle wie viel Text in den Zustand/die Anfrage geben und
wo dieselben Inhalte mehrfach vorkommen. Phase 1: nur messen — kein Prompt wird verändert.

Tokenzahlen sind ausdrücklich Schätzungen (chars/4, kein Tokenizer) und werden so gekennzeichnet.
"""
import re
import statistics

from . import similarity as SIM

EST_CHARS_PER_TOKEN = 4
LABEL_PREFIXES = (
    "Erinnerung:", "Unverlierbar:", "Chatverlauf (zuletzt):", "Beobachter sagt:", "AUFGABE JETZT:",
    "Beobachter (zweiter Charakter, orange):", "Selbstbild:", "Dein Stand (Handoff von Tick", "Wichtige Ereignisse:",
    "Entwicklungen:", "Entscheidungen:", "Laufende Aufgaben:", "Fakten:", "Ereigniserinnerungen (Aussagen sind unbestätigt):",
    "Notizbuch:", "Letzte Aktion:", "Davor:", "Hinweis:", "Auftrag (vom Beobachter):", "Interessen:", "Du bist:",
    "Gemessene Kartenänderungen:", "Simulation:", "Achtung:", "Abstände Boden", "Tick ",
)
_AGE_RE = re.compile(r"^\[(?:jetzt|vor \d+ Ticks?|[0-9]{4}-[0-9]{2}-[0-9]{2} [0-9]{2}:[0-9]{2})\]\s*")


def est_tokens(chars):
    return round(float(chars) / EST_CHARS_PER_TOKEN, 1)


def strip_label(line):
    s = " ".join(str(line or "").split())
    changed = True
    while changed:
        changed = False
        s2 = _AGE_RE.sub("", s)
        if s2 != s:
            s = s2
            changed = True
        for p in LABEL_PREFIXES:
            if s.startswith(p):
                s = s[len(p):].lstrip(" :·—")
                changed = True
        if s.startswith("Ich:") or s.startswith("Beobachter:"):
            s = s.split(":", 1)[1].lstrip()
            changed = True
    return s.strip()


def _units(section_lines):
    """Zerlegt Abschnittszeilen in einzelne Textbeobachtungen (Chatverlauf an ' · ' trennen)."""
    out = []
    for line in section_lines or []:
        s = str(line or "")
        parts = s.split(" · ") if s.startswith("Chatverlauf") else [s]
        for p in parts:
            t = strip_label(p)
            if len(t) >= 8:
                out.append(t)
    return out


REDUNDANCY_PAIRS = (
    ("memory", "chat_history"), ("memory", "chat_current"), ("handoff", "memory"),
    ("remarkable", "memory"), ("remarkable", "handoff"), ("self", "chat_history"),
    ("episodes", "memory"), ("episodes", "handoff"), ("memory", "memory"),
)


def build_audit(tick, sections, *, total_chars=None, budget_tokens_est=1400, memory_ids=None,
                remarkable_served=None, duplicate_threshold=0.65):
    """sections: geordnetes dict name -> Liste von Zeilen (so wie sie im Zustandstext ankommen)."""
    sec_chars = {}
    for name, lines in sections.items():
        sec_chars[name] = sum(len(str(x)) for x in (lines or []))
    section_chars_total = sum(sec_chars.values())
    if total_chars is None:
        total_chars = section_chars_total
    core_chars = max(0, int(total_chars) - section_chars_total)

    # Redundanz: Textbeobachtungen zwischen Kanälen vergleichen
    units = {name: _units(lines) for name, lines in sections.items()}
    prepared = {}
    def claim(text):
        if text not in prepared:
            prepared[text] = SIM.Claim(text)
        return prepared[text]

    duplicates = []
    for a, b in REDUNDANCY_PAIRS:
        ua, ub = units.get(a, []), units.get(b, [])
        for i, x in enumerate(ua):
            for j, y in enumerate(ub):
                if a == b and j <= i:
                    continue
                rep = SIM.compare_prepared(claim(x), claim(y), jaccard_min=duplicate_threshold, similar_only=True)
                if rep is not None:
                    duplicates.append({"a": a, "b": b, "jaccard": rep["jaccard"], "trigram": rep["trigram"],
                                       "same_claim": rep["same_claim"], "reasons": rep["reasons"],
                                       "a_head": x[:90], "b_head": y[:90]})
                    if len(duplicates) >= 20:
                        break
            if len(duplicates) >= 20:
                break
    total_tok_est = est_tokens(total_chars)
    rec = {
        "tick": int(tick),
        "token_estimate_method": "chars/4 (Schätzung, kein Tokenizer)",
        "budget_tokens_est": budget_tokens_est,
        "over_budget_est": bool(total_tok_est > float(budget_tokens_est)),
        "total_chars": int(total_chars),
        "total_tokens_est": total_tok_est,
        "section_chars": sec_chars,
        "section_tokens_est": {k: est_tokens(v) for k, v in sec_chars.items()},
        "core_chars": core_chars,
        "core_tokens_est": est_tokens(core_chars),
        "duplicate_count": len(duplicates),
        "duplicates": duplicates,
        "memory_ids_served": list(memory_ids or []),
        "remarkable_served": [str(x)[:60] for x in (remarkable_served or [])],
    }
    return rec


def compact(record):
    """Kurzform für log.jsonl (ohne Duplikattexte)."""
    if not record:
        return None
    return {"total_chars": record["total_chars"], "total_tokens_est": record["total_tokens_est"],
            "over_budget_est": record["over_budget_est"], "duplicate_count": record["duplicate_count"],
            "section_tokens_est": record["section_tokens_est"], "core_tokens_est": record["core_tokens_est"],
            "token_estimate_method": record["token_estimate_method"]}


def _stats(vals):
    vals = [v for v in vals if isinstance(v, (int, float))]
    if not vals:
        return None
    s = sorted(vals)
    return {"n": len(s), "min": round(float(s[0]), 2), "median": round(float(statistics.median(s)), 2),
            "p95": round(float(s[min(len(s) - 1, int(0.95 * (len(s) - 1)))]), 2), "max": round(float(s[-1]), 2),
            "mean": round(float(sum(s) / len(s)), 2)}


def summarize(records):
    # Keep numeric columns for exact percentiles, not the duplicate text payloads.
    served, remark = {}, {}
    total, chars, duplicates = [], [], []
    columns = {}
    over = 0
    for r in records or ():
        if not isinstance(r, dict):
            continue
        if not total:
            method = r.get("token_estimate_method")
            budget = r.get("budget_tokens_est")
        sections = r.get("section_tokens_est") or {}
        for key in sections:
            if key not in columns:
                columns[key] = [0] * len(total)
        for key, values in columns.items():
            values.append(sections.get(key, 0))
        total.append(r.get("total_tokens_est", 0))
        chars.append(r.get("total_chars", 0))
        duplicates.append(r.get("duplicate_count", 0))
        over += bool(r.get("over_budget_est"))
        for mid in r.get("memory_ids_served") or []:
            served[str(mid)] = served.get(str(mid), 0) + 1
        for t in r.get("remarkable_served") or []:
            remark[t] = remark.get(t, 0) + 1
    if not total:
        return {"n": 0}
    sections = sorted(columns)
    return {
        "n": len(total),
        "token_estimate_method": method,
        "budget_tokens_est": budget,
        "total_tokens_est": _stats(total),
        "total_chars": _stats(chars),
        "section_tokens_est": {k: _stats(columns[k]) for k in sections},
        "section_share_pct_est": {k: _stats(v/t*100.0 if t else 0.0
                                           for v,t in zip(columns[k],total)) for k in sections},
        "over_budget_ticks": over,
        "duplicate_pairs_per_tick": _stats(duplicates),
        "ticks_with_duplicates": sum(v > 0 for v in duplicates),
        "memory_served_top": [{"id": k, "n": v} for k, v in sorted(served.items(), key=lambda kv: (-kv[1], kv[0]))[:10]],
        "memory_served_unique": len(served),
        "remarkable_served_top": [{"text": k, "n": v} for k, v in sorted(remark.items(), key=lambda kv: (-kv[1], kv[0]))[:8]],
    }
