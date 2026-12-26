"""Passive decision provenance. Never include conversation or prompt contents."""


def trace(owner, reason, action, result, *, stage="select", target_by=None):
    if any(result.get(key) for key in ("blocked", "collided", "stuck")):
        outcome = "obstructed"
    elif result.get("arrived"):
        outcome = "arrived"
    elif result.get("interaction"):
        outcome = "interaction"
    else:
        outcome = "step"
    return dict(version=1, owner=owner, reason=reason, action=action,
                stage=stage, target_by=target_by, outcome=outcome)


def live_trace(entry, intent, forced_rest=False, continuing=False):
    source = entry["quelle"]
    action = entry["action"]["aktion"]
    result = entry["result"]
    if entry.get("llm_fehler"):
        return trace("fallback", "model_error", action, result, stage="fallback")
    if intent == "explore" and action == "warten":
        return trace("fallback", "no_exploration_target", action, result, stage="fallback")
    if source == "kommando":
        return trace("observer", "command", action, result, stage="command",
                     target_by="local" if action == "geh_zu" else None)
    if source == "modell" and action == "warten" and not intent and entry.get("warnings"):
        return trace("unknown", "validated_wait", action, result, stage="review")
    if source == "autopilot":
        reason = "forced_rest" if forced_rest else entry.get("auto_intent", "autopilot")
        step = trace("local", reason, action, result,
                     stage="continue" if continuing and not forced_rest else "select",
                     target_by="local" if action == "geh_zu" else None)
        if continuing and not forced_rest and entry.get("auto_model_goal"):
            step["initiator"] = "model"
        return step
    if source == "queue":
        return trace("model", "queued_plan", action, result, stage="continue")
    owner = {"modell": "model", "background": "local",
             "investigation": "local"}.get(source, "unknown")
    reason = (intent or "model_action") if source == "modell" else source
    return trace(owner, reason, action, result,
                 target_by="local" if action == "geh_zu" else None)


def experience_label(event):
    """Describe only the recorded action source, never infer a preference."""
    d = event.get("decision") or {}
    owner = d.get("owner")
    if owner == "local":
        if d.get("reason") == "forced_rest":
            return "körperlich erzwungene Ruhe"
        if d.get("initiator") == "model":
            return "Autopilot folgt eigener Erkundungsabsicht"
        return {"investigation": "automatische Nachprüfung", "background": "Hintergrundroutine",
                "revisit": "automatischer Wiederbesuch"}.get(d.get("reason"), "Autopilot")
    if owner == "model":
        if d.get("reason") == "queued_plan":
            return "eigener Plan, Folgeschritt"
        if d.get("target_by") == "local":
            return "eigene Absicht, Ziel automatisch gewählt"
        return "eigene Entscheidung"
    return {"observer": "Beobachterauftrag", "fallback": "technische Ersatzaktion"}.get(
        owner, "Herkunft unbekannt")
