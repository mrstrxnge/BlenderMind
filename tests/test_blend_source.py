"""Direct source import, failed save and recovery with a changed Blender scene."""
import os
from pathlib import Path
import subprocess
import tempfile
import time
import unittest
import uuid

from tests.test_foundation_blender import BLENDER, ROOT
from agent.foundation_protocol import atomic_json, command, read_json


@unittest.skipUnless(BLENDER, "Requires Blender")
class DirectImport(unittest.TestCase):
    def test_reload(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = Path(tmp)
            world, run = root / "source", root / "run"
            src = world / "world.blend"
            session = str(uuid.uuid4())
            base = [BLENDER, "-b", "-Y", "-t", "2", "--python-exit-code", "1"]
            subprocess.run(base + ["-P", str(ROOT / "world/build_foundation_fixture.py"),
                                   "--", str(world)], check=True, timeout=60)
            original = src.read_bytes()
            p = subprocess.Popen(base + ["--factory-startup", "-P", str(ROOT / "agent/foundation.py"),
                "--", "--source", str(src), "--session", session, "--run-dir", str(run),
                "--world-dir", str(world), "--server", "http://127.0.0.1:1", "--resolution", "128", "96"])

            def wait(predicate):
                deadline = time.monotonic() + 120
                state = {}
                while time.monotonic() < deadline and p.poll() is None:
                    if (run/"state.json").exists():
                        state = read_json(run/"state.json")
                        if predicate(state):
                            return state
                    time.sleep(.1)
                self.fail(str(state))

            try:
                first = wait(lambda s: s.get("frame"))
                self.assertEqual(original, src.read_bytes())
                src.write_bytes(b"broken")
                bad = wait(lambda s: "fehlgeschlagen" in s.get("import_status",""))
                self.assertEqual(first["frame"], bad["frame"])
                backup = world / "edit.blend"
                backup.write_bytes(original)
                edit = "import bpy; bpy.data.objects['Blue wall'].location.x = -3; bpy.ops.wm.save_as_mainfile(filepath=" + repr(str(backup)) + ")"
                subprocess.run(base + [str(backup), "--python-expr", edit], check=True, timeout=60)
                os.replace(backup, src)
                after = wait(lambda s: s.get("frame") and s["frame"] != first["frame"])
                self.assertEqual(first["pose"], after["pose"])
                self.assertNotEqual((run/first["frame"]).read_bytes(), (run/after["frame"]).read_bytes())
                atomic_json(run/"commands/000000000001.json", command(session, 1, "stop"))
                self.assertEqual(p.wait(timeout=10), 0)
            finally:
                if p.poll() is None:
                    p.kill()
                    p.wait()
