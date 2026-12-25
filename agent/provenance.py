"""Herkunft & epistemischer Status von Gedächtniseinträgen — vollständig vom Code gesetzt (nie vom LLM).

- origin: woher stammt die Information? (world, body, perception, action_result, statement_other,
  statement_self, reflection, hypothesis, summary, unknown)
- epistemic_status: Bestätigungsstatus (confirmed, unconfirmed, hypothesized) — getrennt von origin!
- evidence_refs: Liste konkreter Ereignisse (z. B. {"kind": "chat_message", "tick": 12, ...}); leer, wenn keine.
- legacy_inferred: True, wenn Metadaten für alte Einträge nachträglich abgeleitet wurden (nie "confirmed").

Phase 1: additiv. Bestehende `art`-Werte und alle Retrieval-/Prompt-Pfade bleiben unverändert.
"""
ORIGINS = ("world", "body", "perception", "action_result", "statement_other", "statement_self",
           "reflection", "hypothesis", "summary", "unknown")
EPISTEMIC_STATUSES = ("confirmed", "unconfirmed", "hypothesized")
META_KEYS = ("origin", "epistemic_status", "evidence_refs", "legacy_inferred")


def origin_for_new(art, text=""):
    """Standard-Mapping für neue Einträge: (origin, epistemic_status)."""
    a = str(art or "").strip().lower()
    t = str(text or "").strip()
    if a == "exploration":
        return "action_result", "confirmed"
    if a == "erlebnis":
        return "world", "confirmed"
    if a in ("erkenntnis", "hypothese", "hypothesis"):
        return "hypothesis", "hypothesized"
    if a == "reflexion":
        return "reflection", "unconfirmed"
    if a == "gespraech":
        if t.startswith("Ich:"):
            return "statement_self", "unconfirmed"
        return "statement_other", "unconfirmed"
    if a in ("konsolidiert", "beziehung", "summary"):
        return "summary", "unconfirmed"
    return "unknown", "unconfirmed"


def infer_legacy(entry):
    """Leitet für alte Einträge ohne Metadaten eine Herkunft ab. Immer legacy, nie 'confirmed'."""
    o, e = origin_for_new(entry.get("art"), entry.get("text", ""))
    if o not in ORIGINS:
        o = "unknown"
    if o == "hypothesis":
        e = "hypothesized"
    else:
        e = "unconfirmed"          # keine erfundenen Bestätigungen für Altbestand
    return o, e


def metadata(origin, epistemic_status=None, evidence_refs=None, legacy_inferred=False):
    if origin not in ORIGINS:
        raise ValueError(f"unbekannte origin: {origin!r}")
    if epistemic_status is None:
        epistemic_status = "hypothesized" if origin == "hypothesis" else "unconfirmed"
    if epistemic_status not in EPISTEMIC_STATUSES:
        raise ValueError(f"unbekannter epistemic_status: {epistemic_status!r}")
    refs = []
    for r in evidence_refs or []:
        if isinstance(r, dict):
            refs.append(dict(r))
    return {"origin": origin, "epistemic_status": epistemic_status,
            "evidence_refs": refs, "legacy_inferred": bool(legacy_inferred)}


def ensure_metadata(entry):
    """Ergänzt fehlende Metadatenfelder rückwärtskompatibel (idempotent). Rückgabe: geändert?"""
    if not isinstance(entry, dict):
        return False
    changed = False
    if entry.get("origin") not in ORIGINS:
        o, e = infer_legacy(entry)
        entry["origin"] = o
        if entry.get("epistemic_status") not in EPISTEMIC_STATUSES:
            entry["epistemic_status"] = e
        # Altbestand: Metadaten nachträglich abgeleitet → legacy_inferred, keine Belege erfinden
        entry["legacy_inferred"] = True
        entry.setdefault("evidence_refs", [])
        changed = True
    else:
        if entry.get("epistemic_status") not in EPISTEMIC_STATUSES:
            entry["epistemic_status"] = "hypothesized" if entry["origin"] == "hypothesis" else "unconfirmed"
            changed = True
        if not isinstance(entry.get("evidence_refs"), list):
            entry["evidence_refs"] = []
            changed = True
        if "legacy_inferred" not in entry:
            entry["legacy_inferred"] = False
            changed = True
    return changed


def validate_metadata(entry):
    """Liste von Fehlermeldungen (leer = ok)."""
    errs = []
    if not isinstance(entry, dict):
        return ["Eintrag ist kein Objekt"]
    if entry.get("origin") not in ORIGINS:
        errs.append(f"origin ungültig: {entry.get('origin')!r}")
    if entry.get("epistemic_status") not in EPISTEMIC_STATUSES:
        errs.append(f"epistemic_status ungültig: {entry.get('epistemic_status')!r}")
    if not isinstance(entry.get("evidence_refs"), list):
        errs.append("evidence_refs ist keine Liste")
    if not isinstance(entry.get("legacy_inferred"), bool):
        errs.append("legacy_inferred ist kein bool")
    return errs


def counts(entries):
    """Zählungen für Inventare/Berichte: arts, origins, epistemic, legacy, validated."""
    arts, origins, epistemic = {}, {}, {}
    legacy = 0
    for e in entries or []:
        if not isinstance(e, dict):
            continue
        a = str(e.get("art", "?"))
        arts[a] = arts.get(a, 0) + 1
        if e.get("origin") not in ORIGINS:
            o, ep = infer_legacy(e)
            legacy += 1
        else:
            o, ep = e.get("origin"), e.get("epistemic_status") or ("hypothesized" if e.get("origin") == "hypothesis" else "unconfirmed")
        origins[o] = origins.get(o, 0) + 1
        epistemic[ep] = epistemic.get(ep, 0) + 1
        if e.get("legacy_inferred"):
            legacy += 1 if e.get("origin") in ORIGINS else 0
    return {"n": len(entries or []), "arts": arts, "origins": origins, "epistemic_status": epistemic,
            "entries_with_legacy_inferred": legacy}
