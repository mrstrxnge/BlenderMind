import tempfile
import unittest
from pathlib import Path
from types import SimpleNamespace
from agent.resident import Resident


class Scene:
    held = ""
    resources = {"thirst"}
    def __init__(self):
        self.world = SimpleNamespace(visited_cells=set())
        self.state = SimpleNamespace(x=0,y=0,yaw=0)
        self.act = SimpleNamespace(apply_action=lambda *args: dict(moved_m=0,collided=False))
    def pose(self):
        return 0,0,0
    def sense(self):
        return [dict(key="1",name="Bach",xy=[0,1],needs=["thirst"],distance=1.)]
    def interact(self, obj, values):
        return dict(interaction=True,restore={"thirst":.45},message="Getrunken · Bach")


class ResidentTests(unittest.TestCase):
    def test_confirmed_drink_and_needs(self):
        r = Resident()
        self.assertNotIn("hunger",r.snapshot()["values"])
        self.assertNotIn("thirst",r.snapshot()["values"])
        r.values["thirst"] = .9
        r.step(Scene())
        self.assertLess(r.values["thirst"],.5)
        self.assertIn("thirst",r.snapshot()["values"])
        self.assertEqual(r.successes,1)
        self.assertEqual(r.interests["Bach"]["count"],1)

    def test_rest_hysteresis(self):
        r = Resident()
        r.values["energy"] = .19
        r.step(Scene())
        self.assertTrue(r.resting)
        r.step(Scene())
        self.assertTrue(r.resting)
        self.assertEqual(r.seconds,4.)
        self.assertFalse(r.interests)
        r.values["energy"] = .8
        r.step(Scene())
        self.assertFalse(r.resting)

    def test_profile_isolation(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"one.json"
            r = Resident(path)
            r.step(Scene())
            r.say("Du","privat")
            r.save()
            with self.assertRaises(RuntimeError):
                Resident(path)
            r.close()
            fresh = Resident(path)
            self.assertEqual(r.saved(),fresh.saved())
            self.assertFalse(fresh.chat)
            self.assertIsNone(fresh.target)
            fresh.close()
            other = Resident(Path(d)/"other.json")
            self.assertFalse(other.history)
            other.close()

    def test_bounded_long_run(self):
        r = Resident()
        for i in range(10000):
            r.advance(1,dict(blocked=i%2==0,arrived=i%2==1),True)
        self.assertLessEqual(len(r.timeline),60)
        self.assertTrue(all(0<=v<=1 for v in r.values.values()))
        self.assertTrue(all(0<=v<=1 for v in r.traits.values()))

    def test_chat_no_time_or_displacement(self):
        r = Resident()
        r.say("Du","Wie geht es dir?")
        self.assertEqual(r.seconds,0.)
        self.assertEqual(r.values["contact"],0.)
