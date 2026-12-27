import time
import unittest
from unittest.mock import Mock

from agent import pino as P
from agent.navgrid import NavGrid
from agent.worlddata import cell_of


class TimeTests(unittest.TestCase):
    def test_wait_walk_and_pause(self):
        needs = P.Needs(dict(muedigkeit=.5, ruhe=.5))
        P.advance(needs, 0, 3, 'warten', 0, 3)
        self.assertAlmostEqual(needs.v['ruhe'], .47)
        self.assertAlmostEqual(needs.v['muedigkeit'], .47)
        P.advance(needs, 3, 5, 'geh_zu', 3, 5)
        self.assertAlmostEqual(needs.v['ruhe'], .4736)
        self.assertAlmostEqual(needs.v['muedigkeit'], .4732)
        before = needs.v.copy()
        P.advance(needs, 15, 15, 'geh_zu', 13, 15)
        self.assertEqual(needs.v, before)

    def test_cross_boundary_and_cap(self):
        n = P.Needs()
        P.advance(n, 0, 10, 'warten', 6, 8)
        self.assertAlmostEqual(n.v['muedigkeit'], .25 - .02 + 3*.0007)


class GoalTests(unittest.TestCase):
    def setUp(self):
        from agent import autonomy
        self.auto = autonomy
        self.grid = NavGrid(-10, -10, .5, 40, 40, bytearray([1]*1600))

    def test_local(self):
        def pick(visited=(), excluded=()):
            return self.auto.pick_goal(self.grid, .25, .25, visited, cell_of, excluded)
        first = pick()
        self.assertEqual(first, (-3.75, .25, 4))
        self.assertEqual(pick(), first)
        other = pick({(-4, 0)})
        self.assertNotEqual(cell_of(*other[:2]), (-4, 0))
        self.assertEqual(pick(excluded={(-4, 0)}), other)
        self.grid.path = Mock(return_value=None)
        self.assertIsNone(pick())
        self.assertEqual(self.grid.path.call_count, 12)

    def test_wall(self):
        for j in range(40):
            self.grid.walk[j*40+19] = 0
        visited = {(x, y) for x in range(10) for y in range(-10, 10)}
        self.assertIsNone(self.auto.pick_goal(self.grid, .25, .25, visited, cell_of, set()))

    def test_choices(self):
        choose = self.auto.choose
        v = dict(neugier=.80, muedigkeit=.30, ruhe=.20)
        goal = (0, 0, 4)
        self.assertEqual(choose(v, goal, 0), 'explore')
        self.assertIsNone(choose(v, None, 0))
        self.assertEqual(choose(dict(v, ruhe=.90), goal, 0), 'rest')
        self.assertEqual(choose(dict(v, ruhe=.45), None, 0), 'rest')
        self.assertEqual(choose(dict(v, ruhe=.72), goal, 0), 'rest')
        self.assertEqual(choose(dict(v, ruhe=.90), goal, 3), 'explore')


class PilotTests(unittest.TestCase):
    def setUp(self):
        from agent.autonomy import Pilot
        self.p = Pilot()
        self.p.goal = (-3.75, .25)

    def record(self, tick, **result):
        return self.p.record("autopilot", result, tick, cell_of, 0)

    def test_abort_cooldown(self):
        self.assertEqual(self.record(19, blocked=True)["auto_result"], "retry")
        result = self.record(20, stuck=True)
        self.assertEqual(result["auto_result"], "aborted")
        self.assertEqual(result["auto_goal_xy"], (-3.75, .25))
        self.assertIsNone(self.p.goal)
        grid = NavGrid(-10, -10, .5, 40, 40, bytearray([1]*1600))
        state, world = Mock(x=.25, y=.25), Mock(visited_cells=set())
        self.assertNotEqual(self.p.candidate(grid, state, world, cell_of, 29)[0], -3.75)
        self.assertEqual(self.p.candidate(grid, state, world, cell_of, 30)[0], -3.75)

    def test_progress_arrival_and_limit(self):
        self.record(1, collided=True)
        self.assertEqual(self.record(2, moved_m=.05)["auto_result"], "moving")
        self.assertEqual(self.record(3, blocked=True)["auto_result"], "retry")
        self.assertEqual(self.record(4, arrived=True, collided=True)["auto_result"], "arrived")
        self.assertIn((-4, 0), self.p.completed)
        self.p.goal = (2, 4)
        for t in range(5, 11):
            status = self.record(t, moved_m=.1)["auto_result"]
        self.assertEqual(status, "aborted")
        self.assertIsNone(self.p.goal)

    def test_continue_and_interrupt(self):
        self.assertEqual(self.p.select({}, self.fail, 0)["_ziel"], self.p.goal)
        self.p.record("kommando", {}, 1, cell_of, 0)
        self.assertIsNone(self.p.goal)
        self.record(2)
        self.assertEqual((self.p.repeats, self.p.still), (1, 1))
        self.p.record("queue", {}, 3, cell_of, 0)
        self.assertEqual((self.p.repeats, self.p.still), (0, 0))


class EvidenceTests(unittest.TestCase):
    def test_evidence_and_learning(self):
        from tempfile import TemporaryDirectory
        from agent import kommando, mind, contextmem
        with TemporaryDirectory() as path:
            m = mind.MindStore(path)
            self.assertEqual(kommando.parse_command("Wo warst du?")["typ"], "wo_warst")
            m.add_memory("erkenntnis", "Angekommen bei x=99.", 0)
            m.record_exploration("moving", 1, 1, 2)
            self.assertEqual(m.whereabouts(), "Keine bestätigte Ankunft gespeichert.")
            for i in range(2, 5):
                m.record_exploration("arrived", i, i, 0)
            m.record_exploration("aborted", 5, 8, 0)
            m.record_exploration("aborted", 6, 8, 0)
            cm = contextmem.ContextMemory(m)
            cm.consolidate(10000)
            cm.apply_llm_consolidation({"veraltet": [1]}, 10000, [2])
            self.assertEqual(len(list(m.confirmed_exploration())), 5)
            self.assertEqual(m.whereabouts(), "Angekommen bei x=4.00, y=0.00. Angekommen bei x=3.00, y=0.00.")
            m.merge_reflection({}, 7)
            self.assertEqual(m.explore_bonus, .01)
            m = mind.MindStore(path)
            m.merge_reflection({}, 8)
            self.assertEqual(m.explore_bonus, .01)
            for i in range(25):
                m.record_exploration("aborted", i+9, 0, 0)
            m.merge_reflection({}, 40)
            self.assertEqual(m.explore_bonus, -.10)

    def test_intent(self):
        from agent import brain
        for kind in ("rest", "explore"):
            self.assertEqual(brain.validate_action({"intent": kind}), ({"intent": kind}, []))
        for obj in ({"intent": "explore", "_ziel": [1, 2]}, {"intent": "fly"}, {"intent": []}):
            a, warnings = brain.validate_action(obj)
            self.assertTrue(warnings)
            self.assertEqual((a["aktion"], a["dauer_s"]), ("warten", 1))
            self.assertNotIn("_ziel", a)

    def test_parents_local_to_map(self):
        import json
        from tempfile import TemporaryDirectory
        from pathlib import Path
        from agent.worlddata import load_objects
        with TemporaryDirectory() as path:
            f = Path(path) / "objekte.json"
            cup = dict(id=1, name="Becher", parent_id=0)
            f.write_text(json.dumps([cup, dict(id=0, name="Tisch")]))
            self.assertEqual(load_objects(f)[0]["parent_id"], 0)
            f.write_text(json.dumps([cup, dict(name="alt")]))
            self.assertEqual([o["parent_id"] for o in load_objects(f)], [None, None])

    def test_visual_turn_and_pause(self):
        from agent.livecore import Playback
        from agent.act import CharState
        state = CharState(1, 1, 90)
        p = Playback(state, None)
        p.active, p.end_t, p.duration = True, 2, 2
        p.segs = [(0, 1, 0, 0, 0, 0, 1, 0), (1, 2, 0, 1, 0, 1, 1, 90)]
        self.assertAlmostEqual(p.lookahead(.55)[2], 45)
        for t in (0, .55, 1.99, 2):
            self.assertEqual(p.lookahead(t)[:2], p.display(t)[:2])
        self.assertEqual(p.lookahead(1.999), p.display(1.999))
        p.shift(10)
        self.assertAlmostEqual(p.lookahead(10.55)[2], 45)
        self.assertEqual(p.lookahead(12), (1, 1, 90))
        self.assertEqual(state, CharState(1, 1, 90))
        self.assertEqual(p.end_t, 12)


class LoopTests(unittest.TestCase):
    """Echte Hauptschleife mit virtueller Uhr, ohne GPU und Netzwerk."""
    def simulate(self, ticks, inputs=None, actions=None, flags=(), controls=None, delay_memory=False):
        import json
        import tempfile
        from pathlib import Path
        from types import SimpleNamespace
        from unittest.mock import patch
        from agent import live

        class Clock:
            strftime = staticmethod(time.strftime)
            now = 100.0

            def sleep(self, dt):
                self.now += max(.1, dt)
                if self.now > 300:
                    raise RuntimeError("Schleife hängt")

            def time(self):
                return self.now

        class Inline:
            def __init__(self):
                self.pending = []

            def submit(self, priority, fn, *args):
                if delay_memory and fn in (live._reflect_worker, live._memory_worker):
                    self.pending.append((fn, args))
                    return
                fn(*args)
                for worker, arguments in self.pending:
                    worker(*arguments)
                self.pending.clear()

            def close(self):
                pass

        clock = Clock()
        messages = iter(inputs or [])
        control = iter(controls or [])
        with tempfile.TemporaryDirectory() as root:
            d = Path(root)
            (d / "self.json").write_text(json.dumps({"beduerfnisse": {"neugier": 1.0}}))
            fake = d / "fake.json"
            fake.write_text(json.dumps({"actions": actions or [{"aktion": "warten"}]}))
            with (patch.object(live, 'S'), patch.object(live, 'time', clock),
                  patch.object(live.executive, "Scheduler", Inline),
                  patch.object(live.O, 'render_pov', lambda path: Path(path).touch()),
                  patch.object(live.M.MindStore, 'read_chat_in', lambda m: next(messages, [])),
                  patch.object(live, 'read_control', lambda path: next(control, None))):
                code = live.main(["--fake-brain", str(fake), "--mind-dir", root, "--run-dir", root,
                                  "--test-ticks", str(ticks), "--min-tick-s", "0", *flags])
            self.assertEqual(code, 0, (d / "meta.json").read_text())
            self.chat = (d / "chat.jsonl").read_text() if (d / "chat.jsonl").exists() else ""
            return [json.loads(line) for line in (d / "log.jsonl").read_text().splitlines()]

    def test_reflection_and_handoff_share_sources(self):
        from unittest.mock import patch
        from agent.live import FakeBrain
        with (patch.object(FakeBrain, "reflect", return_value={}) as reflection,
              patch.object(FakeBrain, "memory_update", return_value={}) as handoff):
            self.simulate(4, [[], [], ["warte 5 Sekunden"]])
        for call in (reflection, handoff):
            prompt = call.call_args.args[0]
            self.assertIn("Tick 1 (eigene Entscheidung)", prompt)
            self.assertIn("Tick 2 (externer Auftrag)", prompt)
            self.assertIn("Tick 4 (Autopilot)", prompt)
            self.assertNotIn("Langeweile", prompt)

    def test_pilot_keeps_initiator_until_arrival(self):
        from agent.autonomy import Pilot
        from agent.decisionaudit import experience_label, live_trace
        pilot = Pilot()
        pilot.goal = (1, 1)
        pilot.record("modell", {"moved_m": 1}, 1, cell_of, 0, model_goal=True)
        result = {"arrived": True}
        row = dict(quelle="autopilot", action={"aktion": "geh_zu"}, result=result,
                   **pilot.record("autopilot", result, 2, cell_of, 0))
        step = live_trace(row, None, continuing=True)
        self.assertEqual((step["owner"], step["initiator"]), ("local", "model"))
        self.assertIn("eigener Erkundungsabsicht", experience_label({"decision": step}))
        self.assertFalse(pilot.model_goal)
        forced = live_trace(row, None, forced_rest=True)
        self.assertIn("erzwungene Ruhe", experience_label({"decision": forced}))

    def test_new_steps_survive_delayed_summary(self):
        from unittest.mock import patch
        from agent.live import FakeBrain
        with (patch.object(FakeBrain, "reflect", return_value={}) as reflection,
              patch.object(FakeBrain, "memory_update", return_value={}) as handoff):
            self.simulate(3, flags=["--no-autopilot", "--reflect-every", "2",
                                    "--handoff-every", "2"], delay_memory=True)
        for calls in (reflection, handoff):
            self.assertEqual(calls.call_count, 2)
            self.assertIn("Tick 2 (", calls.call_args_list[0].args[0])
            self.assertNotIn("Tick 2 (", calls.call_args.args[0])
            self.assertIn("Tick 3 (", calls.call_args.args[0])

    def test_limit_then_model(self):
        rows = self.simulate(28)
        self.assertEqual([r["tick"] for r in rows if r["quelle"] == "modell"], [1, 27])
        self.assertEqual(rows[27]["quelle"], "autopilot")

    def test_interrupt_stale_auto(self):
        # Loop 1 requests the model. Loop 2 queues autonomous movement.
        # Loop 3 receives the command before playback.start.
        rows = self.simulate(4, [[], [], ["warte 5 Sekunden"]])
        self.assertEqual([r["quelle"] for r in rows], ["modell", "kommando", "kommando", "autopilot"])
        self.assertGreaterEqual(rows[3]["t"] - rows[1]["t"], 4.9)
        self.assertIn("Fertig gewartet", self.chat)

    def test_stop_and_pause(self):
        rows = self.simulate(2, [[], [], ["stop"]], controls=[None, None, "pause"] + [None]*99 + ["resume"])
        self.assertIn("Gestoppt", self.chat)
        self.assertGreaterEqual(rows[1]["t"] - rows[0]["t"], 10)
        self.assertLess(abs(rows[1]["beduerfnisse"]["muedigkeit"] - .25), .01)

    def test_words_interrupt_current_activity(self):
        rows = self.simulate(2, [[], [], ["Wieso?"]],
                             [dict(aktion="warten", motiv="Bach suchen", sagen="Hier glitzert es.",
                                   denken="Gedanken bleiben privat"),
                              dict(aktion="warten", sagen="Wegen der Sonne.")])
        context = rows[1]["state_text"]
        self.assertIn("Vorherige Absicht: Bach suchen", context)
        self.assertIn("Eben selbst gesagt: Hier glitzert es.", context)
        self.assertNotIn("Gedanken bleiben privat", context)
        self.assertTrue(context.endswith("Wahrgenommene Worte: „Wieso?“"))
        self.assertNotIn("Beobachter", context)
        self.assertNotIn("statement:observer", context)

    def test_followup_during_inference_keeps_both_turns(self):
        result = self.simulate(2, [["Was bedrückt dich?"], ["Wie ändern wir das?"]],
                               [dict(aktion="warten", sagen="Der Verkehr."),
                                dict(aktion="warten", sagen="Zusammen weggehen.")])
        self.assertEqual([e["action"]["sagen"] for e in result], ["Der Verkehr.", "Zusammen weggehen."])
        self.assertTrue(all(e["chat_antwort"] for e in result))
        self.assertNotEqual(result[0]["message_id"], result[1]["message_id"])
        self.assertIn("Der Verkehr.", result[1]["state_text"])
        self.assertTrue(result[1]["state_text"].endswith("Wie ändern wir das?“"))

    def test_no_autopilot_and_chat_first(self):
        rows = self.simulate(3, [["warte 5 Sekunden", "Was siehst du?"]],
                             [{"aktion": "warten", "sagen": "Ich sehe eine Brücke."}])
        self.assertTrue(rows[0]["chat_antwort"])
        self.assertEqual(rows[1]["quelle"], "kommando")
        self.assertEqual([r["quelle"] for r in self.simulate(3, flags=["--no-autopilot"])], ["modell"]*3)

    def test_intents_with_and_without_target(self):
        from unittest.mock import patch
        rows = self.simulate(2, actions=[{"intent": "explore"}], flags=["--intents"])
        self.assertEqual(rows[0]["action"]["aktion"], "geh_zu")
        with patch("agent.autonomy.pick_goal", return_value=None):
            rows = self.simulate(2, actions=[{"intent": "explore"}], flags=["--intents", "--no-autopilot"])
        self.assertTrue(rows[0]["warnings"])
        self.assertEqual(rows[0]["action"]["dauer_s"], 1)
        self.assertGreaterEqual(rows[1]["t"] - rows[0]["t"], 1)

    def test_detour_and_next_map(self):
        from unittest.mock import patch
        from agent import worlddata as W
        from agent.act import CharState

        # Same spawn, two maps. First map forces a detour to the chosen west goal.
        start = CharState()
        x, y = start.x, start.y
        wall = (x-2.2, y-1, x-1.8, y+1)
        with patch.multiple(W, BOUNDS=(x-10.25, x+9.75, y-10.25, y+9.75),
                            BLOCKERS=[wall], _HEIGHTMAP=None, _NAV=None):
            rows = self.simulate(3)
            self.assertEqual(rows[1]["auto_result"], "moving")
            self.assertEqual(rows[2]["auto_result"], "arrived")
            self.assertEqual(rows[1]["auto_goal_xy"], rows[2]["auto_goal_xy"])
            self.assertFalse(any(row["result"]["collided"] for row in rows))
            self.assertGreater(max(abs(py-y) for _, py, _ in rows[1]["result"]["path"]), 1)
        with patch.multiple(W, BOUNDS=(x-10.25, x+9.75, y-10.25, y+9.75),
                            BLOCKERS=[], _HEIGHTMAP=None, _NAV=None):
            self.assertEqual(self.simulate(2)[1]["auto_result"], "arrived")
