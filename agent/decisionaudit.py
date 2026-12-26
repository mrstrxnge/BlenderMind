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
        return trace("local", reason, action, result,
                     stage="continue" if continuing and not forced_rest else "select",
                     target_by="local" if action == "geh_zu" else None)
    if source == "queue":
        return trace("model", "queued_plan", action, result, stage="continue")
    owner = {"modell": "model", "background": "local",
             "investigation": "local"}.get(source, "unknown")
    reason = (intent or "model_action") if source == "modell" else source
    return trace(owner, reason, action, result,
                 target_by="local" if action == "geh_zu" else None)
