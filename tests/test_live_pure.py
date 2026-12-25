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
        self.assertEqual(lines[0], "Beobachter sagt: „Hallo, wie geht es dir?“")
        self.assertTrue(any("AUFGABE JETZT" in l for l in lines))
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

    def test_chat_gate_no_sagen_keeps_pending(self):
        self.gate.receive(["Bist du da?"], self.mind, tick=1)
        self.assertFalse(self.gate.answer_with("", tick=2, mind=self.mind))
        self.assertFalse(self.gate.answer_with("   ", tick=2, mind=self.mind))
        self.assertEqual(self.gate.pending, ["Bist du da?"])
        self.assertTrue(self.gate.force)
        self.assertTrue(self.gate.answer_with("Ja!", tick=3, mind=self.mind))
        self.assertEqual(self.gate.pending, [])

    def test_chat_gate_rejects_generic_and_repeat(self):
        self.gate.receive(["wie gefällt dir Creek Village?"], self.mind, tick=5)
        self.assertFalse(self.gate.answer_with("Hallo, wie geht es dir?", tick=6, mind=self.mind))   # Floskel
        self.assertEqual(self.gate.pending, ["wie gefällt dir Creek Village?"])
        self.assertIn("KONKRET", " ".join(self.gate.state_lines()))
        self.assertTrue(self.gate.answer_with("Sehr schön — der Bach und die alten Häuser gefallen mir.", tick=7, mind=self.mind))
        self.gate.receive(["und was noch?"], self.mind, tick=8)
        self.assertFalse(self.gate.answer_with("sehr schön - der bach und die alten häuser gefallen mir.", tick=9, mind=self.mind))  # Wiederholung
        self.assertTrue(self.gate.answer_with("Die Brücke und das Wasserrad mag ich am liebsten.", tick=10, mind=self.mind))
        # nach 3 Fehlversuchen wird auch eine Floskel angenommen (nie ewig hängen bleiben)
        self.gate.receive(["hallo?"], self.mind, tick=11)
        for _ in range(3):
            self.assertFalse(self.gate.answer_with("Hallo!", tick=12, mind=self.mind))
        self.assertTrue(self.gate.answer_with("Hallo!", tick=13, mind=self.mind))

    def test_chat_gate_multiple_messages_capped_in_state(self):
        self.gate.receive(["eins", "zwei", "drei", "vier"], self.mind, tick=1)
        lines = self.gate.state_lines()
        self.assertEqual(len([l for l in lines if l.startswith("Beobachter sagt:")]), 3)
        self.assertTrue(lines[0].startswith("Beobachter sagt: „eins"))
        # eine Antwort beantwortet den Block
        self.assertTrue(self.gate.answer_with("Antwort", tick=2, mind=self.mind))
        self.assertEqual(self.gate.pending, [])


if __name__ == "__main__":
    unittest.main(verbosity=2)
