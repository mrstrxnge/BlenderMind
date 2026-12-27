"""Tests für Navigation (A*, 0,5-m-Raster) und Chat-Kommandos (Parser, Objektsuche). Pur, kein bpy."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent import kommando as K   # noqa: E402
from agent import navgrid as NG   # noqa: E402


def mk_grid(rows, step=1.0, x0=0.0, y0=0.0):
    """rows[0] = oberste Zeile (hohes y); '.' begehbar, '#' blockiert."""
    h = len(rows)
    w = len(rows[0])
    walk = bytearray(w * h)
    for r, row in enumerate(rows):
        j = h - 1 - r
        for i, ch in enumerate(row):
            if ch == ".":
                walk[j * w + i] = 1
    return NG.NavGrid(x0, y0, step, w, h, walk)


class NavTests(unittest.TestCase):
    def test_around_wall(self):
        g = mk_grid([
            ".........",
            ".#######.",
            ".........",
        ])
        p = g.path(0.5, 1.5, 8.5, 1.5)
        self.assertTrue(p)
        self.assertAlmostEqual(p[-1][0], 8.5, places=1)
        self.assertTrue(any(pt[1] > 2.2 or pt[1] < 0.8 for pt in p), "muss um die Wand laufen")

    def test_no_corner_cutting(self):
        g = mk_grid([
            ".##",
            ".#.",
            "...",
        ])
        p = g.path(0.5, 0.5, 2.5, 2.5)
        self.assertTrue(p)
        for i in range(1, len(p)):
            x0, y0 = p[i - 1]
            x1, y1 = p[i]
            self.assertLessEqual(abs(x1 - x0) + abs(y1 - y0), 1.42, f"Sprung {p[i-1]}→{p[i]}")

    def test_unreachable_and_nearest(self):
        g = mk_grid(["...#...", "...#...", "...#..."])
        self.assertIsNone(g.path(0.5, 1.5, 6.5, 1.5))
        n = g.nearest(2.2, 1.2, 3.0)
        self.assertIsNotNone(n)
        self.assertTrue(g.ok(*g.ij(*n)))
        self.assertIsNone(g.nearest(3.5, 1.5, 0.2))

    def test_same_cell(self):
        g = mk_grid(["....", "...."])
        p = g.path(0.2, 0.2, 0.4, 0.4)
        self.assertTrue(p)

    def test_creek_grid_has_path(self):
        from agent import worlddata as W
        nav = W.nav_grid()
        self.assertGreater(sum(nav.walk), 5000)
        p = nav.path(W.SPAWN[0], W.SPAWN[1], W.SPAWN[0], W.SPAWN[1] + 8.0)
        self.assertTrue(p and len(p) >= 3)


class CommandTests(unittest.TestCase):
    def test_parse_commands(self):
        cases = {
            "komm zu mir": "kommen", "Komm bitte her!": "kommen", "komme mal zu mir": "kommen",
            "folge mir": "folgen", "lauf mir nach": "folgen",
            "warte kurz": "warten", "warte 5 sekunden": "warten", "bleib hier": "warten",
            "stop": "stop", "hör auf": "stop",
            "wo bist du?": "wo",
            "geh zum haus": "gehen_zu", "gehe zu dem baum": "gehen_zu", "lauf zur brücke": "gehen_zu",
            "kannst du zu den büchern gehen": "gehen_zu",
            "kannst du bitte zu den büchern gehen?": "gehen_zu",
            "könntest du zu den books laufen": "gehen_zu",
            "wie geht es dir?": None, "schöne grüße an alle": None, "erzähl mir was": None,
        }
        for text, typ in cases.items():
            c = K.parse_command(text)
            self.assertEqual(c["typ"] if c else None, typ, text)
        self.assertEqual(K.parse_command("warte 5 sekunden")["dauer_s"], 5.0)
        self.assertEqual(K.parse_command("geh zum haus")["name"], "haus")

    def test_resolve_object(self):
        objs = [{"name": "Haus am Bach", "x": 10, "y": 5, "r": 2, "h": 3},
                {"name": "Alter Baum", "x": 0, "y": 0, "r": 1, "h": 5},
                {"name": "books", "x": 1, "y": -6, "r": 0.1, "h": 0.1},
                {"name": "House1", "x": 0, "y": -6, "r": 3, "h": 3}]
        self.assertEqual(K.resolve_object("baum", 0, 0, objs)["name"], "Alter Baum")
        self.assertEqual(K.resolve_object("zum haus", 9, 5, objs)["name"], "Haus am Bach")
        self.assertEqual(K.resolve_object("büchern", 1, -5, objs)["name"], "books")
        self.assertEqual(K.resolve_object("hütte", 0, -5, objs)["name"], "House1")
        self.assertIsNone(K.resolve_object("rakete", 0, 0, objs))


if __name__ == "__main__":
    unittest.main(verbosity=2)
