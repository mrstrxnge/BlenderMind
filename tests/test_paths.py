import math
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent import act, decision, livecore, paths, pino, resident_tools


class PathTests(unittest.TestCase):
    def setUp(self):
        self.trail = paths.Trail()
        self.state = act.CharState(0, 0, 0)
        self.playback = livecore.Playback(self.state, None)

    def start(self, *points):
        def move(state, world, action):
            state.x, state.y = points[-1]
            return dict(path=[(*p, 0) for p in points],
                        moved_m=round(sum(math.dist(a, b) for a, b in zip(points, points[1:])), 3))
        with patch.object(act, "apply_action", move):
            self.playback.start(dict(aktion="geh_zu"), 0)
        self.trail.begin(self.playback)

    def walk(self, *points):
        self.start(*points)
        self.assertTrue(self.trail.finish(self.playback, self.playback.end_t))
        self.assertFalse(self.trail.finish(self.playback, self.playback.end_t))

    def query(self, command):
        snapshot = resident_tools.Snapshot.capture(self.state, pino.Needs(), [], trail=self.trail)
        return snapshot.query(command)[1]

    def test_freeze_uses_eased_polyline_and_lookahead(self):
        self.start((0, 0), (0, 1), (1, 1))
        pb = self.playback
        now = pb.end_t * .4
        visible = pb.visual_pose(now)
        self.assertNotEqual(visible, pb.display(now))
        self.assertEqual(visible[0], 0)
        self.assertTrue(0 < visible[1] < 1)
        self.assertEqual(pb.checkpoint_pose(pb.end_t), pb.b)
        self.assertEqual(pb.checkpoint_pose(now), visible)
        self.assertEqual((self.state.x, self.state.y), (1, 1))
        pb.freeze(now)
        self.assertFalse(pb.busy)
        self.assertEqual(pb.visual_pose(now + 50), visible)
        self.assertFalse(self.trail.finish(pb, now + 50))
        self.assertFalse(self.trail.edges)

    def test_pause_abort_teleport_and_replaced_action(self):
        self.start((0, 0), (1, 0))
        end = self.playback.end_t
        self.playback.shift(10)
        self.assertFalse(self.trail.finish(self.playback, end))
        self.assertFalse(self.trail.finish(self.playback, end + 10, cancelled=True))
        self.start((1, 0), (2, 0))
        self.state.x = 8
        self.assertFalse(self.trail.finish(self.playback, 100))
        self.start((8, 0), (9, 0))
        self.playback.start(dict(aktion="warten"), 1)
        self.assertFalse(self.trail.finish(self.playback, 100))
        self.start((90, 0), (91, 0))  # inconsistent first segment
        self.assertFalse(self.trail.finish(self.playback, 100))
        self.assertEqual(self.trail.points, ())

    def test_exact_identity_disconnected_and_shortest(self):
        self.walk((0, 0), (0, 3), (2, 3), (2, 0))
        self.assertEqual(self.query("route 1")["meter"], 8)
        self.walk((2, 0), (1, 0), (0, 0))
        self.assertEqual(self.query("orte")["hier"], 1)
        self.assertEqual(self.query("route 4")["rueckweg"], [(1, 0), (2, 0)])
        self.state.x = .00001
        self.assertIn("fehler", self.query("route 1"))
        self.walk((.00001, 0), (1, 1))
        self.assertIn("fehler", self.query("route 1"))
        self.assertEqual(self.query("route 7")["meter"], 0)

    def test_remote_restart_and_isolation(self):
        self.walk((0, 0), (1, 0), (1, 1))
        with tempfile.TemporaryDirectory() as root:
            db = str(Path(root) / "life.sqlite")
            mind = decision.Mind(db, "A")
            self.assertIsNone(mind.call("load_paths", pack="map"))
            mind.call("save_paths", pack="map", paths=self.trail.dump())
            mind.call("close")
            remote = decision.Remote(sys.executable, db, "A")
            try:
                self.trail = paths.Trail(remote.call("load_paths", pack="map"))
                self.assertEqual(self.query("route 1")["meter"], 2)
                self.assertIsNone(remote.call("load_paths", pack="other"))
            finally:
                remote.call("close")
            for other in (decision.Mind(db, "B"), decision.Mind(db, "A", "other"),
                          decision.Mind(str(Path(root) / "other.sqlite"), "A")):
                self.assertIsNone(other.call("load_paths", pack="map"))
                other.call("close")

    def test_capacity_and_old_data(self):
        for bad in ({}, [], {"version": 2}, dict(version=1, serial=1, nodes=[], edges=[[1, 2]])):
            self.assertFalse(paths.Trail(bad).writable)
        for i in range(260):
            self.walk((i, 0), (i + 1, 0))
        self.assertEqual(len(self.trail.points), paths.LIMIT)
        self.assertIn("fehler", self.query("route 1"))
        self.assertEqual(self.query("orte 2")["wegpunkte"][0]["n"], 249)
        self.assertTrue(self.query("route 6")["gekuerzt"])
        self.assertEqual(len(self.query("route 6")["rueckweg"]), 12)

    def test_sparse_observations_and_memories(self):
        tools = resident_tools.Snapshot.capture(
            self.state, pino.Needs(), [None, {}, dict(world_id="B", text="privat")],
            seen={"old": dict(name="Alt", source="geometry")}, notebook=None, world="A")
        for cmd, key in (("erinnere privat", "treffer"), ("notizen", "zeilen"),
                         ("untersuche", "sicht"), ("erfahrungen", "erlebnisse")):
            self.assertEqual(tools.query(cmd)[1][key], [])
