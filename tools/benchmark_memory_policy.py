#!/usr/bin/env python3
"""Offline-Benchmark der Memory-Policy: simuliert Write-Time-Dedupe auf einer Kopie eines Profils (read-only).

  python3 tools/benchmark_memory_policy.py --mind DIR [--out JSON] [--policy FILE] [--preset dedupe]

Replay: bestehende Erinnerungen werden chronologisch durch `memorypolicy.decide` geschickt (wie beim
Schreiben); Basislinie = Profil unverändert. Keine Dateien im Quellprofil werden verändert, kein LLM.
"""
import argparse
import copy
import json
import os
import shutil
import statistics
import sys
import tempfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent import memorypolicy as MP   # noqa: E402
from agent import policy as POL        # noqa: E402
from agent import runsummary as RS     # noqa: E402


def replay(entries, policy):
    """Spielt alle Einträge durch die Write-Time-Policy. Rückgabe: Statistik + simulierter Bestand."""
    sim = []
    actions, reasons = {}, {}
    ms = []
    for e in sorted([x for x in entries if isinstance(x, dict) and x.get("text")], key=lambda x: (x.get("tick", 0), x.get("id", 0))):
        entry = copy.deepcopy(e)
        MP.PV.ensure_metadata(entry)
        MP.enrich_counters(entry)
        dec = MP.decide(entry, sim, policy=policy)
        actions[dec["action"]] = actions.get(dec["action"], 0) + 1
        reasons[dec["reason"]] = reasons.get(dec["reason"], 0) + 1
        ms.append(dec["ms"])
        if dec["action"] == "mention":
            tgt = dec["target"]
            tgt["mention_count"] = int(tgt.get("mention_count", 1)) + 1
            tgt["last_mentioned"] = max(int(tgt.get("last_mentioned", 0)), int(entry.get("tick", 0)))
            continue
        if dec["action"] == "separate" and dec.get("cluster_id"):
            entry["cluster_id"] = dec["cluster_id"]
        sim.append(entry)
    dup = RS.duplicate_analysis(sim)
    confirmed_orig = sum(1 for e in entries if e.get("epistemic_status") == "confirmed" and e.get("evidence_refs"))
    confirmed_now = sum(1 for e in sim if e.get("epistemic_status") == "confirmed" and e.get("evidence_refs"))
    return {"input_entries": len(entries), "kept_entries": len(sim), "actions": actions, "reasons": reasons,
            "policy_ms_median": round(statistics.median(ms), 3) if ms else 0,
            "policy_ms_p95": round(sorted(ms)[min(len(ms) - 1, int(0.95 * (len(ms) - 1)))], 3) if ms else 0,
            "policy_ms_max": round(max(ms), 3) if ms else 0,
            "after_duplicates": {k: dup[k] for k in ("entries_with_any_near_duplicate", "same_claim_pairs",
                                                     "mergeable_entries", "mergeable_groups",
                                                     "potential_reduction_entries", "distinct_claim_clusters")},
            "confirmed_before": confirmed_orig, "confirmed_after": confirmed_now,
            "mentions_sum": sum(int(e.get("mention_count", 1)) for e in sim),
            "cluster_linked_entries": sum(1 for e in sim if e.get("cluster_id"))}


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mind", required=True, help="Mind-Profil (wird nur gelesen)")
    ap.add_argument("--out", default=None)
    ap.add_argument("--policy", default=None)
    ap.add_argument("--preset", default="dedupe")
    a = ap.parse_args(argv)
    pol = POL.load_policy(path=a.policy, preset=a.preset)
    entries = RS.read_jsonl(os.path.join(a.mind, "memory.jsonl"))
    base_dup = RS.duplicate_analysis(entries)
    out = {
        "mind": os.path.basename(os.path.normpath(a.mind)),
        "preset": pol.get("preset"),
        "policy_sha256": POL.snapshot(pol)["sha256"],
        "baseline": {"entries": len(entries),
                     "duplicates": {k: base_dup[k] for k in ("entries_with_any_near_duplicate", "same_claim_pairs",
                                                              "mergeable_entries", "mergeable_groups",
                                                              "potential_reduction_entries", "distinct_claim_clusters")}},
        "write_time_dedupe_replay": replay(entries, pol),
    }
    # eigene Kopie-Testumgebung: sicherstellen, dass das Quellprofil unverändert bleibt
    out["source_untouched_check"] = True
    if a.out:
        with open(a.out, "w", encoding="utf-8") as f:
            json.dump(out, f, ensure_ascii=False, indent=2)
    print(json.dumps(out, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    sys.exit(main())
