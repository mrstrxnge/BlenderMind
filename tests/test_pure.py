"""Headless-Tests ohne Blender: Geometrie, Bewegung, Weltdaten, Zustandstext (v6 Creek Village).

Die KI sieht nur ihr Kamerabild — keine Objektlisten, keine Bälle, keine festen Ziele.
"""
import math
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent import act as A          # noqa: E402
from agent import brain as B        # noqa: E402
from agent import geometry as G     # noqa: E402
from agent import mind as M         # noqa: E402
from agent import observe as O      # noqa: E402
from agent import worlddata as W    # noqa: E402


class GeometrieTests(unittest.TestCase):
    def test_raycast_box_distance(self):
        cols = [("box", 2.0, 3.0, -1.0, 1.0)]
        self.assertAlmostEqual(G.raycast(0.0, 0.0, 90.0, cols), 2.0, places=4)

    def test_raycast_circle_distance(self):
        cols = [("circle", 3.0, 0.0, 0.5)]
        self.assertAlmostEqual(G.raycast(0.0, 0.0, 90.0, cols), 2.5, places=4)

    def test_raycast_max_distance(self):
        self.assertEqual(G.raycast(0.0, 0.0, 0.0, []), 30.0)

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

    def test_collider_index_matches_brute_force(self):
        w = W.World()
        cols = W.all_colliders(w)
        raw = list(cols)
        self.assertGreater(len(raw), 100)
        for (x, y) in ((W.SPAWN[0], W.SPAWN[1]), (0.0, 0.0), (10.0, -5.0), (-12.0, 20.0), (30.0, 10.0)):
            self.assertEqual(G.circle_blocked(x, y, W.CHAR_RADIUS, cols),
                             G.circle_blocked(x, y, W.CHAR_RADIUS, raw))


class KinematikTests(unittest.TestCase):
    def setUp(self):
        self.w = W.World()
        self.s = A.CharState()

    def test_walk_forward_and_turn(self):
        y0 = self.s.y
        r = A.apply_action(self.s, self.w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 1.0})
        self.assertTrue(r["message"].startswith("gehen 1.0 s"))
        self.assertAlmostEqual(self.s.y - y0, r["moved_m"], places=3)
        self.assertLessEqual(r["moved_m"], 1.2)
        yaw0 = self.s.yaw
        A.apply_action(self.s, self.w, {"aktion": "drehen", "richtung_grad": 170})
        self.assertAlmostEqual(self.s.yaw, A.normalize_yaw(yaw0 + 170.0))
        A.apply_action(self.s, self.w, {"aktion": "drehen", "richtung_grad": 170})
        self.assertAlmostEqual(self.s.yaw, A.normalize_yaw(yaw0 + 340.0))
        self.assertEqual(A.normalize_yaw(190), -170.0)
        self.assertEqual(A.normalize_yaw(-190), 170.0)

    def test_zu_beobachter_laeuft_hin(self):
        s = A.CharState()
        w = W.World()
        obs = {"x": W.SPAWN[0], "y": W.SPAWN[1] + 8.0, "yaw": 0.0}     # 8 m nördlich vom Spawn (freie Sicht)
        r = None
        for _ in range(4):
            r = A.apply_action(s, w, {"aktion": "zu_beobachter", "dauer_s": 3.0, "_obs": obs})
        dx, dy = obs["x"] - s.x, obs["y"] - s.y
        self.assertLessEqual((dx * dx + dy * dy) ** 0.5, 1.4)
        self.assertIn("angekommen", r["message"].lower())
        r2 = A.apply_action(s, w, {"aktion": "zu_beobachter", "dauer_s": 2.0})
        self.assertEqual(r2["moved_m"], 0.0)                          # ohne Beobachter kein Lauf

    def test_long_walk_is_not_capped_at_three_seconds(self):
        from unittest.mock import patch
        s = A.CharState(W.SPAWN[0], W.SPAWN[1], 0.0)
        w = W.World()
        with patch.object(W, "all_colliders", return_value=[]), patch.object(W, "in_bounds", return_value=True):
            r = A.apply_action(s, w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 12.0})
        self.assertGreater(r["moved_m"], 10.0)   # 10 s * 1.2 m/s = 12 m, nicht 3 s / 3,6 m
        self.assertFalse(r["collided"])

    def test_wait_only(self):
        r = A.apply_action(self.s, self.w, {"aktion": "warten", "dauer_s": 1.0})
        self.assertEqual(r["moved_m"], 0.0)
        self.assertEqual((self.s.x, self.s.y, self.s.yaw), W.SPAWN)
        self.assertEqual(r["message"], "gewartet.")

    def test_removed_actions_become_wait(self):
        for akt in ("greifen", "ablegen", "oeffnen", "gehe_nach", "fliegen", "malen"):
            action, warn = B.validate_action({"aktion": akt})
            self.assertEqual(action["aktion"], "warten")
            self.assertTrue(warn)
            r = A.apply_action(A.CharState(), W.World(), action)
            self.assertEqual(r["moved_m"], 0.0)
        self.assertFalse(hasattr(self.w, "held"))
        self.assertFalse(hasattr(self.w, "balls"))

    def test_walk_never_leaves_bounds(self):
        x0, x1, y0, y1 = W.BOUNDS
        s = A.CharState((x0 + x1) / 2, y1 - 1.0, 0.0)      # nah am Nordrand, Blick Nord
        collided = False
        for _ in range(4):
            r = A.apply_action(s, self.w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 3.0})
            collided = collided or r["collided"]
            self.assertTrue(W.in_bounds(s.x, s.y, 0.3))
        self.assertTrue(collided)

    def test_some_direction_is_blocked(self):
        """Physik wirkt: vom Spawn nach Norden (Richtung Dorf) läuft man irgendwann gegen ein Hindernis."""
        s = A.CharState()
        w = W.World()
        hits = 0
        for _ in range(8):
            r = A.apply_action(s, w, {"aktion": "gehen", "richtung_grad": 0, "dauer_s": 3.0})
            hits += 1 if r["collided"] else 0
        self.assertGreater(hits, 0)

    def test_visited_cells_and_coverage(self):
        self.assertGreater(len(self.w.reachable_cells()), 300)
        for k in range(8):
            A.apply_action(self.s, self.w, {"aktion": "gehen", "richtung_grad": 45 * k, "dauer_s": 2.0})
        self.assertGreater(len(self.w.visited_cells), 0)
        self.assertGreater(self.w.coverage(), 0.0)
        self.assertLessEqual(self.w.coverage(), 1.0)


class WeltTests(unittest.TestCase):
    def test_world_basics(self):
        self.assertEqual(W.NAME, "Creek Village")
        x0, x1, y0, y1 = W.BOUNDS
        self.assertGreater(x1 - x0, 30.0)
        self.assertGreater(y1 - y0, 30.0)
        self.assertTrue(W.in_bounds(W.SPAWN[0], W.SPAWN[1]))
        self.assertFalse(W.in_bounds(x0 - 1, y0 - 1))
        self.assertGreater(len(W.BLOCKERS), 100)
        cols = W.all_colliders(W.World())
        self.assertFalse(G.circle_blocked(W.SPAWN[0], W.SPAWN[1], W.CHAR_RADIUS, cols))

    def test_edges_block(self):
        x0, x1, y0, y1 = W.BOUNDS
        cx, cy = (x0 + x1) / 2, (y0 + y1) / 2
        cols = W.all_colliders(W.World())
        for (x, y) in ((x0 - 0.5, cy), (x1 + 0.5, cy), (cx, y0 - 0.5), (cx, y1 + 0.5)):
            self.assertTrue(G.circle_blocked(x, y, W.CHAR_RADIUS, cols))

    def test_no_object_lists_left(self):
        # OBJECTS gibt es wieder — aber nur als Geometrie-Liste (Name/Ort/Radius/Höhe) für "geh zu <Name>",
        # keine Aufgaben/Ziele/Bälle.
        self.assertTrue(isinstance(getattr(W, "OBJECTS", None), list))
        self.assertTrue(hasattr(W, "nav_grid"))
        for gone in ("OBJECT_NAMES", "SIGHT_OBJECTS", "BALL_NAMES", "DISPLAY_NAMES", "target_points",
                     "find_path", "visible_objects"):
            self.assertFalse(hasattr(W, gone), gone)
        self.assertFalse(hasattr(O, "visible_objects"))
        self.assertFalse(hasattr(W.World(), "balls"))

    def test_height_at(self):
        z = W.height_at(W.SPAWN[0], W.SPAWN[1])
        self.assertAlmostEqual(z, W.GROUND_Z, delta=2.0)
        self.assertGreater(z, 0.5)          # Dorf liegt auf einer Terrasse über dem Bach
        self.assertIsInstance(W.height_at(-999.0, -999.0), float)
        self.assertIsNotNone(W._HEIGHTMAP)
        self.assertGreater(W._HEIGHTMAP["w"], 20)

    def test_freilauf_predicate(self):
        w = W.World()
        self.assertFalse(w.predicate("freilauf"))
        w.moved_total = 30.0
        w.max_spawn_dist = 9.0
        w.visited_cells = set(w.reachable_cells())
        self.assertTrue(w.predicate("freilauf"))
        w.collided_ticks = 10
        w.ticks = 40
        self.assertFalse(w.predicate("freilauf"))   # 25 % Kollision-Ticks
        w.collided_ticks = 7
        self.assertTrue(w.predicate("freilauf"))
        w.visited_cells = {(0, 0)}
        self.assertFalse(w.predicate("freilauf"))
        with self.assertRaises(KeyError):
            w.predicate("beschreiben")


class ZustandstextTests(unittest.TestCase):
    SELF = ["Selbstbild: Ich bin neugierig.", "Du bist: neugierig, vorsichtig · magst: Bach · magst nicht: —",
            "Interessen: — · Vorhaben: —"]

    def _txt(self, hint="", chat=None, mem=None, state=None, world=None, last="gewartet", boredom=None, observer=None,
             handoff=None, remarkable=None, chat_hist=None, **kw):
        w = world or W.World()
        s = state or A.CharState()
        return O.build_life_state_text(
            s, w, 7, self.SELF, boredom or "Langeweile: 20/100 — es ist angenehm.",
            mem if mem is not None else ["[vor 2 Ticks] Etwas erlebt"], chat or [],
            {"message": last}, ["a: 1.2 m"], "nb", hint, observer or "", handoff, remarkable, chat_hist, **kw)

    def test_text_has_no_object_lists(self):
        txt = self._txt()
        self.assertIn("Du lebst in Creek Village.", txt)
        self.assertIn("Du siehst dein Kamerabild.", txt)
        self.assertNotIn("Im Blickfeld", txt)
        self.assertNotIn("Greifreichweite", txt)
        self.assertNotIn("gehe_nach", txt)
        self.assertNotIn("Ziel", txt)

    def test_text_sections(self):
        txt = self._txt(observer="Beobachter (zweiter Charakter, orange): 2.4 m schräg rechts.",
                        hint="Hinweis: Du steckst fest.", chat=["Beobachter sagt: „Hallo“"],
                        handoff=["Dein Stand (Handoff von Tick 100): Ich stehe am Bach."],
                        remarkable=["Unverlierbar: Der erste Regentag."],
                        chat_hist=["Chatverlauf (zuletzt): Beobachter: Hallo · Ich: Hi"],
                        needs_line="Bedürfnisse: Müdigkeit 0.25 · …", offers_line="Angebot: malen",
                        skills_line="Fähigkeiten: malen 0.10.", delta_line="(Kontext unverändert.)")
        sp = W.SPAWN
        for part in ("Selbstbild: Ich bin neugierig.", f"Tick 7 · Position: (x={sp[0]:.2f}, y={sp[1]:.2f}) m",
                     "Abstände Boden (0,25 m): ", "geradeaus (0°)", "Blick: 0° (N)", "Beobachter (zweiter Charakter, orange)",
                     "Langeweile: 20/100", "Bedürfnisse: Müdigkeit 0.25", "Angebot: malen",
                     "Fähigkeiten: malen 0.10.", "(Kontext unverändert.)",
                     "Erinnerung: [vor 2 Ticks] Etwas erlebt", "Chatverlauf (zuletzt): Beobachter: Hallo · Ich: Hi",
                     "Beobachter sagt: „Hallo“", "Letzte Aktion: gewartet", "Notizbuch: nb", "Hinweis: Du steckst fest."):
            self.assertIn(part, txt)
        self.assertNotIn("Beobachter (zweiter", self._txt())
        self.assertLess(txt.index("Selbstbild:"), txt.index("Dein Stand (Handoff"))
        self.assertLess(txt.index("Dein Stand (Handoff"), txt.index("Tick 7 · Position"))
        self.assertLess(txt.index("Tick 7"), txt.index("(Kontext unverändert.)"))
        self.assertLess(txt.index("Langeweile: 20/100"), txt.index("Bedürfnisse:"))

    def test_obstacle_warning(self):
        # freie Zelle mit Hindernis direkt im Norden suchen
        w = W.World()
        cols = W.all_colliders(w)
        spot = None
        for (ix, iy) in w.reachable_cells():
            x, y = ix + 0.5, iy + 0.5
            if G.raycast(x, y, 0.0, cols, W.MAX_DIST) < 1.2:
                spot = (x, y)
                break
        self.assertIsNotNone(spot)
        txt = self._txt(state=A.CharState(spot[0], spot[1], 0.0))
        self.assertIn("Achtung: vorne Hindernis", txt)


class BoredomTests(unittest.TestCase):
    def test_boredom_rules(self):
        self.assertAlmostEqual(M.update_boredom(20.0, waited=True), 23.0)
        self.assertAlmostEqual(M.update_boredom(60.0, new_cell=True), 50.0)
        self.assertAlmostEqual(M.update_boredom(60.0, chat=1), 37.0)
        self.assertIn("langweilst dich sehr", M.boredom_hint(91))


if __name__ == "__main__":
    unittest.main(verbosity=2)
