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
    def simulate(self, ticks, inputs=None, actions=None, flags=(), controls=None, delay_memory=False, server=None, profile=None,
                 run_dir=None):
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
        from contextlib import nullcontext
        with (nullcontext(profile) if profile else tempfile.TemporaryDirectory()) as root:
            d = Path(root)
            run = Path(run_dir or root)
            if not (d / "self.json").exists():
                (d / "self.json").write_text(json.dumps({"beduerfnisse": {"neugier": 1.0}}))
            fake = d / "fake.json"
            fake.write_text(json.dumps({"actions": actions or [{"aktion": "warten"}]}))
            with (patch.object(live, 'S'), patch.object(live, 'time', clock),
                  patch.object(live.executive, "Scheduler", Inline),
                  patch.object(live.O, 'render_pov', lambda path: Path(path).touch()),
                  patch.object(live.M.MindStore, 'read_chat_in', lambda m: next(messages, [])),
                  patch.object(live, 'read_control', lambda path: next(control, None))):
                backend = ["--server", server] if server else ["--fake-brain", str(fake)]
                code = live.main([*backend, "--mind-dir", root, "--run-dir", str(run),
                                  "--test-ticks", str(ticks), "--min-tick-s", "0", *flags])
            self.assertEqual(code, 0, (run / "meta.json").read_text())
            self.chat = (d / "chat.jsonl").read_text() if (d / "chat.jsonl").exists() else ""
            return [json.loads(line) for line in (run / "log.jsonl").read_text().splitlines()]

    def test_live_tool_endurance(self):
        """Four 100-tick virtual sessions, then isolated world/profile probes."""
        import json
        import random
        import re
        import tempfile
        import gc
        import tracemalloc
        from statistics import median, quantiles
        from collections import Counter
        from pathlib import Path
        from unittest.mock import patch
        from agent import brain, decision, live, paths
        from agent.journal import Journal

        commands = ("orte", "untersuche 1", "untersuche 1:1", "notizen archiv",
                    "notizen @1", "erfahrungen", "route 999999", "route ?", "position", None)
        calls = Counter()
        times = []
        results = {}
        windows = [0, 0]
        reflection_sizes = []
        build = live.build_reflection_input

        def reflect_input(mind, tick, boredom, steps):
            reflection_sizes.append(len(steps))
            return build(mind, tick, boredom, steps)

        def reflect(*args, **kwargs):
            if not probe and batch == 2:
                raise RuntimeError("synthetic reflection outage")
            return {}

        original = live.P.rut_score

        def measure(actions, positions):
            windows[0] = max(windows[0], len(actions))
            windows[1] = max(windows[1], len(positions))
            return original(actions, positions)

        def post(client, path, payload, timeout=None):
            text = payload["messages"][1]["content"][0]["text"]
            tick = int(re.search(r"Tick (\d+) · Position", text)[1])
            calls[client.request_id] += 1
            if "werkzeug" in str(payload["response_format"]):
                times.append(time.perf_counter())
                cmd = commands[(tick - 1) % len(commands)]
                if cmd:
                    return reply({"werkzeug": cmd})
            if text.startswith("Werkzeugdaten"):
                results[tick] = json.loads(text.splitlines()[0].split(": ", 1)[1])
            if tick % 100 == 49:
                return reply({"werkzeug": "position"})  # rejected second lookup
            if probe:
                return reply({"aktion": "warten"})
            return reply(dict(aktion="drehen" if tick % 11 == 0 else "gehen",
                              richtung_grad=rng.randrange(-175, 176), dauer_s=.35,
                              notiz=f"Probe {tick}" if tick % 2 else ""))

        def reply(obj):
            return {"choices": [{"message": {"content": json.dumps(obj)}}]}

        def controls():
            yield from [None]*3 + ["pause"] + [None]*5 + ["resume"]
            while len(times) < 100:
                yield None
            yield None  # Apply the 100th result, then interrupt its animation.
            yield "stop"

        def session(profile, count, **kwargs):
            return self.simulate(count, profile=str(profile), server="http://local.invalid",
                                 flags=["--no-autopilot"], **kwargs)

        with (tempfile.TemporaryDirectory() as root, tempfile.TemporaryDirectory() as other,
              patch.multiple(live.W, NAME="Testyard", SPAWN=(0, 0, 0), BOUNDS=(-12, 12, -12, 12),
                             BLOCKERS=(), _HEIGHTMAP=None, _WORLD_DIR=root, OBJECTS_READY=True,
                             OBJECTS=[dict(name="Pfosten", x=0, y=2, r=.1, h=1)]),
              patch.object(live.P, "rut_score", measure),
              patch.object(live, "build_reflection_input", reflect_input),
              patch.object(live, "health_ok", lambda *args: True),
              patch.object(brain.Brain, "_post", post),
              patch.object(brain.Brain, "reflect", reflect),
              patch.object(brain.Brain, "memory_update", lambda *args, **kw: {}),
              patch.object(decision, "NOTE_LIMIT", 80)):
            d = Path(root)
            probe = False
            saved = dict(x=0., y=0., yaw=0., tick=0)
            (d / "world.json").write_text(json.dumps(saved))
            evidence = set()
            tools = Counter()
            max_size = 0
            for batch, seed in enumerate((17, 29, 17, 29), 1):
                rng = random.Random(seed)
                times.clear()
                run = d / f"run{batch}"
                rows = session(d, 101, controls=controls(), run_dir=run)
                self.assertEqual(len(rows), 100)
                durations = [(b-a)*1000 for a, b in zip(times, times[1:])]
                for line in (run / "diagnostics.jsonl").read_text().splitlines():
                    event = json.loads(line)
                    if event["event"] == "tool":
                        tools[event["request_id"]] += 1
                        max_size = max(max_size, event["result_chars"])
                self.assertIn('"pause"', (run / "live_log.jsonl").read_text())
                self.assertIn('"resume"', (run / "live_log.jsonl").read_text())
                self.assertEqual(rows[0]["x"], round(saved["x"], 3))
                self.assertEqual(rows[0]["y"], round(saved["y"], 3))
                self.assertEqual(sum(bool(r["llm_fehler"]) for r in rows), 1)
                self.assertEqual(rows[48]["action"]["aktion"], "warten")
                log = Journal.reader(d / "life.sqlite", "Testyard")
                try:
                    self.assertEqual(log.replay(), log.replay(use_snapshots=False))
                    events = [json.loads(r[0]) for r in log.db.execute(
                        "SELECT payload FROM events WHERE stream=? AND tick>? ORDER BY tick",
                        (log.key, saved["tick"]))]
                    self.assertEqual(len(events), 100)
                    # The last walk is stopped before completion on each shutdown.
                    before = (saved["x"], saved["y"])
                    for event in events[:-1]:
                        after = tuple(event["pose"][:2])
                        if event["action"] == "gehen" and before != after:
                            evidence.add(frozenset((before, after)))
                        before = after
                    graph = paths.Trail(json.loads(log.db.execute("SELECT payload FROM live_paths").fetchone()[0]))
                    self.assertLessEqual(len(graph.nodes), paths.LIMIT)
                    self.assertLessEqual(len(graph.edges), 2 * paths.LIMIT)
                    self.assertTrue(all(frozenset((graph.nodes[a], graph.nodes[b])) in evidence
                                        for a, b in graph.edges))
                    notes = log.db.execute("SELECT tick,note FROM live_notes ORDER BY tick").fetchall()
                    self.assertEqual(notes, [(t, f"Probe {t}") for t in range(1, batch*100, 2)
                                             if t % 100 != 49][:80])
                finally:
                    log.db.close()
                saved = json.loads((d / "world.json").read_text())
                self.assertEqual(saved["tick"], batch * 100)
                self.assertNotEqual([saved["x"], saved["y"]], events[-1]["pose"][:2])
                if tracemalloc.is_tracing():
                    gc.collect()
                print("LIVE_LOAD", batch, dict(median_ms=round(median(durations), 2),
                      p95_ms=round(quantiles(durations, n=20)[18], 2), nodes=len(graph.nodes),
                      edges=len(graph.edges), notes=len(notes), db_bytes=(d / "life.sqlite").stat().st_size,
                      traced_bytes=tracemalloc.get_traced_memory() if tracemalloc.is_tracing() else None))
            self.assertEqual(len(graph.nodes), paths.LIMIT)
            self.assertEqual(windows, [4, 6])
            self.assertEqual(max(reflection_sizes), 16)
            self.assertEqual(len(calls), 400)
            self.assertEqual(Counter(calls.values()), {1: 40, 2: 360})
            self.assertEqual(results[5]["notiz"], "Probe 1")
            self.assertIn("fehler", results[105])
            self.assertIn("Archiv voll", results[204]["hinweis"])
            self.assertTrue(all("fehler" in results[t] for t in range(3, 400, 10)))
            self.assertTrue(all("fehler" in results[t] for t in range(7, 400, 10)))
            self.assertTrue(all("fehler" in results[t] for t in range(8, 400, 10)))
            self.assertTrue(all(len(r["fassungen"]) <= 5 for r in results.values() if "fassungen" in r))
            self.assertTrue(all(r["name"] == "Pfosten" for r in results.values() if "name" in r))
            self.assertEqual(Counter(tools.values()), {1: 360})
            self.assertLess(max_size, 2000)
            self.assertTrue(any("name" in r for r in results.values()))
            self.assertTrue(any(r.get("erlebnisse") for r in results.values()))
            for tick, data in results.items():
                for hit in data.get("erlebnisse", []):
                    self.assertLess(hit["tick"], tick)
                    self.assertEqual(hit["beleg"], "cell_entered")
            print("LIVE_BUDGET", sum(calls.values()), sum(tools.values()), max_size)
            probe = True
            for profile, name in ((other, "Testyard"), (root, "Second")):
                results.clear()
                with patch.object(live.W, "NAME", name):
                    session(profile, 6)
                observed = list(results.values())
                self.assertEqual(observed[0]["wegpunkte"], [])
                self.assertEqual(observed[3]["fassungen"], [])
                self.assertEqual(observed[5]["erlebnisse"], [])

    def test_stop_before_playback_completion(self):
        import sqlite3
        import tempfile
        from pathlib import Path
        with tempfile.TemporaryDirectory() as root:
            self.simulate(1, actions=[dict(aktion="gehen", dauer_s=2)],
                          flags=["--no-autopilot"], profile=root)
            db = sqlite3.connect(Path(root) / "life.sqlite")
            try:
                self.assertEqual(db.execute("SELECT COUNT(*) FROM live_paths").fetchone(), (0,))
            finally:
                db.close()

    def test_stop_paused_and_resumed_pose_survives_restart(self):
        import json
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from agent import act, live as runtime

        writes = []
        atomic = runtime.write_atomic

        def checkpoint(path, data):
            if Path(path).name == "world.json" and data["tick"] == 1:
                writes.append(data["x"])
            atomic(path, data)

        def straight(state, world, action):
            if action["aktion"] == "gehen":
                state.x += 2
                return dict(moved_m=2., collided=False, message="fixture")
            return original(state, world, action)

        original = act.apply_action
        # Playback starts on loop 2 and pauses on loop 6 (0.1 s each).
        for resume, expected in [(False, .4), (True, .6)]:
            with self.subTest(resume=resume), tempfile.TemporaryDirectory() as root:
                d = Path(root)
                controls = [None] * 5 + ["pause"] + [None] * 35
                if resume:
                    controls += ["resume", None]
                controls.append("stop")
                writes.clear()
                with (patch.object(act, "apply_action", straight),
                      patch.object(runtime, "write_atomic", checkpoint)):
                    rows = self.simulate(2, actions=[dict(aktion="gehen", dauer_s=2)],
                                         controls=controls, flags=["--no-autopilot"], profile=root)
                self.assertEqual(len(rows), 1)
                saved = json.loads((d / "world.json").read_text())
                live = json.loads((d / "live.json").read_text())
                final = json.loads((d / "meta.json").read_text())["final"]
                self.assertAlmostEqual(saved["x"] - rows[0]["x"], expected, places=3)
                self.assertGreaterEqual(len(writes), 3)
                self.assertAlmostEqual(writes[0], rows[0]["x"], places=3)
                self.assertEqual(max(writes), saved["x"])
                self.assertEqual(live["aktion_bis"], 0)
                for key in ("x", "y", "yaw"):
                    self.assertEqual(live[key], final[key])
                    self.assertEqual(live[key], round(saved[key], 1 if key == "yaw" else 3))
                restarted = self.simulate(1, flags=["--no-autopilot"], profile=root)
                self.assertEqual(restarted[-1]["x"], live["x"])

    def test_paused_tool_response_expires_before_note_write(self):
        import json
        import sqlite3
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from agent import brain, live

        replies = iter([{"werkzeug": "position"}, {"aktion": "gehen", "notiz": "veraltet"},
                        {"aktion": "warten", "notiz": "frisch"}])

        def post(path, payload, timeout=None):
            return {"choices": [{"message": {"content": json.dumps(next(replies))}}]}

        with (tempfile.TemporaryDirectory() as root,
              patch.object(live, "health_ok", return_value=True),
              patch.object(brain.Brain, "_post", side_effect=post),
              patch.object(brain.Brain, "reflect", return_value={}),
              patch.object(brain.Brain, "memory_update", return_value={})):
            rows = self.simulate(1, controls=[None, "pause"] + [None] * 560 + ["resume"],
                                 flags=["--no-autopilot"], server="http://local.invalid", profile=root)
            self.assertEqual(rows[0]["action"]["aktion"], "warten")
            db = sqlite3.connect(Path(root) / "life.sqlite")
            try:
                self.assertEqual(db.execute("SELECT note FROM live_notes").fetchall(), [("frisch",)])
            finally:
                db.close()

    def test_report_cli_pairs_live_tool_reply(self):
        import json
        import subprocess
        import sys
        import tempfile
        from pathlib import Path
        from unittest.mock import patch
        from agent import brain, live, chatreport

        outputs = iter([{"werkzeug": "position"}, {"aktion": "warten", "sagen": "PrivatAntwort"}])

        def post(path, payload, timeout=None):
            return {"model": "Synthetic4B", "choices": [{"message": {"content": json.dumps(next(outputs))}}]}

        with (tempfile.TemporaryDirectory() as root,
              patch.object(live, "health_ok", return_value=True),
              patch.object(brain.Brain, "_post", side_effect=post),
              patch.object(brain.Brain, "reflect", return_value={}),
              patch.object(brain.Brain, "memory_update", return_value={})):
            self.simulate(1, inputs=[["PrivatFrage?"]], flags=["--no-autopilot"],
                          server="http://local.invalid", profile=root)
            cli = Path(__file__).resolve().parents[1] / "tools" / "chat_report.py"
            out = subprocess.check_output([sys.executable, str(cli), root, "--json"], text=True)
            self.assertNotIn("Privat", out)
            report = json.loads(out)
            self.assertEqual(report["tools"], {"position": 1})
            self.assertEqual(report["controls"]["stop"], 1)
            self.assertEqual(report["counts"]["paired"], 1)
            self.assertEqual(report["counts"]["budget_errors"], 0)
            self.assertEqual(report["models"]["Synthetic4B"]["response_label"], 1)
            diag = Path(root) / "diagnostics.jsonl"
            events = [json.loads(line) for line in diag.read_text().splitlines()]
            next(e for e in events if e["event"] == "published")["request_id"] = "wrong"
            events.append(next(e for e in events if e["event"] == "tool"))
            diag.write_text("".join(json.dumps(e) + "\n" for e in events))
            counts = chatreport.analyze(root)["counts"]
            self.assertEqual(counts["paired"], 0)
            self.assertGreater(counts["pairing_errors"], 0)
            self.assertEqual(counts["budget_errors"], 1)

    def test_optional_queries_in_live_loop(self):
        import json
        from unittest.mock import patch
        from agent import brain, live

        commands = iter(["orte", "route 1", "notizen", "untersuche 4:1", "erfahrungen #41 #42"])
        def scan(pose, known):
            # An independent scan for every snapshot, even on a stationary turn.
            if known is not None and not known:
                return {"stone": dict(name="Frischer Stein", x=0, y=1, source="geometry",
                                     distance=1, bearing=0, confidence=.8)}, []
            return {}, []
        results = []

        def post(path, payload, timeout=None):
            if "werkzeug" in str(payload["response_format"]):
                output = {"werkzeug": next(commands)}
            else:
                results.append(payload["messages"][1]["content"][0]["text"].splitlines()[0])
                output = {"aktion": "gehen" if len(results) == 1 else "warten",
                          "dauer_s": .5, "notiz": {1: "Vorgänger", 2: "Testzeile"}.get(len(results), "")}
            return {"choices": [{"message": {"content": json.dumps(output)}}]}

        with (patch.object(live, "health_ok", return_value=True),
              patch.object(live.W, "OBJECTS_READY", True),
              patch.object(live.perception.Eyes, "scan", side_effect=scan),
              patch.object(brain.Brain, "_post", side_effect=post),
              patch.object(brain.Brain, "reflect", return_value={}),
              patch.object(brain.Brain, "memory_update", return_value={})):
            import tempfile
            with tempfile.TemporaryDirectory() as root:
                from pathlib import Path
                events = [dict(id=i, tick=i-40, world_id=live.W.NAME, art="erlebnis", text="Test",
                               origin="world", epistemic_status="confirmed",
                               evidence_refs=[dict(kind="cell_entered", tick=i-40)]) for i in (41, 42)]
                (Path(root) / "memory.jsonl").write_text("".join(json.dumps(e) + "\n" for e in events))
                self.simulate(5, flags=["--no-autopilot"], server="http://local.invalid", profile=root)
                commands = iter(["route 1", "notizen @1", "untersuche 4:1"])
                self.simulate(3, flags=["--no-autopilot"], server="http://local.invalid", profile=root)
            commands = iter(["notizen @1"])
            self.simulate(1, flags=["--no-autopilot"], server="http://local.invalid")
        expected = ["wegpunkte", "rueckweg", "Testzeile", "Frischer Stein", "abstand_ticks",
                    "rueckweg", "Vorgänger", "Andere Sichtaufnahme", "Fassung nicht"]
        self.assertEqual(len(results), len(expected))
        for marker, line in zip(expected, results):
            self.assertIn(marker, line)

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

    def test_blocked_step_skips_only_identical_immediate_retries(self):
        from unittest.mock import patch
        for first, second, expected in [
            ("gehen 0 1", "drehen 90 1", "drehen"),
            ("gehen 90 1", "drehen 90 1", "gehen"),
            ("warten 1", "gehen 0 1", "warten"),
        ]:
            with patch("agent.act.G.circle_blocked", return_value=True):
                rows = self.simulate(2, actions=[dict(aktion="gehen", dauer_s=1, plan=[first, second])],
                                     flags=["--no-autopilot"])
            self.assertTrue(rows[0]["result"]["collided"])
            self.assertEqual(rows[0]["result"]["moved_m"], 0)
            self.assertEqual((rows[1]["quelle"], rows[1]["action"]["aktion"]), ("queue", expected))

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
