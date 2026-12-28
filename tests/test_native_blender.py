"""Native CLI acceptance. Never opens a project asset or production profile."""
import hashlib
import json
from pathlib import Path
import subprocess
import tempfile
import unittest
from tests.test_foundation_blender import BLENDER, ROOT


@unittest.skipUnless(BLENDER, 'Requires Blender')
class NativeTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.source = self.root / 'input.blend'
        self.run_script('tests/native_fixture.py', self.source)
        self.digest = hashlib.sha256(self.source.read_bytes()).digest()

    def run_script(self, script, *args):
        # Force a writable-cache interpreter for the packaged entry even
        # when the outer test runner or Blender defaults to disabling it.
        setup = ["--python-expr", "import sys; sys.dont_write_bytecode=True"]
        if Path(script).name == "native.py":
            setup = ["--python-expr", "import sys; sys.dont_write_bytecode=False; sys.pycache_prefix=None"]
        proc = subprocess.run([BLENDER, '-b', '--factory-startup', '-Y', '-t', '2',
                               '--python-exit-code', '1', *setup, '-P', str(Path(ROOT)/script), '--', *args],
                              cwd=self.root, capture_output=True, text=True, timeout=150)
        self.assertEqual(proc.returncode, 0, proc.stdout[-1800:]+proc.stderr[-800:])
        return proc.stdout

    def exercise(self, script, duration):
        fake = self.root / 'input.json'
        fake.write_text(json.dumps(dict(actions=[dict(aktion="gehen", dauer_s=duration)])))
        text = self.run_script(script, '--map', self.source, '--root', self.root/'state',
                               '--fake-brain', fake, '--test-ticks', '1',
                               '--app-version', 'v1.0 (Build 1) · 0123456789ab-dirty · TEST')
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).digest(), self.digest)
        for pattern in ('*.usdz','*.glb','*.gltf','world.blend','live.blend'):
            self.assertFalse(list(self.root.rglob(pattern)))
        return text

    def test_live_entry(self):
        # Exercise the real packaging file selection, without an app build, world or model.
        script = (Path(ROOT)/"packaging/build_app.sh").read_text()
        stage = script[script.index('mkdir -p "$RES/agent"'):script.index('if [[ "$TEST_PROFILE" == 1 ]]; then')]
        res = self.root/"Resources"
        subprocess.run(["/bin/bash", "-ec", stage], env=dict(ROOT=str(ROOT), RES=str(res)), check=True)
        for name in ("world","assets","agent/foundation.py","agent/blend_source.py"):
            self.assertFalse((res/name).exists())
        def inventory():
            return {str(p.relative_to(res)): hashlib.sha256(p.read_bytes()).digest() if p.is_file() else None
                    for p in res.rglob("*")}
        before = inventory()
        # A standalone diagnostic bypasses native.py and imports the package first.
        probe = self.root / "probe.py"
        probe.write_text("import sys\nsys.path.insert(0,sys.argv[-1])\nfrom agent import native_map\n"
                         "assert sys.dont_write_bytecode\nprint(native_map.__file__)\n")
        self.assertIn(str(res/"agent/native_map.py"), self.run_script(probe, res))
        self.assertEqual(inventory(), before)
        self.assertIn('NATIVE_OK', self.exercise(res/'agent/native.py', .4))
        after = inventory()
        self.assertEqual(set(after), set(before))
        self.assertEqual(after, before)
        run, = self.root.glob('state/test/*/*/meta.json')
        self.assertTrue(json.loads(run.read_text())['gestoppt'])
        frame = (run.parent/'current.png').read_bytes()
        self.assertEqual(frame[:8], b'\x89PNG\r\n\x1a\n')
        self.assertAlmostEqual(json.loads((run.parent.parent/'mind/world.json').read_text())['y'], .48)
        self.assertEqual(list(self.root.rglob('*.blend')), [self.source])

    def test_movable_live(self):
        source = self.root/"objects.blend"
        self.assertIn("ITEMS_OK",self.run_script("tests/native_items_fixture.py", source))
        before = hashlib.sha256(source.read_bytes()).digest()
        fake = self.root/"actions.json"
        fake.write_text(json.dumps(dict(actions=[
            dict(aktion="interagieren"),dict(aktion="gehen",dauer_s=.4),
            dict(aktion="interagieren"),dict(aktion="warten")])))
        text = self.run_script("agent/native.py","--map",source,"--root",self.root/"state",
                               "--fake-brain",fake,"--no-autopilot","--test-ticks","4")
        self.assertIn("NATIVE_OK", text)
        log, = self.root.glob("state/test/*/*/log.jsonl")
        rows = [json.loads(line) for line in log.read_text().splitlines()]
        self.assertEqual([row["result"].get("effect") for row in rows],["up",None,"down",None])
        self.assertIn("mit mir",rows[1]["state_text"])
        self.assertIn("vor mir",rows[3]["state_text"])
        for key in ("Renamed","blendermind_movable","item_state","observer_debug"):
            self.assertNotIn(key,"".join(r["state_text"] for r in rows))
        world = json.loads((log.parent.parent/"mind/world.json").read_text())
        memories = (log.parent.parent/"mind/memory.jsonl").read_text().splitlines()
        refs = [m for m in map(json.loads,memories) if any(
            r.get("kind")=="interaction" for r in m.get("evidence_refs",[]))]
        self.assertEqual([(m["epistemic_status"],m["tick"]) for m in refs],[("confirmed",1),("confirmed",3)])
        # Read the four actual PNGs with Blender, using its built-in image API.
        self.assertIn("PIXELS_OK", self.run_script("tests/native_item_pixels.py",log.parent/"frames"))
        props = world["native_items"]
        self.assertIsNone(props["held"])
        self.assertAlmostEqual(next(iter(props["locations"].values()))[1],1.38,places=3)
        # Restart from the saved drop, then once more while holding the prop.
        fake.write_text(json.dumps(dict(actions=[dict(aktion="interagieren")])))
        for holding in (True,False):
            self.run_script("agent/native.py","--map",source,"--root",self.root/"state",
                            "--fake-brain",fake,"--no-autopilot","--test-ticks","1")
            snapshot = json.loads((log.parent.parent/"mind/world.json").read_text())
            self.assertEqual(bool(snapshot["native_items"]["held"]),holding)
            self.assertAlmostEqual(snapshot["y"],.48,places=3)
        self.assertEqual(hashlib.sha256(source.read_bytes()).digest(),before)

    def test_unmarked_native_attempt(self):
        fake = self.root/"actions.json"
        fake.write_text(json.dumps(dict(actions=[dict(aktion="interagieren")])))
        self.run_script("agent/native.py","--map",self.source,"--root",self.root/"state",
                        "--fake-brain",fake,"--test-ticks","1")
        log, = self.root.glob("state/test/*/*/log.jsonl")
        self.assertEqual(json.loads(log.read_text())["result"]["effect"],"none")
        memory = log.parent.parent/"mind/memory.jsonl"
        if memory.exists():
            self.assertNotIn('"interaction"',memory.read_text())
        self.assertNotIn("native_items",json.loads((memory.parent/"world.json").read_text()))
        self.assertEqual(hashlib.sha256(self.source.read_bytes()).digest(),self.digest)

    def test_in_place_edit_and_version(self):
        self.assertIn('ROUNDTRIP_OK', self.exercise('tests/native_roundtrip.py', 2))

    def test_observer_actor_isolation(self):
        self.assertIn("ACTOR_OK", self.exercise("tests/native_actor_fixture.py", 1))

    def test_dense_terrain_live(self):
        self.source = self.root/'dense.blend'
        setup = self.run_script("tests/native_dense_fixture.py", self.source)
        print(next(line for line in setup.splitlines() if line.startswith("DENSE_COUNTS")))
        self.digest = hashlib.sha256(self.source.read_bytes()).digest()
        import time
        import sys
        start = time.monotonic()
        text = self.exercise("agent/native.py", .4)
        self.assertIn("NATIVE_OK", text)
        print(next(line for line in text.splitlines() if line.startswith("NATIVE_OK")))
        # Run this test alone for a fresh high water mark, including fixture creation.
        if sys.platform in ("linux", "darwin"):
            import resource
            peak = resource.getrusage(resource.RUSAGE_CHILDREN).ru_maxrss
            print("DENSE_LIVE_SECONDS", round(time.monotonic()-start, 3),
                  "CHILDREN_MAX_RSS_MIB", round(peak/(1024**2 if sys.platform == "darwin" else 1024), 1))
        run, = self.root.glob("state/test/*/*/meta.json")
        state = json.loads((run.parent.parent/"mind/world.json").read_text())
        self.assertAlmostEqual(state["y"], .48)
        self.assertEqual((run.parent/"current.png").read_bytes()[:8], b"\x89PNG\r\n\x1a\n")
        self.assertNotIn("DenseFloor", (run.parent/"city.json").read_text())

    def test_scaled_terrain_live(self):
        self.source = self.root/'terrain.blend'
        output = self.run_script("tests/native_terrain_fixture.py", self.source)
        self.assertIn("TERRAIN_OK", output)
        print(next(line for line in output.splitlines() if line.startswith("TERRAIN_METRICS")))
        self.digest = hashlib.sha256(self.source.read_bytes()).digest()
        text = self.exercise("agent/native.py", .4)
        self.assertIn("NATIVE_OK", text)
        print(next(line for line in text.splitlines() if line.startswith("NATIVE_OK")))
        saved, = self.root.glob("state/test/*/mind/world.json")
        state = json.loads(saved.read_text())
        self.assertAlmostEqual(state["unit_scale"], .01)
        self.assertAlmostEqual(state["y"], -9.52)
        self.assertAlmostEqual(state["floor_m"], -59.952, places=3)

    def test_linked_assets_and_version(self):
        self.assertIn("RESOURCES_OK", self.run_script("tests/native_resources_fixture.py", self.root))
