import json
from pathlib import Path
from tempfile import TemporaryDirectory
import unittest
from unittest.mock import Mock

from agent import autobiography as bio
from agent.foundation import Controller
from agent.foundation_protocol import atomic_json
from agent.resident import Resident
from tests.test_resident import Scene


class MemoryTests(unittest.TestCase):
    def setUp(self):
        self.r = Resident()
        self.scene = Scene()
        self.obj = self.scene.sense()[0]
        self.obj["preference_key"] = "private-uuid"
        self.scene.sense = lambda: [self.obj]

    def drink(self, amount):
        self.r.advance(40, {}, False)
        self.r.values.update(thirst=.9, energy=.9)
        self.scene.interact = lambda obj, v: dict(interaction=True, verb="Getrunken",
            message="Getrunken", restore={"thirst": amount})
        self.r.step(self.scene)

    def test_change_and_recovery_follow_identity(self):
        self.drink(.4)
        self.obj["name"] = "Quelle"
        self.drink(0)
        self.drink(.4)
        events = self.r.recollections("Was hast du am Bach erlebt?")
        self.assertEqual([e["name"] for e in events], ["Bach", "Quelle", "Quelle"])
        self.assertEqual(len({e["subject"] for e in events}), 1)
        self.assertIsNone(events[0]["effects"]["thirst"]["expected"])
        self.assertEqual(events[1]["effects"]["thirst"],
                         dict(expected=.4, observed=0., revised=.16))
        self.assertGreater(events[2]["effects"]["thirst"]["revised"], .16)
        self.assertNotEqual(*events[0]["preference"])
        self.assertGreater(events[0]["seconds_ago"], events[-1]["seconds_ago"])

    def test_place_does_not_merge_with_object(self):
        self.drink(.45)
        self.r.record_visit([0, 0])
        self.r.record_visit([0, 0])
        self.assertEqual([e["visits"] for e in self.r.recollections("Welcher Ort?")], [1,2])
        self.assertEqual(len(self.r.recollections("Durst?")), 1)
        self.assertFalse(self.r.recollections("Hunger?"))

    def test_dialogue_only_receives_detached_evidence(self):
        self.drink(.45)
        self.r.say("Du", "Warum magst du den Bach?")
        model = Mock()
        model.converse.return_value = "ok"
        self.scene.name = "test"
        runner = Controller(Mock(), self.scene, model)
        runner.resident = self.r
        runner.launch("dialogue", chat="Warum magst du den Bach?")
        _, _, error = runner.results.get(timeout=3)
        self.assertIsNone(error)
        context = model.converse.call_args.args[1]
        rows = context["past_episodes"]
        self.assertEqual(rows[0]["action"], "Getrunken")
        self.assertFalse(context["events"])
        self.assertNotIn("private-uuid", json.dumps(context))
        self.assertNotIn("xy", rows[0])
        rows[0]["effects"].clear()
        self.assertTrue(self.r.episodes[0]["effects"])

    def test_no_chat_feedback_or_ambiguous_evidence(self):
        self.r.say("Du", "Der Bach ist trocken")
        self.r.say("Wesen", "Ich habe getrunken")
        self.obj["preference_key"] = None
        self.drink(.4)
        self.assertFalse(self.r.episodes)
        self.assertFalse(self.r.recollections("Bach?"))

    def test_bounded_and_no_irrelevant_recall(self):
        self.drink(.4)
        self.drink(0)
        for _ in range(120):
            self.drink(.4)
        self.assertEqual(len(self.r.episodes), bio.LIMIT)
        self.assertEqual(self.r.episodes[0]["at"], 40)
        self.assertEqual(self.r.episodes[1]["effects"]["thirst"]["observed"], 0)
        self.assertLessEqual(len(self.r.recollections("Wasser?")), 3)
        self.assertFalse(self.r.recollections("Hallo!"))

    def test_profile_and_legacy(self):
        self.drink(.4)
        with TemporaryDirectory() as d:
            path = Path(d)/"profile.json"
            data = self.r.saved()
            atomic_json(path, data)
            loaded = Resident(path)
            self.assertEqual(loaded.recollections("Bach?"), self.r.recollections("Bach?"))
            loaded.close()
            del data["episodes"]
            atomic_json(path, data)
            loaded = Resident(path)
            self.addCleanup(loaded.close)
            self.assertFalse(loaded.episodes)
            self.assertEqual(loaded.outcomes, self.r.outcomes)
