import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import patch

from agent import act, experience, worlddata as W
from agent.navgrid import NavGrid
from agent.resident import Resident


class ExperienceTests(unittest.TestCase):
    def setUp(self):
        self.nav = NavGrid(0, 0, .5, 24, 20, bytearray([1]*480))
        for name, value in (("nav_grid", self.nav), ("all_colliders", []), ("in_bounds", True)):
            self.enterContext(patch.object(W, name, return_value=value))
        self.state = act.CharState(7.25, 2.25, 0)
        self.obj = dict(key="A", name="A", preference_key="stable", xy=[7.25, 3.25],
                        needs=[], distance=1.)
        self.visible = [self.obj]
        self.scene = SimpleNamespace(state=self.state, world=W.World(), act=act, held="",
            resources={"thirst"}, sense=lambda: self.visible,
            pose=lambda: (self.state.x, self.state.y, self.state.yaw),
            interact=lambda o, v: dict(interaction=True, restore={"thirst": .4}, message="ok"))
        self.r = Resident()
        self.r.values["thirst"] = .9
        self.r.step(self.scene)
        self.token = "thirst/stable"
        self.item = self.r.outcomes[self.token]
        self.visible = []
        self.state.x = 1.25
        self.r.advance(50, {}, False)
        self.r.values["thirst"] = .9

    def test_return_rest_save_and_verify(self):
        r = self.r
        r.step(self.scene)
        self.assertEqual(r.last_decision["reason"], "remembered_effect")
        self.assertEqual(r.target, (7.25, 2.25))
        r.values["energy"] = .1
        r.step(self.scene)
        self.assertIsNone(r.target)
        self.assertEqual(r.intention, self.token)
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"profile.json"
            from agent.foundation_protocol import atomic_json
            atomic_json(path, r.saved())
            r = Resident(path)
            self.addCleanup(r.close)
            self.assertEqual(r.intention, self.token)
            self.assertIsNone(r.target)
            r.values["energy"] = .9
            r.say("Du", "A ist weg")
            self.assertEqual(r.outcomes[self.token]["misses"], 0)
            for _ in range(15):
                r.step(self.scene)
                if r.last_decision["reason"] == "verify_view":
                    break
            self.assertAlmostEqual(self.state.yaw, 0)
            self.assertEqual(r.last_decision["reason"], "verify_view")
            self.assertFalse(r.places)
            self.obj.update(key="B", name="B")
            self.visible = [self.obj]
            r.step(self.scene)
            self.assertEqual(r.outcomes[self.token]["count"], 2)
            self.assertEqual(r.outcomes[self.token]["name"], "B")
            self.assertIsNone(r.intention)

    def test_missing_requires_view_and_backs_off(self):
        self.obj["xy"] = [9, 9]
        self.r.step(self.scene)
        self.assertEqual(self.r.target, (7.25, 2.25))
        self.assertNotIn("pose", self.r.expectation())
        self.assertEqual(self.item["misses"], 0)
        for _ in range(15):
            self.r.step(self.scene)
            if self.item["misses"]:
                break
        self.assertEqual(self.item["misses"], 1)
        recalled = self.r.recollections("Was ist mit dem Wasser passiert?")
        self.assertEqual([e["kind"] for e in recalled], ["interaction", "not_seen"])
        self.assertNotIn("effects", recalled[-1])
        self.assertEqual(self.item["relief"], .4)
        self.assertIsNone(self.r.intention)
        self.assertGreater(self.item["retry"], self.r.seconds)

    def test_unreachable_does_not_disprove(self):
        for j in range(20):
            self.nav.walk[j*24+8] = 0
        self.r.step(self.scene)
        self.assertIsNone(self.r.intention)
        self.assertEqual(self.item["misses"], 0)
        self.assertGreater(self.item["retry"], self.r.seconds)

    def test_dry_and_recovery(self):
        self.visible = [self.obj]
        self.scene.interact = lambda o,v: dict(interaction=True, restore={}, message="dry")
        self.r.step(self.scene)
        item = self.r.outcomes[self.token]
        self.assertAlmostEqual(item["relief"], .16)
        self.assertEqual(item["outcome"], "no_effect")
        self.assertGreater(item["retry"], self.r.seconds)
        experience.learn(self.r.outcomes, self.obj, self.scene.pose(), 200,
                         {"thirst": .9}, {"thirst": .5}, {"thirst": .4})
        self.assertGreater(self.r.outcomes[self.token]["relief"], .16)

    def test_reevaluate_after_rest(self):
        self.r.step(self.scene)
        self.r.values["energy"] = .1
        self.r.step(self.scene)
        self.r.values.update(energy=.9, thirst=.1)
        self.r.step(self.scene)
        self.assertIsNone(self.r.intention)

    def test_no_identity_no_learning_and_bounded(self):
        memory = {}
        for i in [None, *range(80)]:
            obj = dict(self.obj, preference_key=None if i is None else str(i))
            experience.learn(memory, obj, self.scene.pose(), i or 0, {"thirst": .3},
                             {"thirst": 0}, {"thirst": .9})
            if i is None:
                self.assertFalse(memory)
        self.assertEqual(len(memory), 64)
        self.assertEqual(memory["thirst/79"]["relief"], .3)

    def test_unseen_scene_flags_do_not_activate_needs(self):
        r = Resident()
        self.scene.resources = {"hunger", "thirst"}
        r.values["energy"] = .1
        r.step(self.scene)
        self.assertNotIn("hunger", r.snapshot()["values"])
        self.assertNotIn("thirst", r.snapshot()["values"])
        self.assertFalse(r.outcomes)

    def test_stronger_outcome_can_outweigh_distance(self):
        weak = dict(self.item, relief=.08, pose=[2.25, 2.25, 0], key="near")
        self.r.outcomes["thirst/near"] = weak
        self.r.step(self.scene)
        self.assertEqual(self.r.intention, self.token)
        self.r.cancel()
        self.item["misses"] = 4
        self.r.step(self.scene)
        self.assertEqual(self.r.intention, "thirst/near")

    def test_old_profile_does_not_invent_effects(self):
        from agent.foundation_protocol import atomic_json
        with tempfile.TemporaryDirectory() as d:
            old = self.r.saved()
            del old["outcomes"], old["intention"]
            path = Path(d)/"old.json"
            atomic_json(path, old)
            loaded = Resident(path)
            self.addCleanup(loaded.close)
            self.assertFalse(loaded.outcomes)
            self.assertIsNone(loaded.intention)
            self.assertEqual(loaded.interests, self.r.interests)
