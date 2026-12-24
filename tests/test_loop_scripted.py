"""Scripted-Loop-Tests: ganze Episoden ohne LLM in Blender (Log, Frames, Meta, Prädikat)."""
import json
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLENDER = os.environ.get("BM_BLENDER") or shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"


def A(aktion, richtung=0, dauer=1.0, ziel=None, text="Schritt"):
    return {"aktion": aktion, "richtung_grad": richtung, "dauer_s": dauer, "ziel": ziel,
            "denken": f"denken: {text}", "sagen": f"sagen: {text}", "notiz": text}


BALL_SCRIPT = [
    A("gehen", 11, 2.2, text="Roter Ball vor mir, ich gehe hin"),
    A("greifen", 0, 0.5, ziel="red_ball", text="Ich greife den roten Ball"),
    A("gehen", 61, 1.9, text="Zum Tisch gehen"),
    A("ablegen", 0, 0.5, ziel="table", text="Ball auf den Tisch legen"),
]


def run_loop(run_dir, task_id, script_path, extra=None):
    cmd = [BLENDER, "-b", "--python-exit-code", "1", os.path.join(ROOT, "world/world.blend"), "-P", os.path.join(ROOT, "agent/loop.py"), "--",
           "--task-id", task_id, "--scripted", script_path, "--run-dir", run_dir, "--model-label", "scripted"]
    cmd += extra or []
    return subprocess.run(cmd, capture_output=True, text=True, timeout=300)


class ScriptedLoopTests(unittest.TestCase):
    def setUp(self):
        self.run_dir = tempfile.mkdtemp(prefix="bm_ep_")
        self.script_path = os.path.join(self.run_dir, "script.json")

    def tearDown(self):
        shutil.rmtree(self.run_dir, ignore_errors=True)

    def test_scripted_ball_to_table_episode(self):
        with open(self.script_path, "w") as f:
            json.dump(BALL_SCRIPT, f)
        p = run_loop(self.run_dir, "ball_auf_tisch", self.script_path, ["--godview"])
        self.assertEqual(p.returncode, 0, (p.stdout[-1500:] + p.stderr[-1500:]))
        meta = json.load(open(os.path.join(self.run_dir, "meta.json")))
        self.assertTrue(meta["success"], meta)
        self.assertEqual(meta["ticks"], 4)
        with open(os.path.join(self.run_dir, "log.jsonl")) as f:
            lines = [json.loads(x) for x in f]
        self.assertEqual(len(lines), 4)
        self.assertEqual([l["action"]["aktion"] for l in lines], ["gehen", "greifen", "gehen", "ablegen"])
        self.assertTrue(lines[0]["result"]["moved_m"] > 2.0)
        self.assertFalse(lines[2]["result"]["collided"])
        self.assertEqual(meta["collided_ticks"], 0)
        self.assertTrue(os.path.exists(os.path.join(self.run_dir, "current.png")))
        frames = [f for f in os.listdir(os.path.join(self.run_dir, "frames")) if f.endswith(".png")]
        self.assertEqual(len(frames), 4)
        god = [f for f in os.listdir(os.path.join(self.run_dir, "frames_god")) if f.endswith(".png")]
        self.assertEqual(len(god), 4)
        self.assertTrue(os.path.exists(os.path.join(self.run_dir, "episode.mp4")))
        self.assertTrue(os.path.exists(os.path.join(self.run_dir, "god.mp4")))

    def test_scripted_episode_fails_cleanly(self):
        with open(self.script_path, "w") as f:
            json.dump([A("warten", 0, 1.0)], f)
        p = run_loop(self.run_dir, "ball_auf_tisch", self.script_path, ["--max-ticks", "2"])
        self.assertEqual(p.returncode, 0, p.stdout[-800:])
        meta = json.load(open(os.path.join(self.run_dir, "meta.json")))
        self.assertFalse(meta["success"])
        self.assertEqual(meta["ticks"], 2)
        self.assertIsNone(meta["error"])

    def test_unknown_task_fails_with_error_meta(self):
        with open(self.script_path, "w") as f:
            json.dump([A("warten")], f)
        p = run_loop(self.run_dir, "gibt_es_nicht", self.script_path)
        self.assertNotEqual(p.returncode, 0)
        self.assertTrue(os.path.exists(os.path.join(self.run_dir, "meta.json")))


if __name__ == "__main__":
    unittest.main(verbosity=2)
