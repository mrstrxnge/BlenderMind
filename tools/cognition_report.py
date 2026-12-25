#!/usr/bin/env python3
"""CLI: Offline-Analyse von Mind-Profilen & Runs (read-only).

  python3 tools/cognition_report.py                       # Standardpfade (Application Support, letzte 4)
  python3 tools/cognition_report.py --mind DIR --run DIR  # gezielt
  python3 tools/cognition_report.py --all --json out.json # alles als JSON
  python3 tools/cognition_report.py --mind DIR --preset homeostasis
"""
import argparse
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent import cognitionreport as CR  # noqa: E402
from agent import policy as POL          # noqa: E402


def _line(label, val):
    print(f"{label:<42} {val}")


def print_mind(m):
    print(f"\n=== MIND {m['mind_dir']} ===")
    inv = m["memory"]["inventory"]
    _line("Erinnerungen", inv["n"])
    _line("arten", inv["arts"])
    _line("herkunft (legacy abgeleitet, falls alt)", inv["origins"])
    _line("epistemic_status", inv["epistemic_status"])
    d = m["memory"]["duplicates"]
    _line("Paare gesamt", d["pairs"])
    _line("exakt doppelt", d["exact_duplicate_pairs"])
    _line("gleiche Aussage (strikt, same_claim)", d["same_claim_pairs"])
    _line("ähnlich, aber Bedeutungs-Konflikt", d["similar_but_meaning_conflict_pairs"])
    if d.get("conflict_reasons"):
        _line("  Konfliktgründe", d["conflict_reasons"])
    sm = m["self_statement_monitor"]
    _line("Selbstaussagen beobachtet", sm["stats"]["observed"])
    _line("  Klassifikationen", {k: v for k, v in sm["stats"].items() if k not in ("observed", "chat", "self_statement")})
    if sm["top_openers"]:
        _line("  Top-Satzanfänge", [(o["opener"], o["n"]) for o in sm["top_openers"][:3]])
    c = m["chat"]
    _line("Chat: Nachrichten / Antworten", f"{c['messages']} / {c['answers']}")
    _line("  Antwort-Klassifikationen", {k: v for k, v in c["monitor"]["stats"].items() if k not in ("observed",)})
    for a in c["answers_classified"]:
        print(f"    - [{a['classification']}] {a['answer_head'][:90]!r}")


def print_run(r):
    print(f"\n=== RUN {r['run']} ===")
    _line("Ticks / Modellzüge", f"{r['ticks']} / {r['model_ticks']}")
    _line("Chat-Antworten (chat_antwort=true)", r["chat_antworten"])
    _line("Modellzüge mit nicht-leerem sagen", r["model_sagen_nonempty"])
    _line("  davon ohne Chat-Antwort", r["model_sagen_ohne_chat_antwort"])
    _line("prompt_tokens median/max", r["prompt_tokens_median_max"])
    _line("out_tokens median/max", r["out_tokens_median_max"])
    _line("state_text chars median/max", r["state_text_chars_median_max"])
    _line("latenz_s median", r["latency_s_median"])
    _line("llm_fehler nach Klasse", r.get("error_classes"))
    _line("Telemetriedateien", r["telemetry_files"])
    _line("Events", r["events"])


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mind", action="append", default=[], help="Mind-Verzeichnis (mehrfach)")
    ap.add_argument("--run", action="append", default=[], help="Run-Verzeichnis (mehrfach)")
    ap.add_argument("--all", action="store_true", help="Standardpfade (letzte Profile/Runs) verwenden")
    ap.add_argument("--preset", default=None, help="Policy-Preset für Schwellen (baseline/dedupe/homeostasis/active)")
    ap.add_argument("--policy", default=None, help="Policy-JSON-Datei")
    ap.add_argument("--json", default=None, help="Ergebnis als JSON hierhin schreiben")
    a = ap.parse_args(argv)
    minds, runs = list(a.mind), list(a.run)
    if a.all or (not minds and not runs):
        dm, dr = CR.default_support_dirs()
        minds = minds or dm
        runs = runs or dr
    policy = POL.load_policy(path=a.policy, preset=a.preset)
    rep = CR.build_report(mind_dirs=minds, run_dirs=runs, policy=policy)
    for m in rep.get("minds", []):
        print_mind(m)
    for r in rep.get("runs", []):
        print_run(r)
    if a.json:
        with open(a.json, "w", encoding="utf-8") as f:
            json.dump(rep, f, ensure_ascii=False, indent=2)
        print(f"\nJSON geschrieben: {a.json}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
