"""Analysiert die Positionsverteilung einer Episode: Quadranten, Zellen, Pfad.
Aufruf: python3 tools/path_stats.py <run_dir>
"""
import json
import math
import os
import sys

run_dir = sys.argv[1]
xs, ys = [], []
invalid = 0
with open(os.path.join(run_dir, "log.jsonl"), "rb") as source:
    for line in source:
        try:
            row = json.loads(line)
            x, y = row["x"], row["y"]
            if not all(type(v) in (float, int) and math.isfinite(v) for v in (x, y)):
                raise ValueError("Invalid coordinate")
        except (ValueError, TypeError, KeyError, RecursionError, OverflowError):
            invalid += 1
            continue
        xs.append(x)
        ys.append(y)
if invalid:
    print(f"Ungültige Positionszeilen: {invalid}", file=sys.stderr)
cells = set((int((x + 12) // 1) - 12, int((y + 12) // 1) - 12) for x, y in zip(xs, ys))
quads = {}
for x, y in zip(xs, ys):
    q = ("O" if x >= 0 else "W") + ("N" if y >= 0 else "S")
    quads[q] = quads.get(q, 0) + 1
print("Ticks:", len(xs), "Zellen:", len(cells), "Quadranten(Ticks):", quads)
if not xs:
    sys.exit(0)
print("x:", round(min(xs), 1), "..", round(max(xs), 1), " y:", round(min(ys), 1), "..", round(max(ys), 1))
step = max(1, len(xs) // 16)
print("Pfad:", " ".join(f"({xs[i]:.0f},{ys[i]:.0f})" for i in range(0, len(xs), step)))
