import json
from pathlib import Path
import sys
import tempfile
from threading import Event
import unittest

from agent import cognition, decision, executive, geometry, journal, perception, planning


def frame(tick, **kw):
    event = dict(type="step", tick=tick,dt=3,pose=[0,0,0],action="warten",source="lab",
                 needs={"muedigkeit":.2},seen={},missing=[],messages=[],new=False)
    event.update(kw)
    return event


class LifeTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.path = str(Path(folder.name)/"test.db")
        self.bridge = dict(uuid="a", name="Brücke",x=0,y=4,r=.5)

    def test_occlusion_and_absence(self):
        free = geometry.ColliderIndex([])
        wall = geometry.ColliderIndex([("box",-1,1,1,2)])
        eyes = perception.Eyes([self.bridge],free)
        self.assertFalse(eyes.scan((0,0,180),{})[0])
        self.assertFalse(perception.Eyes([self.bridge],wall).scan((0,0,0),{})[0])
        seen,_ = eyes.scan((0,0,0),{})
        self.assertIn("a",seen)
        self.assertFalse(perception.Eyes([],wall).scan((0,0,0),seen)[1])
        self.assertFalse(perception.Eyes([],free).scan((0,0,180),seen)[1])
        self.assertEqual(perception.Eyes([],free).scan((0,0,0),seen)[1],["a"])

    def test_investigation(self):
        brain = decision.Mind(self.path,"world")
        self.addCleanup(brain.call,"close")
        brain.call("sense",event=frame(1,seen={"a":dict(self.bridge,confidence=.8)}))
        q = brain.call("sense",event=frame(2,missing=["a"]))["question"]
        self.assertEqual(q["key"],"a")
        move,check = planning.next_action(q,[0,3,0],None,None,None)
        self.assertEqual(check["kind"],"inspect")
        self.assertEqual(move["aktion"],"warten")
        self.assertIsNone(brain.call("sense",event=frame(3,check=check,missing=["a"]))["question"])
        self.assertEqual(brain.log.state["questions"][0]["status"],"confirmed_absent")

    def test_change_types_and_evidence(self):
        s = cognition.initial()
        cognition.reduce_event(s,frame(1,seen={"a":dict(self.bridge,confidence=.7)}))
        item = dict(self.bridge,x=1,rotation=[1,0,0,0],parent_uuid="b",r=.8,confidence=.8)
        cognition.reduce_event(s,frame(2,seen={"a":item},messages=[["1","Da ist ein See"]],
                                       needs={"muedigkeit":.95}))
        self.assertEqual({v for _,v in s["changes"]},{"moved","rotated","resized","reparented"})
        self.assertFalse(s["beliefs"][0]["verified"])
        self.assertFalse(s["dreams"][0]["verified"])
        self.assertEqual(len(s["objects"]),1)

    def test_replay_duplicate_and_isolation(self):
        a = journal.Journal(self.path,"world","alice")
        b = journal.Journal(self.path,"world","bob")
        self.addCleanup(a.db.close)
        self.addCleanup(b.db.close)
        for t in range(1,110):
            a.append(frame(t,status="arrived",target=[0,1]))
        self.assertFalse(a.append(frame(109)))
        self.assertEqual(a.replay(),a.state)
        self.assertEqual(a.replay(50)["events"],50)
        self.assertEqual(b.replay()["events"],0)
        self.assertEqual(sum("Ankunft" in line for line in a.biography()),109)
        self.assertEqual(a.db.execute("SELECT count(*) FROM snapshots").fetchone()[0],1)
        self.assertEqual(a.offline(10**10),43200)
        self.assertEqual(sum("Ankunft" in line for line in a.biography()),109)

    def test_subprocess(self):
        remote = decision.Remote(sys.executable,self.path,"world")
        self.addCleanup(remote.call,"close")
        self.assertEqual(remote.call("sense",event=frame(1))["events"],1)
        self.assertEqual(remote.call("inspect")["events"],1)

    def test_prediction_error(self):
        s = cognition.initial()
        args = (dict(neugier=.7,muedigkeit=.2,ruhe=.3),(3,0,3))
        before = cognition.forecast(s,*args)["explore"]
        cognition.reduce_event(s,frame(1,status="aborted",target=[3,0]))
        self.assertLess(cognition.forecast(s,*args)["explore"],before)
        self.assertLess(s["confidence"],.5)
        self.assertGreater(cognition.forecast(s,args[0],(-3,0,3))["explore"],
                           cognition.forecast(s,*args)["explore"])

    def test_priority(self):
        work = executive.Scheduler()
        block,started = Event(),Event()
        result = []
        work.submit(1,lambda: (started.set(),block.wait(2)))
        self.assertTrue(started.wait(1))
        work.submit(1,result.append,"reflection")
        work.submit(100,result.append,"chat")
        expired = work.submit(10,result.append,"late",ttl=-1)
        block.set()
        work.close()
        self.assertEqual(result,["chat","reflection"])
        self.assertIsInstance(expired.exception(),TimeoutError)

    def test_frontier_beyond_local_search(self):
        from agent import navgrid, worlddata as W, autonomy
        nav = navgrid.NavGrid(-20,-20,.5,80,80,bytearray([1]*6400))
        visited = {(x,y) for x in range(-9,10) for y in range(-9,10)}
        args = (nav,.25,.25,visited,W.cell_of,set())
        self.assertIsNone(autonomy.pick_goal(*args))
        goal = autonomy.frontier(*args)
        self.assertIsNotNone(goal)
        self.assertNotIn(W.cell_of(*goal[:2]),visited)
        self.assertLessEqual(goal[2],17)

    def test_expired_decision_skips_model(self):
        from queue import Queue
        from agent import live
        q = Queue()
        live._decide_worker(None,None,None,q,deadline=1)
        self.assertEqual(q.get_nowait(),{"expired":True})

    def test_legacy_and_resume(self):
        original = Path(self.path).parent/"self.json"
        original.write_text('{"name":"old"}')
        store = decision.Mind(self.path,"world")
        store.call("sense",event=frame(1,status="arrived",target=[1,2]))
        store.call("close")
        store = decision.Mind(self.path,"world")
        self.addCleanup(store.call,"close")
        self.assertEqual(store.call("completed"),[[1,2]])
        self.assertEqual(store.call("restore")["last_tick"],1)
        self.assertEqual(store.log.db.execute("SELECT data FROM legacy").fetchone()[0],original.read_bytes())
