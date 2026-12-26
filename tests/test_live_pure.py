"""Tests für den Echtzeit-Kern: Playback, Tick-Fälligkeit, ChatGate."""
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent import act as A          # noqa: E402
from agent import geometry as G     # noqa: E402
from agent import livecore as L     # noqa: E402
from agent import mind as M         # noqa: E402
from agent import worlddata as W    # noqa: E402


class PlaybackTests(unittest.TestCase):
    def setUp(self):
        self.w = W.World()
        cols = W.all_colliders(self.w)
        spot = (W.SPAWN[0], W.SPAWN[1])
        for (ix, iy) in self.w.reachable_cells():
            if G.raycast(ix + 0.5, iy + 0.5, 0.0, cols, 10.0) > 3.0:
                spot = (ix + 0.5, iy + 0.5)
                break
        self.s = A.CharState(spot[0], spot[1], 0.0)
        self.pb = L.Playback(self.s, self.w)

    def test_playback_interpolates(self):
        y0 = self.s.y
        res = self.pb.start({"aktion": "gehen", "richtung_grad": 0, "dauer_s": 2.0}, now=100.0)
        self.assertAlmostEqual(res["moved_m"], 2.4, places=3)
        self.assertTrue(self.pb.busy)
        x, y, yaw = self.pb.display(100.0)
        self.assertAlmostEqual(y, y0, places=6)
        x, y, yaw = self.pb.display(101.0)          # Hälfte
        self.assertAlmostEqual(y, y0 + 1.2, places=5)
        x, y, yaw = self.pb.display(102.0)          # Ende
        self.assertAlmostEqual(y, y0 + 2.4, places=5)
        self.assertTrue(self.pb.done(102.0))
        self.assertFalse(self.pb.done(101.9))
        x, y, _ = self.pb.display(110.0)            # danach Endzustand
        self.assertAlmostEqual(y, y0 + 2.4, places=5)
        self.assertAlmostEqual(self.s.y, y0 + 2.4, places=5)   # state ist bereits am Ziel

    def test_playback_done_at_end_for_instant_actions(self):
        res = self.pb.start({"aktion": "warten", "dauer_s": 1.0}, now=50.0)
        self.assertFalse(self.pb.busy)
        self.assertTrue(self.pb.done(50.0))
        self.assertEqual(self.pb.display(50.0), (self.s.x, self.s.y, self.s.yaw))

    def test_playback_turn_interpolates_yaw(self):
        self.pb.start({"aktion": "drehen", "richtung_grad": 90, "dauer_s": 1.0}, now=200.0)
        self.assertAlmostEqual(self.pb.display(200.5)[2], 45.0, places=4)
        self.assertAlmostEqual(self.pb.display(201.0)[2], 90.0, places=4)
        # über die 180°-Grenze: 170 → +30 → −160, kurzer Weg
        s2 = A.CharState(0.0, 0.0, 170.0)
        pb2 = L.Playback(s2, W.World())
        pb2.start({"aktion": "drehen", "richtung_grad": 30, "dauer_s": 1.0}, now=10.0)
        self.assertAlmostEqual(pb2.display(10.5)[2], -175.0, places=4)
        self.assertAlmostEqual(pb2.display(11.0)[2], -160.0, places=4)

    def test_playback_shift_on_pause(self):
        y0 = self.s.y
        self.pb.start({"aktion": "gehen", "richtung_grad": 0, "dauer_s": 2.0}, now=100.0)
        self.pb.shift(5.0)                           # 5 s Pause mitten im Laufen
        x, y, _ = self.pb.display(103.0)            # noch vor dem verschobenen Start → 0 %
        self.assertAlmostEqual(y, y0, places=6)
        self.assertFalse(self.pb.done(106.0))
        x, y, _ = self.pb.display(106.0)            # Hälfte der Aktion
        self.assertAlmostEqual(y, y0 + 1.2, places=5)
        self.assertTrue(self.pb.done(107.0))


class TickDueTests(unittest.TestCase):
    def test_tick_due_rules(self):
        base = dict(playback_done=True, inflight=False, last_tick_start=100.0, min_tick_s=1.0, paused=False)
        self.assertTrue(L.tick_due(101.0, **base))                                    # min_tick_s vorbei
        self.assertFalse(L.tick_due(100.5, **base))                                   # 0.5 s < 1.0 s
        self.assertTrue(L.tick_due(100.5, forced=True, **base))                       # forced (Chat) überspringt die Wartezeit
        self.assertFalse(L.tick_due(100.5, **dict(base, paused=True, forced=True)))   # pause schlägt forced
        self.assertFalse(L.tick_due(105.0, **dict(base, paused=True)))
        self.assertFalse(L.tick_due(105.0, **dict(base, playback_done=False)))
        self.assertFalse(L.tick_due(105.0, **dict(base, inflight=True)))
        self.assertTrue(L.tick_due(0.0, playback_done=True, inflight=False, last_tick_start=-1e18,
                                   min_tick_s=1.0, paused=False))                     # erster Tick sofort


class ChatGateTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm_chat_")
        self.mind = M.MindStore(os.path.join(self.tmp, "mind"))
        self.gate = L.ChatGate()

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_chat_gate_flow(self):
        self.gate.receive(["Hallo, wie geht es dir?"], self.mind, tick=3)
        self.assertEqual(self.gate.pending, ["Hallo, wie geht es dir?"])
        self.assertTrue(self.gate.force)
        lines = self.gate.state_lines()
        self.assertEqual(lines, ["Beobachter sagt: „Hallo, wie geht es dir?“"])   # keine Aufgabe, kein Zwang
        self.assertEqual(self.mind.chat[-1]["von"], "beobachter")
        # Phase 2D: Chat ist vom Gedächtnis entkoppelt (rohes Gespräch nur in chat.jsonl)
        self.assertEqual([m for m in self.mind.memory if m["art"] == "gespraech"], [])
        ok = self.gate.answer_with("Mir geht es gut, danke!", tick=4, mind=self.mind)
        self.assertTrue(ok)
        self.assertEqual(self.gate.pending, [])
        self.assertFalse(self.gate.force)
        self.assertEqual(self.gate.state_lines(), [])
        self.assertEqual(self.mind.chat[-1], {"t": self.mind.chat[-1]["t"], "von": "wesen", "text": "Mir geht es gut, danke!"})
        self.assertEqual([m for m in self.mind.memory if m["art"] == "gespraech"], [])

    def test_chat_gate_silence_drops_pending_after_two_empty_ticks(self):
        self.gate.receive(["Bist du da?"], self.mind, tick=1)
        self.assertFalse(self.gate.answer_with("", tick=2, mind=self.mind))
        self.assertEqual(self.gate.pending, ["Bist du da?"])
        self.assertTrue(self.gate.force)
        self.assertFalse(self.gate.answer_with("   ", tick=3, mind=self.mind))
        self.assertEqual(self.gate.pending, [])                     # Schweigen blockiert nicht dauerhaft
        self.assertFalse(self.gate.force)
        self.assertEqual([e["action"] for e in self.gate.drain_events()], ["no_answer", "no_answer"])
        self.gate.receive(["Bist du da?"], self.mind, tick=4)
        self.assertTrue(self.gate.answer_with("Ja!", tick=5, mind=self.mind))

    def test_chat_gate_allows_greeting_and_repeat(self):
        self.gate.receive(["wie gefällt dir Creek Village?"], self.mind, tick=5)
        self.assertTrue(self.gate.answer_with("Hallo, wie geht es dir?", tick=6, mind=self.mind))   # Gruß erlaubt
        ev = self.gate.drain_events()[-1]
        self.assertEqual((ev["action"], ev["kind"]), ("published", "greeting"))
        self.assertEqual(self.gate.pending, [])
        line = "Sehr schön — der Bach und die alten Häuser gefallen mir."
        self.gate.receive(["und was noch?"], self.mind, tick=8)
        self.assertTrue(self.gate.answer_with(line, tick=9, mind=self.mind))
        self.gate.receive(["hallo?"], self.mind, tick=10)
        self.assertTrue(self.gate.answer_with(line, tick=11, mind=self.mind))       # Wiederholung erlaubt
        ev = self.gate.drain_events()[-1]
        self.assertEqual((ev["action"], ev["kind"]), ("published", "exact_repeat"))

    def test_observer_only_when_in_view(self):
        from agent import live as LIVE
        s = A.CharState(0.0, 0.0, 0.0)
        front = {"x": 0.0, "y": 2.0, "yaw": 0.0}
        behind = {"x": 0.0, "y": -2.0, "yaw": 0.0}
        far = {"x": 0.0, "y": 40.0, "yaw": 0.0}
        side_far = {"x": 3.0, "y": 0.0, "yaw": 0.0}
        self.assertTrue(LIVE.observer_visible(s, front))
        self.assertFalse(LIVE.observer_visible(s, behind))
        self.assertFalse(LIVE.observer_visible(s, far))
        self.assertFalse(LIVE.observer_visible(s, side_far))
        self.assertTrue(LIVE.observer_visible(s, {"x": 1.0, "y": 1.0, "yaw": 0.0}))   # 45° links, 1.4 m
        t = LIVE.observer_line(s, front)
        self.assertIn("2.0 m vor dir", t)
        self.assertNotIn("zu_beobachter", t)

    def test_chat_gate_multiple_messages_have_separate_turns(self):
        self.gate.receive(["eins", "zwei", "drei", "vier"], self.mind, tick=1)
        lines = self.gate.state_lines()
        self.assertEqual(len([l for l in lines if l.startswith("Beobachter sagt:")]), 1)
        self.assertTrue(lines[0].startswith("Beobachter sagt: „eins"))
        # Each reply acknowledges only the visible message.
        self.assertTrue(self.gate.answer_with("Antwort", tick=2, mind=self.mind))
        self.assertEqual(self.gate.pending, ["zwei", "drei", "vier"])
        for text in ("zwei", "drei", "vier"):
            self.assertTrue(self.gate.force)
            self.assertEqual(self.gate.state_lines(), [f"Beobachter sagt: „{text}“"])
            self.gate.answer_with("Antwort", tick=3, mind=self.mind)
        self.assertEqual(self.gate.pending, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
