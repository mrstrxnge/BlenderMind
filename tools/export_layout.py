"""Schreibt world/layout.json aus agent/layout.py (Quelle für das SceneKit-Game-Fenster).
Aufruf: python3 tools/export_layout.py
"""
import json
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from agent import layout  # noqa: E402

OUT = os.path.join(ROOT, "world", "layout.json")

if __name__ == "__main__":
    os.makedirs(os.path.dirname(OUT), exist_ok=True)
    with open(OUT, "w", encoding="utf-8") as f:
        json.dump(layout.as_dict(), f, ensure_ascii=False, indent=1)
    print("WROTE", OUT, len(layout.primitives()), "primitives")
