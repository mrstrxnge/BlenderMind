"""Konservative Write-Time-Memory-Policy (pur; kein bpy, kein Modell, kein Netz).

Entscheidet beim Schreiben einer neuen Erinnerung, ob sie
- NEU ist (eigener Eintrag),
- nur eine weitere ERWÄHNUNG einer bestehenden Aussage ist (mention: bestehender Eintrag wird gezählt,
  Originaltext wird in memory_mentions.jsonl archiviert — keine unkontrolliert wachsenden Arrays),
- VERWANDT ist (bleibt eigener Eintrag, bekommt nur eine nicht-autoritative cluster_id zur Gruppierung),
- GESCHÜTZT ist (tatsächliche Ereignisse/Erfahrungen werden nie allein wegen Textähnlichkeit zusammengeführt).

Grundsatz: im Zweifel beide Einträge erhalten. Wiederholung wertet nie auf. Keine LLM-Aufrufe.
"""
import hashlib
import time

from . import provenance as PV
from . import similarity as SIM

# Gruppen, innerhalb derer eine Erwähnung überhaupt möglich ist (Herkunft + epistemischer Status müssen passen)
CONFIRMED_ORIGINS = frozenset({"world", "action_result", "perception", "body"})
SELF_ORIGINS = frozenset({"statement_self", "reflection", "hypothesis", "summary"})
OTHER_ORIGINS = frozenset({"statement_other"})
PROTECTED_ARTS = frozenset({"exploration"})          # Navigationsereignisse: kein Text-Dedupe
PROTECTED_ORIGINS = CONFIRMED_ORIGINS               # bestätigte Ereignisse nur bei identischem Beleg verschmelzen

REASON_TEXT = {
    "exact_duplicate": "exakte Textgleichheit (normalisiert), gleiche Herkunft & Status",
    "same_claim": "gleiche Aussage (lexikalisch + Guards), gleiche Herkunft & Status",
    "protected_event": "geschütztes Ereignis (unabhängige Erfahrung/Begehung) → bleibt eigenständig",
    "cross_group": "ähnlich, aber andere Herkunfts-/Statusgruppe → bleibt eigenständig",
    "guard_conflict": "ähnlich, aber Bedeutungs-/Entwicklungs-Guard → bleibt eigenständig",
    "below_threshold": "unter Ähnlichkeitsschwelle → neu",
}


def _norm_exact(text):
    return " ".join(str(text or "").lower().split())


def origin_group(entry):
    o = entry.get("origin") or PV.infer_legacy(entry)[0]
    if o in CONFIRMED_ORIGINS:
        return "confirmed"
    if o in SELF_ORIGINS:
        return "self"
    if o in OTHER_ORIGINS:
        return "other"
    return "unknown"


def is_protected(entry):
    return entry.get("art") in PROTECTED_ARTS or entry.get("origin") in PROTECTED_ORIGINS


def _evidence_key(entry):
    refs = entry.get("evidence_refs") or []
    try:
        return sorted(repr(sorted(r.items())) if isinstance(r, dict) else repr(r) for r in refs)
    except Exception:  # noqa: BLE001
        return []


def _cluster_id(a, b):
    ents = sorted(set(SIM.primary_entities(a.get("text", ""), 3)) | set(SIM.primary_entities(b.get("text", ""), 3)))
    if not ents:
        ents = sorted(set(SIM.content_tokens(a.get("text", ""))[:3]) | set(SIM.content_tokens(b.get("text", ""))[:3]))
    return "cl-" + hashlib.sha1("|".join(ents).encode("utf-8")).hexdigest()[:8]


def counters_default(tick, origin=None, confirmed=False, evidence_refs=None):
    return {
        "mention_count": 1,
        "evidence_count": len(evidence_refs or []) if confirmed else 0,
        "served_count": 0,
        "last_mentioned": int(tick),
        "last_confirmed": int(tick) if confirmed else None,
        "last_served": None,
    }


def enrich_counters(entry):
    """Ergänzt fehlende Zählerfelder rückwärtskompatibel (idempotent). Keine erfundenen Belege/Confirmed."""
    if not isinstance(entry, dict):
        return False
    changed = False
    tick = int(entry.get("tick", 0) or 0)
    if "mention_count" not in entry:
        entry["mention_count"] = max(1, int(entry.get("n", 1) or 1))
        changed = True
    if "evidence_count" not in entry:
        entry["evidence_count"] = 0          # Altbestand: keine erfundenen Bestätigungen
        changed = True
    if "served_count" not in entry:
        entry["served_count"] = 0
        changed = True
    if "last_mentioned" not in entry:
        entry["last_mentioned"] = max(tick, int(entry.get("zuletzt", tick) or tick))
        changed = True
    if "last_confirmed" not in entry:
        entry["last_confirmed"] = None
        changed = True
    if "last_served" not in entry:
        entry["last_served"] = None
        changed = True
    return changed


def decide(new_entry, existing, *, policy=None, max_compare=120):
    """Entscheidet über eine neue Erinnerung gegen bestehende Einträge.

    Rückgabe: dict(action='mention'|'new'|'separate', target=<entry|None>, reason=<key>, rep=<dict|None>,
                  cluster_id=<str|None>, compared=<int>, ms=<float>)
    """
    t0 = time.time()
    pol = ((policy or {}).get("similarity") or {})
    j_same = float(pol.get("jaccard_same", 0.70))
    t_same = float(pol.get("trigram_same", 0.80))
    j_min = float(pol.get("similar_min_jaccard", 0.50))
    dup_thr = float(((policy or {}).get("dedupe") or {}).get("similar_show", 0.65))

    group = origin_group(new_entry)
    epi = new_entry.get("epistemic_status") or ("hypothesized" if new_entry.get("origin") == "hypothesis" else "unconfirmed")
    protected_new = is_protected(new_entry)
    norm_new = _norm_exact(new_entry.get("text"))
    ev_new = _evidence_key(new_entry)

    limit = max(1, int(max_compare))
    # Lists are already chronological. Avoid copying the entire profile for a short tail.
    rows = existing or ()
    if not isinstance(rows, (list, tuple)):
        rows = list(rows)
    candidate = None
    compared = 0
    similar_other = None      # ähnliches, aber nicht mergebares Gegenstück (für cluster_id)

    for e in reversed(rows):
        if compared >= limit:
            break
        if not isinstance(e, dict) or e.get("superseded_by"):
            continue
        compared += 1
        text_e = e.get("text", "")
        exact = _norm_exact(text_e) == norm_new
        rep = None
        if not exact:
            if candidate is None:
                candidate = SIM.Claim(new_entry.get("text", ""))
            rep = SIM.compare_prepared(SIM.Claim(text_e), candidate, jaccard_min=j_same,
                                       trigram_min=t_same, similar_min_jaccard=j_min, similar_only=True)
            if rep is None:
                continue
        # Ab hier: exakt oder lexikalisch ähnlich
        same_group = origin_group(e) == group and (e.get("epistemic_status") or "unconfirmed") == epi
        prot_e = is_protected(e)
        if protected_new or prot_e:
            # Geschützte Ereignisse: nur verschmelzen, wenn es sich um denselben Beleg handelt (Duplikat-Schreibvorgang)
            same_event = protected_new and prot_e and ev_new and _evidence_key(e) == ev_new
            if exact and same_event:
                return {"action": "mention", "target": e, "reason": "exact_duplicate", "rep": rep,
                        "cluster_id": None, "compared": compared, "ms": round((time.time() - t0) * 1000, 2)}
            similar_other = e
            continue
        if not same_group:
            similar_other = e
            continue
        if exact:
            return {"action": "mention", "target": e, "reason": "exact_duplicate", "rep": None,
                    "cluster_id": None, "compared": compared, "ms": round((time.time() - t0) * 1000, 2)}
        if rep["same_claim"]:
            return {"action": "mention", "target": e, "reason": "same_claim", "rep": rep,
                    "cluster_id": None, "compared": compared, "ms": round((time.time() - t0) * 1000, 2)}
        # ähnlich, aber Guard-Konflikt (Bedeutung/Entwicklung) → eigenständig, ggf. als verwandt markieren
        if rep["similar"] and (rep["meaning_conflict"] or rep["jaccard"] >= dup_thr):
            similar_other = e
        # weiter suchen: evtl. gibt es einen anderen sicheren Treffer

    out = {"action": "new", "target": None, "reason": "below_threshold", "rep": None, "cluster_id": None,
           "compared": compared, "ms": round((time.time() - t0) * 1000, 2)}
    if similar_other is not None:
        out["action"] = "separate"
        e = similar_other
        rep = SIM.compare_claims(e.get("text", ""), new_entry.get("text", ""), jaccard_min=j_same, trigram_min=t_same)
        out["rep"] = rep
        if is_protected(new_entry) or is_protected(e):
            out["reason"] = "protected_event"
        elif origin_group(e) != group or (e.get("epistemic_status") or "unconfirmed") != epi:
            out["reason"] = "cross_group"
        else:
            out["reason"] = "guard_conflict"
        if out["reason"] != "protected_event":
            out["cluster_id"] = e.get("cluster_id") or _cluster_id(e, new_entry)
    return out


def repair_supersession(entries):
    """Stellt superseded_by-Verknüpfungen aus aus_id wieder her (Crash-Konsistenz, idempotent) und
    entfernt ungültige/zyklische Verweise. Rückgabe: Anzahl geänderter Einträge.

    Reihenfolge: Eine Konsolidierung wird zuerst als Eintrag mit aus_id angehängt, danach werden die
    Quellen superseded. Bricht der Prozess dazwischen ab, stellt dieser Repair beim nächsten Laden
    die Verknüpfung wieder her."""
    if not isinstance(entries, list):
        return 0
    by_id = {e.get("id"): e for e in entries if isinstance(e, dict) and e.get("id") is not None}
    changed = 0

    def _confirmed(e):
        return e.get("epistemic_status") == "confirmed" and bool(e.get("evidence_refs"))

    # 1) Quellen aus Zusammenfassungen nachtragen
    for e in entries:
        if not isinstance(e, dict):
            continue
        for sid in e.get("aus_id") or []:
            src = by_id.get(sid)
            if src is None or src is e or src.get("superseded_by") or _confirmed(src):
                continue
            src["superseded_by"] = e.get("id")
            src.setdefault("superseded_reason", "konsolidiert")
            changed += 1

    # 2) Zyklen / Selbstbezüge / unauflösbare Ketten entfernen (Quelle wird wieder aktiv)
    for e in entries:
        if not isinstance(e, dict) or not e.get("superseded_by"):
            continue
        seen = set()
        cur = e
        bad = False
        while isinstance(cur, dict) and cur.get("superseded_by"):
            nxt = cur.get("superseded_by")
            key = id(cur)
            if key in seen:
                bad = True
                break
            seen.add(key)
            if nxt in ("stale", None):
                break
            if nxt not in by_id:
                bad = True
                break
            cur = by_id[nxt]
            if len(seen) > len(entries) + 2:
                bad = True
                break
        if bad:
            e.pop("superseded_by", None)
            e.pop("superseded_at", None)
            e.pop("superseded_reason", None)
            changed += 1
    return changed
