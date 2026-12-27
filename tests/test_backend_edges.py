import json
import tempfile
import threading
import unittest
import uuid
from pathlib import Path

from agent import executive, geometry, navgrid, perception, policy
from agent.foundation_protocol import Mailbox, atomic_json, command


class BackendEdges(unittest.TestCase):
    def test_cancelled_job_does_not_execute_or_break_next_job(self):
        scheduler = executive.Scheduler()
        gate, started = threading.Event(), threading.Event()
        scheduler.submit(1, lambda: (started.set(), gate.wait(3)))
        try:
            self.assertTrue(started.wait(2))
            calls = []
            task = scheduler.submit(1, calls.append, "cancelled")
            self.assertTrue(task.cancel())
            after = scheduler.submit(1, calls.append, "next")
            gate.set()
            after.result(timeout=2)
            self.assertEqual(calls, ["next"])
        finally:
            gate.set()
            scheduler.close()

    def test_closed_scheduler_rejects_unserviceable_work(self):
        scheduler = executive.Scheduler()
        scheduler.close()
        with self.assertRaises(RuntimeError):
            scheduler.submit(1, lambda: None)

    def test_no_empty_bins_from_scanning(self):
        eyes = perception.Eyes([], geometry.ColliderIndex([]))
        for x in range(0, 600, 12):
            self.assertEqual(eyes.scan((x, 0, 0), {}), ({}, []))
        self.assertEqual(len(eyes.bins), 0)

    def test_nearest_uses_actual_position_and_euclidean_distance(self):
        walk = bytearray(81)
        walk[7*9+7] = walk[4*9+8] = 1
        grid = navgrid.NavGrid(0, 0, 1, 9, 9, walk)
        self.assertEqual(grid.nearest(4.5, 4.5, 4), (8.5, 4.5))
        self.assertEqual(grid.nearest(4.99, 4.5, 3.52), (8.5, 4.5))
        self.assertIsNone(grid.nearest(4.5, 4.5, 3.9))

    def test_bad_policy_sections_rejected_before_live(self):
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp) / "policy.json"
            for invalid in ({"chat_gate": None}, {"dedupe": "no"}, {"preset": [1]},
                            {"dedupe": {"enabled": "false"}}):
                with self.subTest(invalid=invalid), self.assertRaises(ValueError):
                    path.write_text(json.dumps(invalid))
                    policy.load_policy(path)

    def test_deep_invalid_input_cannot_swallow_stop(self):
        with tempfile.TemporaryDirectory() as tmp:
            box = Mailbox(tmp, str(uuid.uuid4()))
            (box.commands / "000000000001.json").write_text("[" * 10000 + "]" * 10000)
            stop = command(box.session, 2, "stop")
            atomic_json(box.commands / "000000000002.json", stop)
            self.assertEqual(box.poll(), [stop])
            self.assertFalse(json.loads((box.acks / "000000000001.json").read_text())["accepted"])
