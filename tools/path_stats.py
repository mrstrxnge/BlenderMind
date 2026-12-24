"""Analysiert die Positionsverteilung einer Episode: Quadranten, Zellen, Pfad.
Aufruf: python3 tools/path_stats.py <run_dir>
"""
import json
import os
import sys

run_dir = sys.argv[1]
xs, ys = [], []
for line in open(os.path.join(run_dir, "log.jsonl"), encoding="utf-8"):
    r = json.loads(line)
    xs.append(r["x"])
    ys.append(r["y"])
cells = set((int((x + 12) // 1) - 12, int((y + 12) // 1) - 12) for x, y in zip(xs, ys))
quads = {}
for x, y in zip(xs, ys):
    q = ("O" if x >= 0 else "W") + ("N" if y >= 0 else "S")
    quads[q] = quads.get(q, 0) + 1
print("Ticks:", len(xs), "Zellen:", len(cells), "Quadranten(Ticks):", quads)
print("x:", round(min(xs), 1), "..", round(max(xs), 1), " y:", round(min(ys), 1), "..", round(max(ys), 1))
step = max(1, len(xs) // 16)
print("Pfad:", " ".join(f"({xs[i]:.0f},{ys[i]:.0f})" for i in range(0, len(xs), step)))
