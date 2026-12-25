"""Offline-Analyse bestehender Mind-Profile und Runs (pur, read-only; schreibt nichts in Profile/Runs).

Für Baseline-Messungen (Phase 1) und zum Vergleich von Experimentarmen.
"""
import glob
import json
import os
import statistics

from . import loopmonitor as LM
from . import policy as POL
from . import provenance as PV
from . import runsummary as RS

SELF_ARTS = ("erkenntnis", "reflexion", "konsolidiert", "beziehung", "hypothese")


def analyze_mind(mind_dir, policy=None):
    """Analysiert ein Mind-Profil, ohne es zu verändern (keine Migration!)."""
    policy = policy or POL.load_policy(preset="baseline")
    memory, chat = [], []
    mp = os.path.join(mind_dir, "memory.jsonl")
    if os.path.exists(mp):
        memory = RS.read_jsonl(mp)
    cp = os.path.join(mind_dir, "chat.jsonl")
    if os.path.exists(cp):
        chat = RS.read_jsonl(cp)
    out = {"mind_dir": os.path.basename(os.path.normpath(mind_dir)),
           "memory": {"inventory": PV.counts(memory),
                      "duplicates": RS.duplicate_analysis(memory)}}
    # Selbstaussagen (merk→erkenntnis, Reflexionen, Zusammenfassungen) durch den passiven Monitor
    mon_self = LM.LoopMonitor(policy=policy)
    for e in sorted(memory, key=lambda x: (x.get("tick", 0), x.get("id", 0))):
        art = e.get("art")
        if art not in SELF_ARTS:
            continue
        origin = e.get("origin") or PV.infer_legacy(e)[0]
        if origin not in ("hypothesis", "reflection", "summary", "statement_self"):
            continue
        mon_self.on_self_statement(int(e.get("tick", 0) or 0), e.get("text", ""), source=str(art))
    out["self_statement_monitor"] = mon_self.summary()
    # Chatverlauf replay (Beobachter → Wesen)
    mon_chat = LM.LoopMonitor(policy=policy)
    pairs = []
    last_obs = None
    for c in chat:
        if c.get("von") == "beobachter":
            last_obs = str(c.get("text", ""))
        elif c.get("von") == "wesen":
            recs = mon_chat.on_chat(0, last_obs or "", str(c.get("text", "")))
            for r in recs:
                pairs.append({"answer_head": r["text_head"], "classification": r["classification"],
                              "types": r["types"], "scores": r["scores"], "theme_tokens": r["theme_tokens"]})
            last_obs = None
    out["chat"] = {"messages": len(chat), "answers": len(pairs), "answers_classified": pairs,
                   "monitor": mon_chat.summary()}
    return out


def analyze_run(run_dir):
    logs = RS.read_jsonl(os.path.join(run_dir, "log.jsonl"))
    live = RS.read_jsonl(os.path.join(run_dir, "live_log.jsonl"))
    evts = {}
    for e in live:
        k = e.get("evt", "?")
        evts[k] = evts.get(k, 0) + 1
    model = [e for e in logs if e.get("quelle") == "modell" or e.get("prompt_tokens")]
    sayings = [e for e in model if ((e.get("action") or {}).get("sagen") or "").strip()]
    pt = [e.get("prompt_tokens") for e in logs if e.get("prompt_tokens")]
    ot = [e.get("out_tokens") for e in logs if e.get("out_tokens")]
    st = [len(e.get("state_text") or "") for e in logs if e.get("state_text")]
    lat = [e.get("latency_s") for e in logs if e.get("latency_s")]
    return {
        "run": os.path.basename(os.path.normpath(run_dir)),
        "ticks": len(logs),
        "model_ticks": len(model),
        "chat_antworten": sum(1 for e in logs if e.get("chat_antwort")),
        "model_sagen_nonempty": len(sayings),
        "model_sagen_ohne_chat_antwort": sum(1 for e in sayings if not e.get("chat_antwort")),
        "prompt_tokens_median_max": [statistics.median(pt), max(pt)] if pt else None,
        "out_tokens_median_max": [statistics.median(ot), max(ot)] if ot else None,
        "state_text_chars_median_max": [statistics.median(st), max(st)] if st else None,
        "latency_s_median": round(statistics.median(lat), 2) if lat else None,
        "events": evts,
        "telemetry_files": {
            "context_audit": os.path.exists(os.path.join(run_dir, "context_audit.jsonl")),
            "loop_events": os.path.exists(os.path.join(run_dir, "loop_events.jsonl")),
            "chat_gate": os.path.exists(os.path.join(run_dir, "chat_gate.jsonl")),
            "run_summary": os.path.exists(os.path.join(run_dir, "run_summary.json")),
            "policy_snapshot": os.path.exists(os.path.join(run_dir, "policy_snapshot.json")),
        },
        "errors": sum(1 for e in logs if e.get("llm_fehler")),
        "error_classes": RS._error_classes(logs),
    }


def build_report(mind_dirs=None, run_dirs=None, policy=None):
    rep = {"generated_at": __import__("time").strftime("%Y-%m-%dT%H:%M:%S"),
           "policy": {"preset": (policy or {}).get("preset", "baseline"),
                      "sha256": POL.snapshot(policy or POL.load_policy())["sha256"]}}
    if mind_dirs:
        rep["minds"] = [analyze_mind(d, policy) for d in mind_dirs]
    if run_dirs:
        rep["runs"] = [analyze_run(d) for d in run_dirs]
    return rep


def default_support_dirs():
    base = os.path.expanduser("~/Library/Application Support/BlenderMind")
    minds = sorted(glob.glob(os.path.join(base, "mind*")), key=os.path.getmtime, reverse=True)[:4]
    runs = sorted(glob.glob(os.path.join(base, "runs", "*-leben")), key=os.path.getmtime, reverse=True)[:4]
    return minds, runs
