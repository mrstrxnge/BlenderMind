"""Synthetic HTTP worker checks without a model, Blender or user data."""
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import threading
import time
import unittest

from agent.native_link import atomic, read

ROOT = Path(__file__).resolve().parents[1]


class NativeBridgeTests(unittest.TestCase):
    def test_late_result_during_build_transition(self):
        self.late("gehen")

    def test_late_interaction_cannot_reach_scene(self):
        self.late("interagieren")

    def late(self, action_name):
        received = threading.Event()
        release = threading.Event()
        bodies = []

        class Mock(BaseHTTPRequestHandler):
            def log_message(self, *args):
                pass

            def reply(self, body):
                self.send_response(200)
                self.end_headers()
                self.wfile.write(json.dumps(body).encode())

            def do_GET(self):
                self.reply({"status": "ok"})

            def do_POST(self):
                bodies.append(self.rfile.read(int(self.headers["Content-Length"])))
                received.set()
                release.wait(10)
                action = json.dumps(dict(aktion=action_name, dauer_s=1, sagen="stale"))
                self.reply({"choices": [{"message": {"content": action}, "finish_reason": "stop"}]})

        with tempfile.TemporaryDirectory() as temp, ThreadingHTTPServer(("127.0.0.1",0), Mock) as http:
            threading.Thread(target=http.serve_forever, daemon=True).start()
            root = Path(temp)
            run, mind = root/"run", root/"mind"
            atomic(root/'city.json', dict(native_version=1, revision='rev', name='Blender',
                   bounds=[-5,5,-5,5], spawn=[0,0,0], ground_z=0, blockers=[]))
            worker = subprocess.Popen([sys.executable, "-I", "-B", ROOT/"agent/live.py",
                "--native-parent", str(os.getpid()), "--native-revision", "rev",
                "--mind-dir", mind, "--run-dir", run, "--server", f"http://127.0.0.1:{http.server_port}"],
                env=dict(os.environ, BM_WORLD_DIR=temp, no_proxy="127.0.0.1"))
            try:
                end = time.monotonic()+8
                while not (run/"request.json").exists():
                    self.assertIsNone(worker.poll())
                    self.assertLess(time.monotonic(),end)
                    time.sleep(.02)
                request = read(run/"request.json")
                (run/"pov.png").write_bytes(b"synthetic mock")
                atomic(run/'ready.json',dict(request=dict(request,revision='old'),hits=[]))
                self.assertFalse(received.wait(.15))
                atomic(run/'ready.json',dict(request=request,hits=[]))
                self.assertTrue(received.wait(5))
                (run/"CONTROL").write_text("edit")
                end = time.monotonic()+4
                while not (mind/"world.json").is_file():
                    self.assertLess(time.monotonic(),end)
                    time.sleep(.01)
                release.set()
                self.assertEqual(worker.wait(timeout=8),0)
                self.assertEqual((run/"log.jsonl").read_text(),"")
                self.assertEqual(read(mind/"world.json")["y"],0)
                self.assertEqual(read(run/"meta.json")["ticks_dieser_lauf"],0)
                self.assertEqual(read(run/"live.json")["dialogue"],[])
                self.assertFalse((run/"interaction.json").exists())
                self.assertTrue(bodies)
                self.assertNotIn(b"observer_debug", b"".join(bodies))
                self.assertIn("observer_debug", read(run/"live.json"))
                for base in (mind,run):
                    for path in base.glob("*.json*"):
                        if path.name != "live.json":
                            self.assertNotIn(b"observer_debug", path.read_bytes())
            finally:
                release.set()
                if worker.poll() is None:
                    worker.terminate()
                    worker.wait(timeout=5)
                http.shutdown()
