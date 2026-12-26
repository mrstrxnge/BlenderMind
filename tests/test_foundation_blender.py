"""Integration: native-client file contract → real Blender → HTTP mock → action."""
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
import threading
import time
import unittest
import uuid

from agent.foundation_protocol import atomic_json, command, read_json
from tools.foundation_mock_model import make_server

ROOT = Path(__file__).resolve().parents[1]
BLENDER = os.environ.get("BM_BLENDER") or shutil.which("blender")
if not BLENDER and Path("/Applications/Blender.app/Contents/MacOS/Blender").is_file():
    BLENDER = "/Applications/Blender.app/Contents/MacOS/Blender"


@unittest.skipUnless(BLENDER, "Blender executable not found")
class BlenderFoundationTests(unittest.TestCase):
    def test_real_render_and_http_roundtrip(self):
        self.exercise(False)

    def test_resident_no_action_on_chat(self):
        self.exercise(True)

    def exercise(self, resident):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            world, run = root / "world", root / "session"
            session = str(uuid.uuid4())
            run.mkdir()
            build = subprocess.run([BLENDER, "-b", "--python-exit-code", "1",
                "-P", str(ROOT / "world/build_foundation_fixture.py"), "--", str(world)],
                capture_output=True, text=True, timeout=90)
            self.assertEqual(build.returncode, 0, build.stdout[-3000:] + build.stderr[-3000:])
            last_heartbeat = 0.0
            def heartbeat():
                nonlocal last_heartbeat
                if time.monotonic() - last_heartbeat < 1:
                    return
                last_heartbeat = time.monotonic()
                atomic_json(run / "host.json", dict(version=1, session=session, heartbeat=time.time()))
            heartbeat()
            with make_server() as mock, (root / "blender.log").open("w+") as log:
                thread = threading.Thread(target=mock.serve_forever, daemon=True)
                thread.start()
                p = subprocess.Popen([BLENDER, "-b", str(world / "world.blend"),
                    "-t", "2", "--python-exit-code", "1", "-P", str(ROOT / "agent/foundation.py"),
                    "--", "--session", session, "--run-dir", str(run),
                    "--world-dir", str(world), "--server", f"http://127.0.0.1:{mock.server_port}",
                    "--resolution", "160", "120", "--require-host"] + (["--resident"] if resident else []), stdout=log, stderr=subprocess.STDOUT)

                def wait(predicate, timeout=120):
                    end = time.monotonic() + timeout
                    while time.monotonic() < end:
                        heartbeat()
                        if (run / "state.json").exists():
                            state = read_json(run / "state.json")
                            if predicate(state):
                                return state
                            if state["phase"] == "failed":
                                self.fail(state["error"])
                        if p.poll() is not None:
                            break
                        time.sleep(.05)
                    log.flush()
                    log.seek(0)
                    self.fail("Foundation timed out or exited: " + log.read()[-2500:])

                def send(seq, kind, text=""):
                    atomic_json(run / "commands" / f"{seq:012d}.json",
                                command(session, seq, kind, text))

                try:
                    initial = wait(lambda s: s["phase"] == "paused")
                    self.assertEqual(initial["model"], "ready")
                    self.assertEqual(initial["session"], session)
                    self.assertTrue((run / initial["frame"]).read_bytes().startswith(b"\x89PNG"))
                    send(1, "step")
                    moved = wait(lambda s: s["frame_tick"] == 1)
                    events = [json.loads(line) for line in (run / "events.jsonl").read_text().splitlines()]
                    decision = next(e["decision"] for e in events if e["kind"] == "action_result")
                    self.assertEqual(decision["owner"], "local" if resident else "model")
                    if resident:
                        self.assertEqual(len(mock.requests), 0)
                        self.assertIn("energy", moved["resident"]["values"])
                        send(2, "chat", "Hallo Blender")
                        reply = wait(lambda s: s["last_reply"] == "Testantwort: Hallo Blender")
                        self.assertEqual(reply["pose"], moved["pose"])
                        self.assertEqual(reply["tick"], 1)
                        send(3, "camera", "Verfolgen")
                        view = wait(lambda s: s.get("view_frame"))
                        self.assertTrue((run/view["view_frame"]).exists())
                        self.assertNotEqual(view["frame"],view["view_frame"])
                        send(4, "camera", "POV")
                        send(5, "run")
                        wait(lambda s: s["tick"] >= 3)
                        send(6, "stop")
                        p.wait(timeout=60)
                        self.assertEqual(p.returncode, 0)
                        self.assertEqual(len(mock.requests), 1)
                        return
                    self.assertAlmostEqual(moved["pose"][1], .3, places=5)
                    send(2, "chat", "Hallo Blender")
                    chatted = wait(lambda s: s["frame_tick"] == 2)
                    self.assertEqual(chatted["last_reply"], "Testantwort: Hallo Blender")
                    self.assertEqual(chatted["pose"], moved["pose"])
                    # Real Blender must stop even while a third HTTP request is blocked.
                    mock.delay = 15
                    send(3, "step")
                    wait(lambda s: s["phase"] == "thinking" and len(mock.requests) == 3)
                    send(4, "stop")
                    p.wait(timeout=10)
                    self.assertEqual(p.returncode, 0)
                    self.assertEqual(read_json(run / "state.json")["phase"], "stopped")
                    self.assertEqual(len(mock.requests), 3)
                    self.assertEqual(read_json(run / "state.json")["tick"], 2)
                    events = [json.loads(line) for line in (run / "events.jsonl").read_text().splitlines()]
                    self.assertEqual(len([e for e in events if e["kind"] == "action_result"]), 2)
                    self.assertTrue(any(e["kind"] == "discarded" for e in events))
                finally:
                    if p.poll() is None:
                        p.terminate()
                        try:
                            p.wait(timeout=5)
                        except subprocess.TimeoutExpired:
                            p.kill()
                            p.wait()
                    mock.shutdown()


if __name__ == "__main__":
    unittest.main()
