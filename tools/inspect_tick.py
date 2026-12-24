"""Zeigt Zustandstext, Warnungen und Rohantwort bestimmter Ticks.
Aufruf: python3 tools/inspect_tick.py <run_dir> <tick> [<tick> ...]
"""
import json
import os
import sys

run_dir = sys.argv[1]
wanted = set(int(x) for x in sys.argv[2:])
for line in open(os.path.join(run_dir, "log.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    if r["tick"] in wanted:
        print("=" * 30, "TICK", r["tick"])
        print(r["state_text"])
        print("WARN:", r.get("warnings"))
        print("RAW:", (r.get("raw") or "")[:500])
        print("ACTION:", r["action"])
        print("RESULT:", r["result"])
