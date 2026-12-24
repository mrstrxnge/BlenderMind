"""Headless-Tests ohne Blender: Geometrie, Aktionsausführung, Zustandstext (Städtchen v4)."""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent import act as A          # noqa: E402
from agent import brain as B        # noqa: E402
from agent import geometry as G     # noqa: E402
from agent import observe as O      # noqa: E402
from agent import worlddata as W    # noqa: E402


def _wall_spot(world):
    """Freier Punkt 0,6 m südlich einer großen Box, Blick nach Norden."""
    cols = W.all_colliders(world)
    for b in W.BLOCKERS:
        if b[2] - b[0] > 2 and b[3] - b[1] > 2:
            cx = (b[0] + b[2]) / 2.0
            y = b[1] - 0.6
            if abs(cx) < 18 and abs(y) < 18 and not G.circle_blocked(cx, y, W.CHAR_RADIUS, cols):
                if G.raycast(cx, y, 0.0, cols, W.MAX_DIST) < 1.2:
                    return cx, y
    return None


class KinematikTests(unittest.TestCase):
    def setUp(self):
        self.w = W.World()
        self.s = A.CharState()

    def test_walk_straight(self):
        p0 = (self.s.x, self.s.y)
        r = A.apply_action(self.s, self.w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 1.0})
        self.assertAlmostEqual(self.s.x, p0[0], places=6)
        self.assertAlmostEqual(self.s.y, p0[1] + 1.2, places=2)
        self.assertAlmostEqual(r["moved_m"], 1.2, places=2)
        self.assertFalse(r["collided"])

    def test_walk_blocked_by_wall(self):
        spot = _wall_spot(self.w)
        self.assertIsNotNone(spot, "keine Wand in der Stadt gefunden")
        s = A.CharState(spot[0], spot[1], 0.0)
        r = A.apply_action(s, self.w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 1.0})
        self.assertTrue(r["collided"])
        self.assertGreater(r["moved_m"], 0.15)
        self.assertLess(r["moved_m"], 0.45)

    def test_turn_normalizes(self):
        s = A.CharState()
        y0 = s.yaw
        A.apply_action(s, self.w, {"aktion": "drehen", "richtung_grad": 170})
        self.assertAlmostEqual(A.normalize_yaw(y0 + 170.0), s.yaw)
        A.apply_action(s, self.w, {"aktion": "drehen", "richtung_grad": 170})
        self.assertAlmostEqual(A.normalize_yaw(y0 + 340.0), s.yaw)
        self.assertEqual(A.normalize_yaw(190), -170.0)
        self.assertEqual(A.normalize_yaw(-190), 170.0)

    def test_unknown_action_becomes_wait(self):
        s = A.CharState()
        r = A.apply_action(s, self.w, {"aktion": "fliegen"})
        self.assertEqual(r["moved_m"], 0.0)
        self.assertEqual((s.x, s.y, s.yaw), W.SPAWN)

    def test_gehe_nach_needs_valid_ziel(self):
        s = A.CharState()
        r = A.apply_action(s, self.w, {"aktion": "gehe_nach", "ziel": "gibtsnicht"})
        self.assertEqual(r["moved_m"], 0.0)
        self.assertIn("ziel", r["message"])


class InteraktionTests(unittest.TestCase):
    def setUp(self):
        self.w = W.World()
        self.s = A.CharState()

    def test_removed_actions_become_wait(self):
        # Greifen/Ablegen/Öffnen gibt es nicht mehr → Validierung macht „warten" daraus
        for akt in ("greifen", "ablegen", "oeffnen"):
            action, warn = B.validate_action({"aktion": akt, "ziel": "red_ball"})
            self.assertEqual(action["aktion"], "warten")
            self.assertTrue(warn)
            r = A.apply_action(self.s, self.w, action)
            self.assertEqual(r["moved_m"], 0.0)
        self.assertFalse(hasattr(self.w, "held"))

    def test_wait_does_nothing(self):
        s = A.CharState()
        r = A.apply_action(s, self.w, {"aktion": "warten", "dauer_s": 1.0})
        self.assertEqual(r["moved_m"], 0.0)
        self.assertEqual((s.x, s.y, s.yaw), W.SPAWN)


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
        ray = G.raycast(W.SPAWN[0], W.SPAWN[1], 0.0, cols, 30.0)
        self.assertGreater(ray, 5.0)        # freie Sicht nach Norden bis zum Kartenrand
        self.assertLess(ray, 20.0)


class WeltTests(unittest.TestCase):
    def test_world_has_city_objects(self):
        for key in ("huette", "zelt_1", "feuerstelle", "tisch", "fass", "kiste", "baum_1", "fels", "red_ball", "blue_ball"):
            self.assertIn(key, W.OBJECTS)
        self.assertEqual(W.DISPLAY_NAMES["huette"], "Hütte")
        self.assertEqual(set(W.BALL_NAMES), {"red_ball", "blue_ball"})
        self.assertGreater(len(W.BLOCKERS), 10)
        self.assertFalse(G.circle_blocked(W.SPAWN[0], W.SPAWN[1], W.CHAR_RADIUS, W.all_colliders(W.World())))

    def test_beschreiben_keyword_count(self):
        w = W.World()
        text = "Links steht eine Hütte. In der Mitte brennt die Feuerstelle. Rechts ist ein Tisch und dahinter ein Baum."
        self.assertEqual(w.predicate("beschreiben", transcript=text), True)   # Brunnen, roter Ball, Kirche, Haus
        self.assertFalse(w.predicate("beschreiben", transcript="Ich sehe nichts."))

    def test_freilauf_metrics(self):
        w = W.World()
        self.assertFalse(w.predicate("freilauf"))
        w.moved_total = 30.0
        for ix in range(-15, 15):  # ein paar Zellen abdecken
            for iy in range(-15, 5):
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

    def test_reachable_coverage(self):
        w = W.World()
        reach = w.reachable_cells()
        self.assertGreater(len(reach), 100)
        w.visited_cells = set(list(reach)[:40])
        self.assertGreater(w.coverage(), 0.0)
        self.assertLessEqual(w.coverage(), 1.0)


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
        sp = W.SPAWN
        for part in ("Du lebst im Waldlager. Niemand gibt dir Aufgaben", "Selbstbild: Ich bin neugierig.",
                     "Du bist: neugierig, vorsichtig", f"Tick 7 · Position: (x={sp[0]:.2f}, y={sp[1]:.2f})",
                     "Blick: 0° (N)", "geradeaus (0°)", "Im Blickfeld: ", "Feuerstelle (Mitte",
                     "roter Ball", "Langeweile: 20/100", "Erinnerung: [vor 2 Ticks] Ball gefunden",
                     "Letzte Aktion: gewartet", "Notizbuch: nb"):
            self.assertIn(part, txt)
        self.assertNotIn("Aufgabe:", txt)
        self.assertNotIn("Greifreichweite", txt)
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
        spot = _wall_spot(W.World())
        txt = self._txt(state=A.CharState(spot[0], spot[1], 0.0))
        self.assertIn("Achtung: vorne Hindernis", txt)
        self.assertIn("Im Blickfeld: ", txt)

    def test_visible_objects(self):
        w = W.World()
        sp = W.SPAWN
        vis = O.visible_objects(A.CharState(*sp), w)
        self.assertIn("huette", vis)
        self.assertIn("feuerstelle", vis)
        self.assertIn("blue_ball", vis)
        self.assertNotIn("zielscheibe", vis)              # Zielscheibe liegt östlich
        vis_east = O.visible_objects(A.CharState(sp[0], sp[1], 90.0), w)
        self.assertIn("zielscheibe", vis_east)
        self.assertNotIn("huette", vis_east)


if __name__ == "__main__":
    unittest.main(verbosity=2)
