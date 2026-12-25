"""Pure foundation contract tests: no model weights, Blender or macOS needed."""
import json
from pathlib import Path
import tempfile
import threading
import time
import unittest
import uuid

from agent.foundation import Controller
from agent.foundation_model import LocalModel, validate_proposal
from agent.foundation_protocol import Mailbox, atomic_json, command, read_json
from tools.foundation_mock_model import make_server


def wait_for(predicate, timeout=5):
    deadline = time.monotonic() + timeout
    while time.monotonic() < deadline:
        value = predicate()
        if value:
            return value
        time.sleep(.025)
    raise AssertionError("Timed out waiting for condition")


class Scene:
    name = "test"

    def __init__(self):
        self.x = 0

    def pose(self):
        return [self.x, 0, 0]

    def render(self, path):
        path.write_bytes(b"\x89PNG\r\n\x1a\n" + b"test")

    def apply(self, proposal):
        if proposal["action"] == "walk":
            self.x += 1
        return {"moved_m": float(proposal["action"] == "walk"), "collided": False}


class FoundationTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.session = str(uuid.uuid4())
        self.ipc = Mailbox(self.root, self.session)
        self.seq = 0

    def send(self, kind, text="", session=None):
        self.seq += 1
        atomic_json(self.ipc.commands / f"{self.seq:012d}.json",
                    command(session or self.session, self.seq, kind, text))
        return self.seq

    def state(self):
        try:
            return read_json(self.root / "state.json")
        except FileNotFoundError:
            return {}

    def ack(self, seq):
        path = self.ipc.acks / f"{seq:012d}.json"
        return wait_for(lambda: read_json(path) if path.exists() else None)

    def start(self, delay=0):
        mock = make_server(delay=delay)
        thread = threading.Thread(target=mock.serve_forever, daemon=True)
        thread.start()
        self.addCleanup(mock.server_close)
        self.addCleanup(mock.shutdown)
        scene = Scene()
        runtime = Controller(self.ipc, scene, LocalModel(f"http://127.0.0.1:{mock.server_port}"))
        worker = threading.Thread(target=runtime.run, daemon=True)
        worker.start()

        def cleanup():
            if worker.is_alive():
                self.send("stop")
                worker.join(3)
        self.addCleanup(cleanup)
        wait_for(lambda: self.state().get("phase") == "paused")
        return mock, worker, scene

    def test_protocol_rejects_bad_session_and_reused_directory(self):
        self.send("run", session=str(uuid.uuid4()))
        self.send("step")
        self.assertEqual([x["kind"] for x in self.ipc.poll()], ["step"])
        self.assertFalse(self.ack(1)["accepted"])
        self.assertEqual(self.ipc.poll(), [])
        with self.assertRaises(FileExistsError):
            Mailbox(self.root, self.session)

    def test_http_step_chat_and_stop(self):
        mock, worker, scene = self.start()
        seq = self.send("step")
        self.assertTrue(self.ack(seq)["accepted"])
        wait_for(lambda: self.state().get("frame_tick") == 1)
        self.assertEqual(scene.pose(), [1, 0, 0])
        seq = self.send("chat", "Hallo")
        self.assertTrue(self.ack(seq)["accepted"])
        wait_for(lambda: self.state().get("frame_tick") == 2)
        self.assertEqual(self.state()["last_reply"], "Testantwort: Hallo")
        self.assertEqual(mock.requests[-1][1], "Hallo")
        self.send("stop")
        worker.join(3)
        self.assertFalse(worker.is_alive())
        self.assertEqual(self.state()["phase"], "stopped")
        events = [json.loads(line) for line in (self.root / "events.jsonl").read_text().splitlines()]
        self.assertEqual([e["event_id"] for e in events], list(range(1, len(events)+1)))
        results = [e for e in events if e["kind"] == "action_result"]
        self.assertEqual([e["tick"] for e in results], [1, 2])
        self.assertEqual(results[0]["input_frame"], "frames/frame_000000.png")

    def test_pause_discards_inflight_model_action(self):
        mock, worker, scene = self.start(delay=.4)
        self.send("run")
        wait_for(lambda: mock.requests)
        seq = self.send("pause")
        self.assertTrue(self.ack(seq)["accepted"])
        wait_for(lambda: self.state().get("active_request") is None)
        self.assertEqual(self.state()["tick"], 0)
        self.assertEqual(scene.x, 0)
        self.send("stop")
        worker.join(3)

    def test_stop_does_not_wait_for_model(self):
        mock, worker, scene = self.start(delay=2)
        self.send("step")
        wait_for(lambda: mock.requests)
        self.send("stop")
        worker.join(.8)
        self.assertFalse(worker.is_alive())
        self.assertEqual(self.state()["tick"], 0)

    def test_host_lease_stops_orphan_without_model(self):
        class Model:
            def health(self):
                raise AssertionError("Should never start")
        runtime = Controller(self.ipc, Scene(), Model(), require_host=True)
        runtime.run()
        self.assertEqual(self.state()["phase"], "stopped")
        self.assertIn("host_disconnected", (self.root / "events.jsonl").read_text())

    def test_chat_supersedes_automatic_proposal(self):
        mock, worker, scene = self.start(delay=.25)
        self.send("run")
        wait_for(lambda: mock.requests)
        seq = self.send("chat", "Hallo")
        self.assertTrue(self.ack(seq)["accepted"])
        wait_for(lambda: self.state().get("last_reply") == "Testantwort: Hallo")
        self.send("stop")
        worker.join(3)
        events = [json.loads(line) for line in (self.root / "events.jsonl").read_text().splitlines()]
        self.assertTrue(any(e["kind"] == "discarded" for e in events))
        first = next(e for e in events if e["kind"] == "action_result")
        self.assertEqual(first["sequence"], seq)
        self.assertEqual(first["before"], first["after"])

    def test_model_error_does_not_move_and_can_retry(self):
        class Model:
            n = 0
            def health(self):
                return None
            def decide(self, frame, last_result, chat):
                self.n += 1
                if self.n == 1:
                    return dict(action="teleport", direction_deg=0, duration_s=1, reply="")
                return dict(action="walk", direction_deg=0, duration_s=.25, reply="")
        scene = Scene()
        runtime = Controller(self.ipc, scene, Model())
        worker = threading.Thread(target=runtime.run, daemon=True)
        worker.start()
        try:
            wait_for(lambda: self.state().get("phase") == "paused")
            self.send("step")
            wait_for(lambda: self.state().get("phase") == "error")
            self.assertEqual(self.state()["tick"], 0)
            self.assertEqual(scene.x, 0)
            self.send("step")
            wait_for(lambda: self.state().get("frame_tick") == 1)
            self.assertEqual(scene.x, 1)
        finally:
            self.send("stop")
            worker.join(3)

    def test_proposal_validation_and_local_only(self):
        base = dict(action="walk", direction_deg=0, duration_s=1, reply="")
        for bad in (dict(base,action="teleport"), dict(base,direction_deg=float("nan")),
                    dict(base,duration_s=99), dict(base,extra=1)):
            with self.assertRaises(ValueError):
                validate_proposal(bad)
        with self.assertRaises(ValueError):
            LocalModel("https://example.com")
        self.assertEqual(validate_proposal(base), base)


if __name__ == "__main__":
    unittest.main()
