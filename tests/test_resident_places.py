import math
import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from agent import act, worlddata as W
from agent.foundation_protocol import atomic_json
from agent.navgrid import NavGrid
from agent.resident import Resident


class PlaceTests(unittest.TestCase):
    def setUp(self):
        self.nav = NavGrid(0, 0, .5, 24, 20, bytearray([1]*480))
        self.r = Resident()
        self.scene = SimpleNamespace(state=act.CharState(1.25, 2.25, 0),
                                     world=W.World(), act=act, held="", resources=set(),
                                     sense=lambda: [])
        self.scene.pose = lambda: (self.scene.state.x, self.scene.state.y, 0)
        for name, value in (("nav_grid", self.nav), ("all_colliders", []), ("in_bounds", True)):
            mock = patch.object(W, name, return_value=value)
            mock.start()
            self.addCleanup(mock.stop)

    def test_return_after_rest_around_wall(self):
        for j in range(7):
            self.nav.walk[j*24+8] = 0
        r = self.r
        p = [7.25, 2.25]
        r.record_visit(p)
        r.values["boredom"] = .9
        r.step(self.scene)
        self.assertEqual(r.returning, tuple(p))
        r.values["energy"] = .1
        r.step(self.scene)
        self.assertIsNone(r.target)
        self.assertEqual(r.successes, 0)
        r.values.update(energy=.85, boredom=.1)
        for _ in range(16):
            result, _ = r.step(self.scene)
            if result.get("arrived"):
                break
        self.assertLessEqual(math.dist(p, self.scene.pose()[:2]), .5)
        self.assertEqual(r.places, [p])
        self.assertEqual(r.place_stats[r.place_key(p)]["visits"], 2)
        self.assertEqual(r.successes, 1)
        self.assertIsNone(r.returning)

    def test_disconnected_and_blocked(self):
        for j in range(20):
            self.nav.walk[j*24+8] = 0
        self.r.places = [[4.25, 2.25], [6.25, 2.25], [1.25, 8.25]]
        self.assertEqual(self.r.choose_return(self.nav, (1.25, 2.25), W.cell_of), (1.25, 8.25))

    def test_preference_and_cancellation(self):
        r = self.r
        for p in ([5.25, 2.25], [1.25, 6.25]):
            r.record_visit(p)
        r.place_stats[r.place_key(r.places[1])]["value"] = .95
        self.assertEqual(r.choose_return(self.nav, (1.25, 2.25), W.cell_of), (1.25, 6.25))
        before = r.saved()
        r.resume_place = (1.25, 6.25)
        r.cancel()
        self.assertIsNone(r.resume_place)
        self.assertEqual(r.saved(), before)

    def test_wrong_arrival(self):
        self.r.target = (6., 6.)
        self.scene.act = SimpleNamespace(apply_action=lambda *args: dict(arrived=True))
        result, _ = self.r.commit(self.scene, dict(dauer_s=1))
        self.assertFalse(result["arrived"])
        self.assertFalse(self.r.places)
        self.assertEqual(self.r.successes, 0)

    def test_legacy_and_bounded_storage(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"profile.json"
            old = self.r.saved()
            del old["place_stats"]
            old["places"] = [[1, 2]]
            atomic_json(path, old)
            r = Resident(path)
            self.assertEqual(r.places, [[1, 2]])
            for i in range(30):
                r.record_visit([i, 2])
            r.save()
            r.close()
            loaded = Resident(path)
            self.addCleanup(loaded.close)
            self.assertEqual(len(loaded.place_stats), 20)
            self.assertEqual(r.saved(), loaded.saved())

    def test_discover_leave_and_revisit(self):
        r = self.r
        def travel():
            for _ in range(16):
                result, _ = r.step(self.scene)
                if result.get("arrived"):
                    return
            self.fail("Did not arrive")

        travel()
        first = r.places[0]
        travel()
        self.assertGreater(math.dist(first, self.scene.pose()[:2]), 2)
        r.values["boredom"] = .9
        travel()
        self.assertLessEqual(math.dist(first, self.scene.pose()[:2]), .5)
        self.assertEqual(len(r.places), 2)
        self.assertEqual(r.place_stats[r.place_key(first)]["visits"], 2)

    def test_reload_drops_pending_intent(self):
        self.r.record_visit([6.25, 2.25])
        self.r.values["boredom"] = .9
        self.r.step(self.scene)
        self.r.values["energy"] = .1
        self.r.step(self.scene)
        self.assertIsNotNone(self.r.resume_place)
        self.r.reset_world()
        self.assertIsNone(self.r.resume_place)
        self.assertEqual(len(self.r.places), 1)
