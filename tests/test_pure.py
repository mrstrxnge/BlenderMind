"""Headless-Tests ohne Blender: Geometrie, Aktionsausführung, Zustandstext."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent import act as A          # noqa: E402
from agent import geometry as G     # noqa: E402
from agent import observe as O      # noqa: E402
from agent import worlddata as W    # noqa: E402


class KinematikTests(unittest.TestCase):
    def setUp(self):
        self.w = W.World()
        self.s = A.CharState()

    def test_walk_straight(self):
        r = A.apply_action(self.s, self.w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 1.0})
        self.assertAlmostEqual(self.s.x, 0.0, places=6)
        self.assertAlmostEqual(self.s.y, -0.3, places=6)
        self.assertAlmostEqual(r["moved_m"], 1.2, places=2)
        self.assertFalse(r["collided"])

    def test_walk_diagonal_direction(self):
        s = A.CharState(0.0, 0.0, 0.0)
        A.apply_action(s, self.w, {"aktion": "gehen", "richtung_grad": 90, "dauer_s": 1.0})
        self.assertAlmostEqual(s.x, 1.2, places=3)
        self.assertAlmostEqual(s.y, 0.0, places=3)

    def test_walk_blocked_by_wall(self):
        s = A.CharState(0.0, 11.0, 0.0)
        r = A.apply_action(s, self.w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 1.0})
        self.assertTrue(r["collided"])
        self.assertAlmostEqual(s.y, 11.52, places=2)
        self.assertAlmostEqual(r["moved_m"], 0.52, places=2)

    def test_turn_normalizes(self):
        s = A.CharState()
        A.apply_action(s, self.w, {"aktion": "drehen", "richtung_grad": 170})
        self.assertAlmostEqual(s.yaw, 170.0)
        A.apply_action(s, self.w, {"aktion": "drehen", "richtung_grad": 170})
        self.assertAlmostEqual(s.yaw, -20.0)
        self.assertEqual(A.normalize_yaw(190), -170.0)
        self.assertEqual(A.normalize_yaw(-190), 170.0)


class InteraktionTests(unittest.TestCase):
    def setUp(self):
        self.w = W.World()
        self.s = A.CharState()

    def test_grab_and_place_removed(self):
        # v3: Greifen/Ablegen gibt es nicht mehr → Validierung macht „warten" daraus
        from agent import brain as B
        for akt in ("greifen", "ablegen"):
            action, warn = B.validate_action({"aktion": akt, "ziel": "red_ball"})
            self.assertEqual(action["aktion"], "warten")
            self.assertTrue(warn)
            r = A.apply_action(self.s, self.w, action)
            self.assertEqual(r["moved_m"], 0.0)
        self.assertFalse(hasattr(self.w, "held"))

    def test_open_door_allows_passage(self):
        s = A.CharState(0.0, -11.0, 180.0)
        r = A.apply_action(s, self.w, {"aktion": "oeffnen"})
        self.assertTrue(self.w.door_open)
        self.assertIn("geöffnet", r["message"])
        r2 = A.apply_action(s, self.w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 1.2})
        self.assertFalse(r2["collided"])
        self.assertLess(s.y, -12.0)

    def test_open_door_out_of_reach(self):
        s = A.CharState()
        r = A.apply_action(s, self.w, {"aktion": "oeffnen"})
        self.assertFalse(self.w.door_open)
        self.assertIn("keine tür", r["message"].lower())

    def test_closed_door_blocks(self):
        s = A.CharState(0.0, -11.0, 180.0)
        r = A.apply_action(s, self.w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 1.2})
        self.assertTrue(r["collided"])
        self.assertAlmostEqual(s.y, -11.52, places=2)

    def test_wait_does_nothing(self):
        s = A.CharState()
        r = A.apply_action(s, self.w, {"aktion": "warten", "dauer_s": 1.0})
        self.assertEqual(r["moved_m"], 0.0)
        self.assertEqual((s.x, s.y, s.yaw), (0.0, -1.5, 0.0))


class GeometrieTests(unittest.TestCase):
    def test_raycast_box_distance(self):
        cols = [("box", 2.0, 3.0, -1.0, 1.0)]
        self.assertAlmostEqual(G.raycast(0.0, 0.0, 90.0, cols), 2.0, places=4)

    def test_raycast_circle_distance(self):
        cols = [("circle", 3.0, 0.0, 0.5)]
        self.assertAlmostEqual(G.raycast(0.0, 0.0, 90.0, cols), 2.5, places=4)

    def test_raycast_max_distance(self):
        cols = []
        self.assertEqual(G.raycast(0.0, 0.0, 0.0, cols), 30.0)

    def test_circle_blocked(self):
        cols = [("box", 0.0, 1.0, 0.0, 1.0), ("circle", -3.0, 0.0, 0.5)]
        self.assertTrue(G.circle_blocked(0.0, -0.2, 0.3, cols))   # 0.2 < 0.3 Abstand zur Box
        self.assertFalse(G.circle_blocked(0.0, -0.5, 0.3, cols))  # 0.5 > 0.3
        self.assertTrue(G.circle_blocked(-2.3, 0.0, 0.3, cols))   # 0.7 < 0.8
        self.assertFalse(G.circle_blocked(-2.0, 0.0, 0.3, cols))  # 1.0 > 0.8

    def test_five_rays_keys_and_values(self):
        cols = [("box", -10.0, 10.0, 5.0, 6.0)]
        rays = G.five_rays(0.0, 0.0, 0.0, cols)
        self.assertEqual(set(rays), {"geradeaus", "schraeg_links", "links", "schraeg_rechts", "rechts"})
        self.assertAlmostEqual(rays["geradeaus"], 5.0, places=3)
        self.assertAlmostEqual(rays["schraeg_links"], 5.0 / math.cos(math.radians(30)), places=3)

    def test_world_raycast_from_spawn(self):
        w = W.World()
        cols = W.all_colliders(w)
        self.assertAlmostEqual(G.raycast(0.0, -1.5, 0.0, cols, 30.0), 13.35, places=2)


class WeltTests(unittest.TestCase):
    def test_beschreiben_keyword_count(self):
        w = W.World()
        text = "Links stehen zwei Kisten. In der Mitte liegt ein roter Ball. Rechts ist der Tisch und dahinter ein Baum."
        self.assertEqual(w.predicate("beschreiben", transcript=text), True)   # 4 von 6 (Kisten, roter Ball, Tisch, Baum)
        self.assertFalse(w.predicate("beschreiben", transcript="Ich sehe nichts."))

    def test_freilauf_metrics(self):
        w = W.World()
        self.assertFalse(w.predicate("freilauf"))
        w.moved_total = 30.0
        for ix in range(-12, 12):  # ein paar Zellen abdecken
            for iy in range(-12, 4):
                w.visited_cells.add((ix, iy))
        self.assertFalse(w.predicate("freilauf"))   # noch nicht weit vom Start weg
        w.max_spawn_dist = 9.0
        self.assertTrue(w.predicate("freilauf"))
        w.collided_ticks = 10
        w.ticks = 40
        self.assertFalse(w.predicate("freilauf"))   # 25 % Kollision-Ticks
        w.collided_ticks = 7
        self.assertTrue(w.predicate("freilauf"))
        w.visited_cells = set([(0, 0)])
        self.assertFalse(w.predicate("freilauf"))   # zu wenig Zellen


class ZustandstextTests(unittest.TestCase):
    SELF = ["Selbstbild: Ich bin neugierig.", "Du bist: neugierig, vorsichtig · magst: Ball · magst nicht: —",
            "Interessen: — · Vorhaben: —"]

    def _txt(self, hint="", chat=None, mem=None, state=None, world=None, last="gewartet", boredom=None, observer=None,
             handoff=None, remarkable=None, chat_hist=None):
        w = world or W.World()
        s = state or A.CharState()
        return O.build_life_state_text(
            s, w, 7, self.SELF, boredom or "Langeweile: 20/100 — es ist angenehm.",
            mem if mem is not None else ["[vor 2 Ticks] Ball gefunden"], chat or [],
            {"message": last}, ["a: 1.2 m"], "nb", hint, observer or "", handoff, remarkable, chat_hist)

    def test_life_state_text_observer_line(self):
        line = "Beobachter (zweiter Charakter, orange): 2.4 m schräg rechts."
        txt = self._txt(observer=line)
        self.assertIn(line, txt)
        self.assertLess(txt.index("Im Blickfeld:"), txt.index("Beobachter (zweiter Charakter"))
        self.assertLess(txt.index("Beobachter (zweiter Charakter"), txt.index("Langeweile:"))
        self.assertNotIn("Beobachter (zweiter", self._txt())   # ohne Beobachter keine Zeile

    def test_life_state_text_contains_fields(self):
        txt = self._txt()
        for part in ("Du lebst im Hof. Niemand gibt dir Aufgaben", "Selbstbild: Ich bin neugierig.",
                     "Du bist: neugierig, vorsichtig", "Tick 7 · Position: (x=0.00, y=-1.50)",
                     "Blick: 0° (N)", "geradeaus (0°)", "Im Blickfeld: ", "roter Ball (Mitte",
                     "Langeweile: 20/100", "Erinnerung: [vor 2 Ticks] Ball gefunden",
                     "Letzte Aktion: gewartet", "Notizbuch: nb"):
            self.assertIn(part, txt)
        self.assertNotIn("Aufgabe:", txt)
        self.assertNotIn("Greifreichweite", txt)       # v3: Greif-Zeile entfallen
        self.assertNotIn("Getragen:", txt)

    def test_life_state_text_chat_and_hint(self):
        txt = self._txt(hint="Hinweis: Du steckst fest.", chat=["Beobachter sagt: „Hallo“"])
        self.assertIn("Beobachter sagt: „Hallo“", txt)
        self.assertIn("Hinweis: Du steckst fest.", txt)

    def test_life_state_text_handoff_remarkable_chat_hist(self):
        txt = self._txt(handoff=["Dein Stand (Handoff von Tick 100): Ich stehe am Tisch."],
                        remarkable=["Unverlierbar: Der erste Regentag."],
                        chat_hist=["Chatverlauf (zuletzt): Beobachter: Hallo · Ich: Hi"])
        self.assertIn("Dein Stand (Handoff von Tick 100): Ich stehe am Tisch.", txt)
        self.assertIn("Unverlierbar: Der erste Regentag.", txt)
        self.assertIn("Chatverlauf (zuletzt): Beobachter: Hallo · Ich: Hi", txt)
        self.assertLess(txt.index("Selbstbild:"), txt.index("Dein Stand (Handoff"))
        self.assertLess(txt.index("Dein Stand (Handoff"), txt.index("Tick 7 · Position"))
        self.assertLess(txt.index("Unverlierbar:"), txt.index("Tick 7 · Position"))

    def test_life_state_text_obstacle(self):
        txt = self._txt(state=A.CharState(0.0, 11.0, 0.0))
        self.assertIn("Achtung: vorne Hindernis", txt)
        txt2 = self._txt(state=A.CharState(0.6, 0.8, 0.0))
        self.assertIn("Im Blickfeld: ", txt2)
        self.assertIn("roter Ball", txt2)

    def test_visible_objects(self):
        w = W.World()
        vis = O.visible_objects(A.CharState(), w)
        self.assertIn("red_ball", vis)
        self.assertIn("table", vis)
        self.assertIn("crate_1", vis)
        self.assertNotIn("door", vis)          # Tür liegt im Süden, Blick nach Norden
        self.assertNotIn("tree", vis)          # Baumstamm von der Tischplatte verdeckt (Boden-Raycast)
        self.assertIn("tree", O.visible_objects(A.CharState(5.0, 2.0, 0.0), w))   # frei davor → sichtbar
        vis_south = O.visible_objects(A.CharState(0.0, -1.5, 180.0), w)
        self.assertIn("door", vis_south)
        self.assertNotIn("red_ball", vis_south)


if __name__ == "__main__":
    unittest.main(verbosity=2)
