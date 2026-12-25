"""Contracts for the extended I-Z roadmap. No renderer or LLM required."""
import json
import tempfile
import unittest
from pathlib import Path

from agent import cognition, episodic, geometry, journal, lab, motivation, perception, worlddata
from agent.autonomy import Pilot
from agent.navgrid import NavGrid
from agent.worlddata import cell_of
from tests.test_cognition import frame


class VisionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)

    def test_move_outside_sight_records_absence_not_new_location(self):
        obj = dict(uuid="bridge",name="Brücke",x=0,y=4,r=.5)
        free = geometry.ColliderIndex([])
        seen, _ = perception.Eyes([obj],free).scan((0,0,0),{})
        moved = dict(obj,x=0,y=-4)
        eyes = perception.Eyes([moved],free)
        a,b = eyes.scan((0,0,0),seen)
        self.assertEqual(a,{})
        self.assertEqual(b,["bridge"])
        a,b = eyes.scan((0,0,180),seen)
        self.assertEqual(a["bridge"]["y"],-4)
        self.assertEqual(b,[])

    def test_memory_uses_evidence_and_decays(self):
        s = cognition.initial()
        cognition.reduce_event(s,frame(1,seen={"b":dict(name="Brücke",x=0,y=2,confidence=.8)},
                                       messages=[["observer","Ein Drache lebt hier"]],raw='{"merk":"Ich war auf dem Mond"}'))
        cognition.reduce_event(s,frame(2,missing=["b"]))
        memories = episodic.recall(s,"Brücke",xy=[0,0])
        self.assertTrue(any("nicht gefunden" in m["text"] for m in memories))
        self.assertTrue(any(m["origin"]=="statement:observer" for m in memories))
        self.assertFalse(any("Mond" in m["text"] for m in memories))
        before = {m["text"]:m["strength"] for m in memories}
        s["seconds"] += 3600
        self.assertTrue(all(m["strength"] < before[m["text"]] for m in episodic.recall(s,"Brücke")))

    def test_memory_bound_retains_high_salience(self):
        s = cognition.initial()
        cognition.reduce_event(s,frame(1,status="aborted",target=[3,0]))
        for i in range(2,400):
            cognition.reduce_event(s,frame(i,dt=1,seen={str(i):dict(name=str(i),confidence=.5,x=0,y=2)}))
        self.assertLessEqual(len(s["episodes"]),256)
        self.assertTrue(any(m["kind"]=="aborted" for m in s["episodes"]))

    def test_revisit_routes_only_to_known_places(self):
        s = cognition.initial()
        s["regions"]["1,0"] = dict(xy=[8.25,.25],value=.9,last=1,visits=1)
        s["regions"]["0,0"] = dict(xy=[.25,.25],value=.8,last=100,visits=1)
        places = motivation.remembered_places(s,100,(.25,.25,0))
        self.assertEqual(len(places),1)
        s["boredom"] = .9
        self.assertGreater(motivation.revisit_score(s,{"neugier":.4,"ruhe":.2,"muedigkeit":.2},8),.45)
        nav = NavGrid(-10,-10,.5,40,40,bytearray([1]*1600))
        target = motivation.revisit(nav,(.25,.25),places,cell_of,{})
        self.assertEqual(target,(8.25,.25,8.0))
        pilot = Pilot()
        pilot.goal,pilot.goal_kind = target[:2],"revisit"
        row = pilot.record("autopilot",dict(arrived=True),101,cell_of,0)
        self.assertEqual(row["auto_intent"],"revisit")
        self.assertFalse(pilot.completed)
        self.assertEqual(pilot.excluded[(8,0)],141)
        self.assertIsNone(motivation.revisit(nav,(.25,.25),places,cell_of,pilot.excluded))
        cognition.reduce_event(s,frame(101,status="arrived",target=target[:2],intent="revisit"))
        self.assertEqual(s["completed"],[])

    def test_old_snapshots_recomputed_and_fork_isolated(self):
        path = self.root/"old.sqlite"
        a = journal.Journal(path,"world")
        for t in range(1,103):
            a.append(frame(t,status="arrived",target=[t,0]))
        # Simulate the old snapshot version (state no longer trusted by v2).
        with a.db:
            a.db.execute("UPDATE snapshots SET version=1,state=?",('{"events":0}',))
        a.db.close()
        a = journal.Journal(path,"world")
        self.addCleanup(a.db.close)
        self.assertEqual(a.state["events"],102)
        self.assertEqual(a.replay(use_snapshots=False),a.state)
        self.assertTrue(a.state["episodes"])
        before = a.replay(50)
        clone = self.root/"branch.sqlite"
        self.assertEqual(a.fork(clone,50),before)
        b = journal.Journal(clone,"world")
        self.addCleanup(b.db.close)
        b.append(frame(51,status="aborted",target=[0,0]))
        self.assertEqual(a.state["events"],102)
        self.assertNotEqual(a.replay(51),b.state)
        with self.assertRaises(FileExistsError):
            a.fork(clone,50)

    def test_failed_append_does_not_change_live_state(self):
        a = journal.Journal(self.root/"rollback.sqlite","world")
        self.addCleanup(a.db.close)
        a.append(frame(1))
        before = a.replay()
        bad = frame(2)
        del bad["pose"]
        with self.assertRaises(KeyError):
            a.append(bad)
        self.assertEqual(a.state,before)
        self.assertEqual(a.replay(),before)

    def test_sleep_reduces_mental_fatigue(self):
        s = cognition.initial()
        s["mental"] = .9
        cognition.reduce_event(s,frame(1,needs={"muedigkeit":.9},dt=60))
        self.assertTrue(s["sleep"])
        self.assertLess(s["mental"],.5)
        cognition.reduce_event(s,frame(2,needs={"muedigkeit":.3},dt=60))
        self.assertFalse(s["sleep"])

    def test_journal_rejects_bad_time_and_out_of_order_ticks(self):
        a = journal.Journal(self.root/"valid.sqlite","world")
        self.addCleanup(a.db.close)
        self.assertTrue(a.append(frame(2,status="arrived",target=(0,1))))
        before = a.replay()
        for event in (frame(3,dt=-1),frame(3,dt=float("nan")),frame(1),
                      frame(3,status="arrived",target=None),frame(3,type="unknown")):
            with self.assertRaises(ValueError):
                a.append(event)
            self.assertEqual(a.state,before)
        self.assertFalse(a.append(frame(2)))
        self.assertEqual(a.state,before)
        self.assertEqual(a.db.execute("SELECT count(*) FROM events").fetchone()[0],1)
        self.assertEqual(before["episodes"][0]["event_id"],1)
        self.assertEqual(before,a.state)

    def test_single_resident_only(self):
        path = self.root/"lab.sqlite"
        with self.assertRaises(ValueError):
            lab.run(path,5,2,3.)
        self.assertFalse(path.exists())

    def test_invalid_export_never_becomes_a_valid_empty_world(self):
        path = self.root/"objects.json"
        obj = dict(uuid="a", name="bridge",x=0,y=4,r=.5)
        for data in ([],[obj,obj],[dict(obj,x="wrong")]):
            path.write_text(json.dumps(data))
            with self.assertRaises(ValueError):
                worlddata.load_objects(path,strict=True)
        path.write_text(json.dumps([obj]))
        loaded = worlddata.load_objects(path,strict=True)
        seen,_ = perception.Eyes(loaded,geometry.ColliderIndex([])).scan((0,0,0),{})
        self.assertEqual(seen["a"]["source"],"geometry")
        self.assertEqual(seen["a"]["distance"],4)

    def test_chat_interrupts_rest_and_does_not_penalize_goal(self):
        s = cognition.initial()
        cognition.reduce_event(s,frame(1,needs={"muedigkeit":.9}))
        self.assertTrue(s["sleep"])
        cognition.reduce_event(s,frame(2,needs={"muedigkeit":.9},status="aborted",
                                       target=[1,0],messages=[["observer","Hallo"]]))
        self.assertFalse(s["sleep"])
        self.assertEqual(s["attempts"],0)
        self.assertEqual(s["confidence"],.5)
        self.assertIsNone(s["goal"])
