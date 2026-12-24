"""Pure-Tests für die Navigations-Aktion gehe_nach (A*-Pfad, Annäherung, Interaktion)."""
import math
import unittest

from agent import act as A
from agent import brain as B
from agent import geometry as G
from agent import worlddata as W


class NavTests(unittest.TestCase):
    def test_targets_free_for_all_objects(self):
        w = W.World()
        cols = W.all_colliders(w)
        for name in W.OBJECT_NAMES:
            pts = W.target_points(name, w)
            self.assertTrue(pts, name)
            for (x, y, yaw) in pts:
                self.assertFalse(G.circle_blocked(x, y, W.CHAR_RADIUS, cols), (name, x, y, yaw))

    def test_gehe_nach_table_then_place(self):
        w = W.World()
        s = A.CharState()
        w.held = "red_ball"
        w.balls["red_ball"]["support"] = "held"
        r = A.apply_action(s, w, {"aktion": "gehe_nach", "ziel": "table"})
        self.assertIn("angekommen", r["message"], r["message"])
        self.assertTrue(r.get("path"))
        r2 = A.apply_action(s, w, {"aktion": "ablegen", "ziel": "table"})
        self.assertIn("auf dem Tisch abgelegt", r2["message"], r2["message"])
        self.assertIsNone(w.held)

    def test_gehe_nach_ball_then_grab(self):
        w = W.World()
        s = A.CharState()
        r = A.apply_action(s, w, {"aktion": "gehe_nach", "ziel": "blue_ball"})
        self.assertIn("angekommen", r["message"], r["message"])
        r2 = A.apply_action(s, w, {"aktion": "greifen", "ziel": "blue_ball"})
        self.assertEqual(w.held, "blue_ball", r2["message"])

    def test_gehe_nach_ball_on_table_targets_table_side(self):
        w = W.World()
        w.balls["red_ball"].update(x=2.5, y=3.0, z=0.94, support="table")
        pts = W.target_points("red_ball", w)
        for (x, y, yaw) in pts:
            self.assertNotIn(y, (2.55,))
            self.assertLessEqual(abs(x - 2.5), 1.5)

    def test_long_distance_steps_until_arrived_and_door(self):
        w = W.World()
        s = A.CharState(9.5, 9.5, 0.0)
        msgs = []
        for _ in range(6):
            r = A.apply_action(s, w, {"aktion": "gehe_nach", "ziel": "door"})
            msgs.append(r["message"])
            if "angekommen" in r["message"]:
                break
        self.assertIn("angekommen", msgs[-1], msgs)
        self.assertEqual(len(msgs), 3, msgs)      # ~23 m in 9-m-Schritten
        r = A.apply_action(s, w, {"aktion": "oeffnen", "ziel": "door"})
        self.assertIn("geöffnet", r["message"], r["message"])

    def test_path_waypoints_are_free(self):
        w = W.World()
        cols = W.all_colliders(w)
        for goal in ("table", "tree", "crate_1", "blue_ball"):
            path = W.find_path(w, (9.0, 8.0), W.target_points(goal, w)[0][:2])
            self.assertTrue(path, goal)
            px, py = 9.0, 8.0
            for (qx, qy) in path:
                n = max(1, int(math.hypot(qx - px, qy - py) / 0.1))
                for k in range(1, n + 1):
                    t = k / n
                    self.assertFalse(G.circle_blocked(px + (qx - px) * t, py + (qy - py) * t, W.CHAR_RADIUS, cols),
                                     (goal, qx, qy))
                px, py = qx, qy

    def test_validation_gehe_nach(self):
        ok, warn = B.validate_action({"aktion": "gehe_nach", "ziel": "table"})
        self.assertEqual(ok["aktion"], "gehe_nach")
        self.assertEqual(ok["ziel"], "table")
        bad, warn = B.validate_action({"aktion": "gehe_nach"})
        self.assertEqual(bad["aktion"], "warten")
        self.assertTrue(any("gehe_nach" in w for w in warn))
        self.assertIn("gehe_nach", B.ALLOWED_ACTIONS)
        self.assertIn("gehe_nach", B.LIFE_SYSTEM_PROMPT)

    def test_playback_follows_path(self):
        from agent import livecore as LC
        w = W.World()
        s = A.CharState()
        w.held = "red_ball"
        w.balls["red_ball"]["support"] = "held"
        pb = LC.Playback(s, w)
        r = pb.start({"aktion": "gehe_nach", "ziel": "table", "dauer_s": 1.0, "richtung_grad": 0}, 100.0)
        self.assertTrue(pb.busy)
        self.assertGreater(pb.duration, 2.0)
        mid = pb.display(100.0 + pb.duration * 0.5)
        end = pb.display(100.0 + pb.duration + 1.0)
        self.assertGreater(math.hypot(mid[0] - s.x, mid[1] - s.y), 0.5)
        self.assertAlmostEqual(end[0], s.x, places=3)
        self.assertAlmostEqual(end[1], s.y, places=3)
        self.assertTrue(pb.done(100.0 + pb.duration + 0.1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
