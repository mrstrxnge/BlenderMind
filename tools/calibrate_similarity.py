#!/usr/bin/env python3
"""Stichproben-Generator für die Kalibrierung der Ähnlichkeits-/Loop-Erkennung (read-only).

  python3 tools/calibrate_similarity.py --mind DIR [--n 6] [--seed 7]

Gibt deterministische Stichproben aus: exakte Duplikate, same_claim-Paare, Entitäten-Konflikte,
Opening-/Echo-/Themenfälle, legitime Wiederholungen im Chat. Für manuelle TP/FP/FN-Prüfung.
"""
import argparse
import json
import os
import random
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent import cognitionreport as CR  # noqa: E402
from agent import loopmonitor as LM      # noqa: E402
from agent import policy as POL          # noqa: E402
from agent import provenance as PV       # noqa: E402
from agent import runsummary as RS       # noqa: E402
from agent import similarity as SIM      # noqa: E402


def main(argv=None):
    ap = argparse.ArgumentParser()
    ap.add_argument("--mind", required=True)
    ap.add_argument("--n", type=int, default=6)
    ap.add_argument("--seed", type=int, default=7)
    a = ap.parse_args(argv)
    rnd = random.Random(a.seed)
    pol = POL.load_policy(preset="baseline")
    mem = RS.read_jsonl(os.path.join(a.mind, "memory.jsonl"))
    chat = RS.read_jsonl(os.path.join(a.mind, "chat.jsonl"))
    rows = [e for e in mem if isinstance(e.get("text"), str)]
    same, conflict, exact = [], [], []
    for i in range(len(rows)):
        for j in range(i):
            x, y = rows[i]["text"], rows[j]["text"]
            if " ".join(x.lower().split()) == " ".join(y.lower().split()):
                exact.append((rows[i], rows[j]))
                continue
            r = SIM.compare_claims(x, y)
            if r["same_claim"]:
                same.append((r, rows[i], rows[j]))
            elif r["similar"] and r["meaning_conflict"]:
                conflict.append((r, rows[i], rows[j]))
    print("== INVENTAR ==")
    print(json.dumps(RS.duplicate_analysis(mem), ensure_ascii=False, indent=1)[:1400])
    print("\n== EXAKTE DUPLIKATE (alle, max n) ==")
    for x, y in exact[:a.n]:
        print(" - [%s] %s" % (x.get("id"), x["text"][:120]))
    print("\n== SAME_CLAIM-PAARE (Stichprobe) ==")
    for r, x, y in rnd.sample(same, min(a.n, len(same))) if same else []:
        print(" - j=%.2f t=%.2f\n   A[%s]: %s\n   B[%s]: %s" % (r["jaccard"], r["trigram"], x.get("id"), x["text"][:150], y.get("id"), y["text"][:150]))
    print("\n== BEDEUTUNGS-KONFLIKTE (Stichprobe; Gründe) ==")
    for r, x, y in rnd.sample(conflict, min(a.n, len(conflict))) if conflict else []:
        print(" - %s j=%.2f\n   A[%s]: %s\n   B[%s]: %s" % (r["reasons"], r["jaccard"], x.get("id"), x["text"][:140], y.get("id"), y["text"][:140]))
    # Loop-Monitor Replay
    mon = LM.LoopMonitor(policy=pol)
    recs = []
    for e in sorted(mem, key=lambda z: (z.get("tick", 0), z.get("id", 0))):
        if e.get("art") not in ("erkenntnis", "reflexion", "konsolidiert", "beziehung", "hypothese"):
            continue
        origin = e.get("origin") or PV.infer_legacy(e)[0]
        if origin not in ("hypothesis", "reflection", "summary", "statement_self"):
            continue
        for r in mon.on_self_statement(int(e.get("tick", 0) or 0), e.get("text", ""), source=str(e.get("art"))):
            recs.append((e, r))
    print("\n== SELBSTAUSSAGEN-KLASSEN ==")
    print(mon.summary())
    for cls in ("opening_loop", "echo_loop", "theme_fixation", "theme_focus", "normal"):
        sel = [(e, r) for e, r in recs if r["classification"] == cls]
        print(f"\n-- {cls}: {len(sel)} (Stichprobe)")
        for e, r in rnd.sample(sel, min(a.n, len(sel))) if sel else []:
            print("   t%s opener=%r themes=%s | %s" % (e.get("tick"), r["opener"], r["theme_tokens"], e["text"][:150]))
    print("\n== CHAT ==")
    rep = CR.analyze_mind(a.mind, pol)
    print(json.dumps(rep["chat"], ensure_ascii=False, indent=1)[:1800])
    return 0


if __name__ == "__main__":
    sys.exit(main())
