"""Observer diagnostics derive only from real Playback samples."""
from copy import deepcopy
import json
import os
import unittest
from unittest.mock import patch

from agent import act, livecore, native_debug as debug


class ObserverTests(unittest.TestCase):
    def play(self, action, result, source="modell"):
        state = act.CharState(0,0,0)
        self.p = livecore.Playback(state,None)
        def apply(state, world, a):
            if result.get("path"):
                state.x,state.y,state.yaw = result["path"][-1]
            return result
        with patch.object(act, "apply_action", apply):
            self.p.start(action, 0)
        self.observer = debug.Observer()
        self.observer.begin(self.p, source, 3)

    def sample(self, frac=.25):
        return self.observer.snapshot(self.p, self.p.duration*frac, False, "Test", False)

    def test_corner_split_uses_visible_time_and_does_not_mutate_playback(self):
        action = dict(aktion="geh_zu", _ziel=(6,4), denken="private")
        self.play(action, dict(path=[(0,0,0),(1,0,90),(1,1,0)]), "kommando")
        before = deepcopy(vars(self.p))
        info = self.sample()
        self.assertEqual(info["goal"], [6,4])
        self.assertEqual(info["source"], "Kommando")
        self.assertEqual(info["done"][-1], self.p.visual_pose(self.p.duration*.25)[:2])
        self.assertEqual(info["planned"], [info["done"][-1], (1,0), (1,1)])
        self.assertEqual(self.sample(.75)["done"][1], (1,0))
        self.assertNotIn("private", json.dumps(info))
        self.assertEqual(before, vars(self.p))
        self.observer.finish(self.p, True)
        end = self.sample(1)
        self.assertEqual(end["done"], [(0,0),(1,0),(1,1)])
        self.assertEqual(end["planned"], [])
        self.assertFalse(end["arrived"])
        self.assertIsNone(end["goal"])

    def test_pause_abort_and_identity(self):
        self.play(dict(aktion="zu_beobachter", _obs=dict(x=1,y=8)), dict(path=[(0,0,0),(1,1,0)]))
        before = self.sample()
        self.assertEqual(before["goal"], [1,8])
        self.p.shift(100)
        now = 100 + self.p.duration*.25
        self.assertAlmostEqual(before["done"][-1][1], self.p.visual_pose(now)[1])
        self.p.freeze(now)
        self.observer.finish(self.p, False)
        info = self.sample()
        self.assertEqual(info["state"], "abgebrochen")
        self.assertFalse(info["planned"] or info["done"] or info["goal"])
        status = dict(observer_debug=info, revision="a")
        self.assertIsNotNone(debug.checked(status, "a", os.getpid()))
        self.assertIsNone(debug.checked(status, "b", os.getpid()))
        self.assertIsNone(debug.checked(status, "a", os.getpid()+1))
        for invalid in ([[0, float("nan")]], [[1,2]]*70, [[True,2]], "invalid"):
            info["done"] = invalid
            self.assertIsNone(debug.checked(status, "a", os.getpid()))

    def test_no_route_for_wait_turn_or_blocked_and_no_future_hit(self):
        for action in ("warten","drehen","gehen"):
            self.play(dict(aktion=action), dict(collided=action=="gehen"), "queue")
            info = self.sample()
            self.assertFalse(info["planned"] or info["done"] or info["goal"] or info["last_block"])
            self.assertEqual(info["source"], "Plan")
        self.observer.finish(self.p, True)
        self.assertEqual(self.sample()["last_block"], [3,"Kollision",(0,0)])
        self.p.last_action, self.p.last_result = dict(aktion="warten"), {}
        self.observer.begin(self.p,"autopilot",4)
        self.assertEqual(self.sample()["source"], "Autopilot")
        self.assertEqual(self.sample()["last_block"][0], 3)
        self.assertIsNone(debug.Observer().last_block)

    def test_long_paths_and_nearby_geometry_have_hard_limits(self):
        self.play(dict(aktion="geh_zu"), dict(path=[(i,i,0) for i in range(70)]))
        info = self.sample()
        self.assertTrue(info["limited"])
        self.assertFalse(info["done"] or info["planned"])
        boxes = [[-20,-20,-15,-15]] + [[-12,-10,14,23]]*100
        self.assertEqual(debug.nearby({"blockers": boxes},0,0), [(-8,-8,8,8)]*32)
