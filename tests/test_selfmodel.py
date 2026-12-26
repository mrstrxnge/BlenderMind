import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest
from types import SimpleNamespace
from unittest.mock import patch

from agent import act, selfmodel, worlddata as W
from agent.foundation_protocol import atomic_json
from agent.navgrid import NavGrid
from agent.resident import Resident
from agent.selfassessment import assess
from agent.selfevidence import classify


def object_scene():
    objects = [dict(key=k, name=k, preference_key="bm:"+k, distance=d,
                    needs=[], xy=[1, 1]) for k, d in (("A", .9), ("B", 1.1))]
    return SimpleNamespace(held="", pose=lambda: (0,0,0), sense=lambda: objects,
        interact=lambda o,v: dict(interaction=True, message=o["name"]),
        act=SimpleNamespace(apply_action=lambda *args: dict(moved_m=0)),
        state=None, world=SimpleNamespace(visited_cells=set()))


def walk_scene():
    s = SimpleNamespace(held="", sense=lambda: [], act=act,
                        state=act.CharState(1.25, 2.25, 0), world=W.World())
    s.pose = lambda: (s.state.x, s.state.y, s.state.yaw)
    return s


class PassiveTests(unittest.TestCase):
    def setUp(self):
        self.nav = NavGrid(0,0,.5,24,20,bytearray([1]*480))
        for name, value in (("nav_grid",self.nav),("all_colliders",[]),("in_bounds",True)):
            self.enterContext(patch.object(W, name, return_value=value))

    def test_equal_with_or_without_observation(self):
        def replay(enabled):
            r, s = Resident(passive=enabled), walk_scene()
            r.record_visit([7.25, 2.25])
            r.values["boredom"] = .9
            frames = []
            for i in range(18):
                if i == 1:
                    r.values["energy"] = .1
                if i == 3:
                    r.values["energy"] = .9
                frames.append((r.step(s), s.pose(), json.dumps(r.snapshot(),sort_keys=True)))
            s = object_scene()
            r.cancel()
            r.values["energy"] = .9
            frames.append(r.step(s))
            saved = r.saved()
            saved.pop("self_model")
            for event in saved["episodes"]:
                event.pop("event_id", None)
            return frames, saved, r.recollections("Was hast du erlebt?")
        self.assertEqual(replay(True), replay(False))

    def test_comparison_ids_and_persistence(self):
        r, s = Resident(), object_scene()
        r.step(s)
        row = r.self_model["decisions"][-1]
        self.assertEqual(row["assessment"], "comparable")
        self.assertEqual(row["episode_ids"], [r.episodes[-1]["event_id"]])
        self.assertNotIn("event_id", r.recollections("A")[0])
        self.assertNotIn("self_model",r.snapshot())
        self.assertEqual(r.last_decision["decision_id"],row["id"])
        with tempfile.TemporaryDirectory() as d:
            path = Path(d)/"profile.json"
            atomic_json(path,r.saved())
            before = path.read_bytes()
            tool = Path(__file__).resolve().parents[1]/"tools/self_report.py"
            data = json.loads(subprocess.check_output([sys.executable,str(tool),str(path)]))
            self.assertEqual(path.read_bytes(),before)
            self.assertEqual(data,selfmodel.report(r.self_model))
            loaded = Resident(path)
            loaded.step(s)
            self.assertEqual(loaded.self_model["sequence"],2)
            loaded.close()
            legacy = r.saved()
            del legacy["self_model"]
            atomic_json(path,legacy)
            old = Resident(path)
            self.assertEqual(old.self_model,selfmodel.empty())
            old.close()

    def test_exclusions(self):
        for reason in ("single_option","tie","distance","ambiguous","incomplete","learned_utility"):
            with self.subTest(reason=reason):
                r, s = Resident(), object_scene()
                options = s.sense()
                if reason == "single_option":
                    options.pop()
                if reason == "tie":
                    options[1]["distance"] = .9
                if reason == "distance":
                    options[1]["distance"] = 1.6
                if reason == "ambiguous":
                    options[0]["preference_key"] = None
                if reason == "incomplete":
                    options.extend(dict(options[-1], key=str(i)) for i in range(8))
                if reason == "learned_utility":
                    r.outcomes["thirst/bm:A"] = dict(need="thirst",key="bm:A",retry=0,
                        relief=.3,pose=[0,0,0],at=0,misses=0,count=1)
                r.step(s)
                row = r.self_model["decisions"][-1]
                self.assertEqual(row["assessment"],reason)
                self.assertFalse(r.self_model["samples"])

    def test_single_option_and_chat_never_become_evidence(self):
        r, s = Resident(), object_scene()
        s.sense().pop()
        for i in range(100):
            r.say("Wesen","Ich mag A")
            r.say("Du","Du magst A")
            r.advance(40,{},False)
            r.values.update(energy=.9,drive=.9)
            r.step(s)
        self.assertEqual(len(r.self_model["decisions"]),64)
        self.assertFalse(selfmodel.report(r.self_model)["hypotheses"])

    def test_route_grouping_and_interruption(self):
        r, s = Resident(), walk_scene()
        r.record_visit([9.25,2.25])
        r.values["boredom"] = .9
        r.step(s)
        r.step(s)
        first = r.self_model["decisions"][0]
        self.assertEqual(first["steps"],2)
        r.values["energy"] = .1
        r.step(s)
        self.assertEqual(first["outcome"],"interrupted")
        self.assertEqual(r.self_model["decisions"][-1]["influence"],"rest")
        r.values["energy"] = .9
        for _ in range(12):
            result, _ = r.step(s)
            if result.get("arrived"):
                break
        last = r.self_model["decisions"][-1]
        self.assertEqual(last["influence"],"resumed")
        self.assertEqual(last["outcome"],"arrived")
        self.assertFalse(r.self_model["samples"])

    def test_two_confirmed_routes_count_once_on_arrival(self):
        for j in range(7):
            self.nav.walk[j*24+5] = 0
        r, s = Resident(), walk_scene()
        r.places = [[5.25,2.25],[1.25,6.75]]
        r.values["boredom"] = .9
        r.step(s)
        self.assertFalse(r.self_model["samples"])
        for _ in range(10):
            if r.step(s)[0].get("arrived"):
                break
        self.assertEqual(len(r.self_model["samples"]), 1)
        self.assertEqual(len(r.self_model["decisions"]), 1)
        row = r.self_model["decisions"][0]
        self.assertEqual(row["target"], [1.25,6.75])
        self.assertGreater(row["moved_m"], 3)
        self.assertEqual(row["episode_ids"], [r.episodes[-1]["event_id"]])
        self.assertEqual(len(row["options"]),2)

    def test_pruned_returns_do_not_count(self):
        r, s = Resident(), walk_scene()
        r.places = [[4.25,2.25],[8.25,2.25]]
        r.values["boredom"] = .9
        for _ in range(10):
            if r.step(s)[0].get("arrived"):
                break
        self.assertEqual(r.self_model["decisions"][0]["assessment"],"incomplete")
        self.assertFalse(r.self_model["samples"])

    def test_actual_choice_and_counterexample(self):
        r, s = Resident(), object_scene()
        r.step(s)
        row = r.self_model["decisions"][-1]
        self.assertEqual(classify(dict(row,owner="observer")), "constrained")
        self.assertEqual(classify(dict(row,stage="continue")), "continuation")
        hypotheses = selfmodel.report(r.self_model)["hypotheses"]
        self.assertEqual(hypotheses["object/bm:A"]["chosen"],1)
        self.assertEqual(hypotheses["object/bm:B"]["counter_ids"],[1])

    def test_revision_and_replay(self):
        samples = [dict(decision_id=i, at=40*i, options=["A","B"],
                        context=str(i%2), choice="A" if i<12 else "B") for i in range(17)]
        for n,state in ((1,"unknown"),(3,"tentative"),(8,"supported"),(12,"stable"),
                        (13,"stable"),(15,"challenged"),(17,"retired")):
            self.assertEqual(assess(samples[:n])["A"]["status"],state)
        self.assertEqual(assess(samples),assess(samples+samples))
        self.assertEqual(assess(samples),assess(json.loads(json.dumps(samples))))
