"""Zentrale, versionierte Cognitive Policy (pur). Presets = experimentelle Arme.

Phase 1 nutzt nur: similarity (Schwellen des Monitors), loop_monitor.enabled, context_audit.*.
Alle übrigen Felder sind für Phase 2–5 vorbereitet und noch NICHT verhaltenswirksam.
Jeder Run schreibt einen Snapshot (policy_snapshot.json) mit Hash.
"""
import copy
import hashlib
import json
import os

VERSION = 1

DEFAULTS = {
    "version": VERSION,
    "preset": "baseline",
    "similarity": {
        "jaccard_same": 0.70, "trigram_same": 0.80, "similar_min_jaccard": 0.50,
        "echo_jaccard": 0.65, "echo_trigram": 0.80, "prompt_jaccard_same": 0.50,
        "prompt_different_max": 0.35,
        "opener_tokens": 3, "opener_loop_min": 3, "echo_window": 3,
        "theme_window": 5, "theme_min_count": 3,
    },
    "loop_monitor": {"enabled": True, "streams": ["chat", "self_statement", "free_speech"]},
    "context_audit": {"enabled": True, "budget_tokens_est": 1400, "duplicate_threshold": 0.65},
    "dedupe": {"enabled": False, "max_compare": 120, "similar_show": 0.65},
    "habituation": {"enabled": False, "factor": 0.65, "floor": 0.25, "cooldown_ticks": 20,
                    "recovery_half_life_ticks": 150, "identity_protection": "persistence_only"},
    "chat_gate": {"filter": False, "max_tries": 1, "log_events": True, "cross_session_filter": False},
    "active_intervention": {"enabled": False, "max_retries": 0},
    "reality_grounding": {"contradiction_monitor": False},
    "sampling": {"overrides": {}},
    "archive": {"consolidate_ticks": 50, "archive_after_ticks": 450},
}

PRESETS = {
    "baseline": {},                                                          # Phase 1: nur beobachten
    "dedupe": {"dedupe": {"enabled": True}},
    "homeostasis": {"dedupe": {"enabled": True}, "habituation": {"enabled": True}},
    "active": {"dedupe": {"enabled": True}, "habituation": {"enabled": True},
               "active_intervention": {"enabled": True, "max_retries": 1}},
}


def _deep_merge(base, over, path="policy"):
    if not isinstance(over, dict):
        raise ValueError(f"{path}: Objekt erwartet")
    for k, v in over.items():
        if k not in base:
            # unbekannte Schlüssel ablehnen (Tippfehler-Schutz), außer version/preset
            if k in ("version", "preset"):
                base[k] = copy.deepcopy(v)
                continue
            raise ValueError(f"{path}.{k}: unbekannter Schlüssel")
        if isinstance(base[k], dict):
            _deep_merge(base[k], v, f"{path}.{k}")
        else:
            if isinstance(base[k], bool) and not isinstance(v, bool):
                raise ValueError(f"{path}.{k}: Boolean erwartet")
            base[k] = copy.deepcopy(v)
    return base


def load_policy(path=None, preset=None):
    """DEFAULTS ← PRESET ← Datei. preset=None + path=None → 'baseline'."""
    p = copy.deepcopy(DEFAULTS)
    name = preset
    if path:
        with open(path, encoding="utf-8") as f:
            user = json.load(f)
        if not isinstance(user, dict):
            raise ValueError("Policy-Datei: JSON-Objekt erwartet")
        name = name or user.get("preset")
        p["preset"] = name or "baseline"
        _deep_merge(p, user, "policy")
    if name:
        if not isinstance(name, str) or name not in PRESETS:
            raise ValueError(f"unbekanntes Preset: {name!r} (erlaubt: {', '.join(PRESETS)})")
        _deep_merge(p, copy.deepcopy(PRESETS[name]), "preset")
        p["preset"] = name
    p["chat_gate"].update(filter=False, max_tries=1)  # legacy options cannot activate a filter
    p["version"] = VERSION
    return p


def get(policy, dotted, default=None):
    cur = policy
    for part in dotted.split("."):
        if not isinstance(cur, dict) or part not in cur:
            return default
        cur = cur[part]
    return cur


def canonical_json(policy):
    return json.dumps(policy, ensure_ascii=False, sort_keys=True, separators=(",", ":"))


def snapshot(policy):
    """Snapshot-Datensatz für einen Run (enthält die volle, tatsächlich geladene Policy + Hash)."""
    cj = canonical_json(policy)
    return {"schema": 1, "generated_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
            "preset": policy.get("preset"), "version": policy.get("version"),
            "sha256": hashlib.sha256(cj.encode("utf-8")).hexdigest()[:16],
            "policy": copy.deepcopy(policy)}


def write_snapshot(run_dir, policy):
    os.makedirs(run_dir, exist_ok=True)
    snap = snapshot(policy)
    path = os.path.join(run_dir, "policy_snapshot.json")
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        json.dump(snap, f, ensure_ascii=False, indent=2)
    os.replace(tmp, path)
    return snap
