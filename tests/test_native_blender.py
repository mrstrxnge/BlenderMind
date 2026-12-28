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
        proc = subprocess.run([BLENDER, '-b', '--factory-startup', '-Y', '-t', '2',
                               '--python-exit-code', '1', '-P', str(Path(ROOT)/script), '--', *args],
                              cwd=self.root, capture_output=True, text=True, timeout=150)
        self.assertEqual(proc.returncode, 0, proc.stdout[-1800:]+proc.stderr[-800:])
        return proc.stdout

    def exercise(self, script, duration):
        fake = self.root / 'input.json'
        fake.write_text(json.dumps(dict(actions=[dict(aktion="gehen", dauer_s=duration)])))
        text = self.run_script(script, '--map', self.source, '--root', self.root/'state',
                               '--fake-brain', fake, '--test-ticks', '1')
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
        self.assertIn('NATIVE_OK', self.exercise(res/'agent/native.py', .4))
        run, = self.root.glob('state/test/*/*/meta.json')
        self.assertTrue(json.loads(run.read_text())['gestoppt'])
        frame = (run.parent/'current.png').read_bytes()
        self.assertEqual(frame[:8], b'\x89PNG\r\n\x1a\n')
        self.assertAlmostEqual(json.loads((run.parent.parent/'mind/world.json').read_text())['y'], .48)
        self.assertEqual(list(self.root.rglob('*.blend')), [self.source])

    def test_in_place_edit_and_version(self):
        self.assertIn('ROUNDTRIP_OK', self.exercise('tests/native_roundtrip.py', 2))

    def test_observer_actor_isolation(self):
        self.assertIn("ACTOR_OK", self.exercise("tests/native_actor_fixture.py", 1))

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
