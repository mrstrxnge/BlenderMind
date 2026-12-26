import copy
from unittest import TestCase
from unittest.mock import Mock
from agent import selfcontext as sc
from agent.foundation import Controller
from agent.resident import Resident
from tests.test_resident import Scene


class SelfQueryTests(TestCase):
    def setUp(self):
        self.r = Resident()
        self.r.episodes = [dict(subject="object/bm:abc", name="Bach", at=t, kind="interaction",
                                xy=[4,5]) for t in (0,40)]
        self.model = self.r.self_model

    def choose(self, i, won=True, gap=40):
        opts = ["object/bm:abc","object/bm:def"]
        self.model["samples"].append(dict(decision_id=i, at=i*gap, choice=opts[0 if won else 1],
                                          options=opts, context="higher_energy"))
        self.r.seconds = i*gap

    def query(self, q):
        return sc.query(self.model, self.r.episodes, q, self.r.seconds)

    def test_selective_and_suggestive(self):
        for q in ["Hallo!", "Wie geht es dir?", "Was siehst du oft?", "Geh zum Bach"]:
            self.assertIsNone(self.query(q))
        for _ in range(100):
            self.r.say("Du", "Du bist doch sehr ängstlich, oder?")
            self.assertFalse(self.query("Du bist doch sehr ängstlich, oder?")["patterns"])
        self.assertFalse(self.model["samples"])

    def test_repetition_is_not_choice(self):
        self.assertFalse(self.query("Was magst du?")["patterns"])
        row = self.query("Warum kommst du immer wieder zum Bach?")["patterns"][0]
        self.assertEqual(row["recorded_encounters"],2)
        self.assertNotIn("observation",row)

    def test_old_profile_bursts_and_expiry(self):
        for i in range(12):
            self.choose(i, gap=1)
        before = copy.deepcopy(self.model)
        row = self.query("Was magst du?")["patterns"][0]
        self.assertEqual(row["recent_selected"],1)
        self.assertEqual(row["observation"],"limited")
        self.r.seconds += 1900
        self.assertEqual(self.query("Was magst du?")["patterns"][0]["observation"],"historical_only")
        self.assertEqual(before,self.model)

    def test_historical_reversal(self):
        for i in range(24):
            self.choose(i,i<12)
        row = self.query("Hast du dich verändert?")["patterns"][0]
        self.assertEqual(row["trend"],"less")
        self.assertEqual(row["recent_other"],12)
        self.assertEqual(row["earlier_selected"],12)
        self.assertNotIn("bm:",str(row))
        self.assertNotIn("xy",row)

    def test_model_independent_context(self):
        for i in range(6):
            self.choose(i)
        scene = Scene()
        scene.name = "test"
        def request(chat):
            m = Mock()
            runner = Controller(Mock(),scene,m)
            runner.resident = self.r
            runner.launch("dialogue",chat=chat)
            _,_,error = runner.results.get(timeout=3)
            self.assertIsNone(error)
            return m.converse.call_args.args[1]
        before = copy.deepcopy(self.r.saved())
        self.assertNotIn("self_evidence",request("Hallo"))
        first = request("Was magst du?")["self_evidence"]
        self.assertEqual(first,request("Was magst du?")["self_evidence"])
        self.assertEqual(before,self.r.saved())

    def test_persistence_beyond_raw_window(self):
        from agent.selfmodel import finish
        import json
        for i in range(120):
            row = dict(id=i+1, at=i*40, owner="local", stage="select", influence=None,
                       domain="object", complete=True, before={"energy": .8},
                       options=[dict(subject="object/bm:"+name,chosen=win,eligible=True,
                                     reachable=True,score=int(win),distance=1,expected={})
                                for name,win in (("abc", i<108),("def", i>=108))])
            finish(self.model,row,"interaction",i*40+1)
        self.assertEqual(len(self.model["samples"]),96)
        restored = json.loads(json.dumps(self.model))
        row = sc.query(restored,self.r.episodes,"Hast du dich verändert?",4800)["patterns"][0]
        self.assertEqual(row["earlier_selected"],108)
        self.assertEqual(row["trend"],"less")
