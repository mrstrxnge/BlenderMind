"""Tests: layout.json == agent/layout.py (gemeinsame Quelle für world.blend und Game-Fenster)."""
import json
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent import layout as LA     # noqa: E402
from agent import worlddata as W   # noqa: E402

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAYOUT_JSON = os.path.join(ROOT, "world", "layout.json")


class LayoutTests(unittest.TestCase):
    def setUp(self):
        self.prims = LA.primitives()
        self.by_name = {p["name"]: p for p in self.prims}

    def test_names_present(self):
        for n in ("floor", "wall_n", "wall_s_w", "wall_s_o", "wall_e", "wall_w", "table", "crate_1", "crate_2",
                  "tree_trunk", "tree_crown", "red_ball", "blue_ball", "char_body", "char_head",
                  "char_eye_l", "char_eye_r"):
            self.assertIn(n, self.by_name, n)

    def test_values_match_worlddata(self):
        red = self.by_name["red_ball"]
        self.assertEqual(red["kind"], "sphere")
        self.assertEqual(red["center"], [0.6, 1.6, 0.15])
        self.assertAlmostEqual(red["radius"], 0.15)
        self.assertEqual(red["color"], [0.85, 0.05, 0.05])
        wn = self.by_name["wall_n"]
        self.assertEqual(wn["center"], [0.0, 12.15, 1.5])
        self.assertEqual(wn["size"], [24.3, 0.3, 3.0])
        tab = self.by_name["table"]
        self.assertEqual(tab["center"], [2.5, 3.0, 0.75])
        self.assertEqual(tab["size"], [1.6, 0.9, 0.08])
        self.assertEqual(self.by_name["crate_1"]["center"], [-1.5, 2.2, 0.35])

    def test_all_primitives_complete(self):
        for p in self.prims:
            self.assertIn(p["kind"], ("box", "sphere", "cylinder"), p["name"])
            self.assertEqual(len(p["center"]), 3, p["name"])
            self.assertEqual(len(p["color"]), 3, p["name"])
            if p["kind"] == "box":
                self.assertEqual(len(p["size"]), 3, p["name"])
            elif p["kind"] == "sphere":
                self.assertGreater(p["radius"], 0, p["name"])
            else:
                self.assertGreater(p["height"], 0, p["name"])
        self.assertNotIn("door", self.by_name)   # Tür steckt in dynamic()

    def test_dynamic(self):
        d = LA.dynamic()
        self.assertEqual(d["door"]["hinge"], [-0.6, -12.0, 1.1])
        self.assertEqual(d["door"]["size"], [1.2, 0.06, 2.2])
        self.assertEqual(d["balls"], ["red_ball", "blue_ball"])
        self.assertEqual(d["spawn"], [0.0, -1.5, 0.0])
        self.assertEqual(d["camera"]["lens_mm"], 14.0)

    def test_layout_json_is_current_export(self):
        self.assertTrue(os.path.exists(LAYOUT_JSON), "world/layout.json fehlt — tools/export_layout.py laufen lassen")
        with open(LAYOUT_JSON, encoding="utf-8") as f:
            blob = json.load(f)
        self.assertEqual(blob, LA.as_dict())

    def test_sight_objects_are_in_layout(self):
        dynamic_names = set(LA.dynamic()["balls"]) | {"door"}
        names = set(self.by_name) | dynamic_names
        for n in ("red_ball", "blue_ball", "table", "crate_1", "crate_2", "tree", "door"):
            self.assertTrue(n in names or n.startswith("tree") or n in names, n)
        self.assertIn("table", self.by_name)
        self.assertIn("tree_trunk", self.by_name)


if __name__ == "__main__":
    unittest.main(verbosity=2)
