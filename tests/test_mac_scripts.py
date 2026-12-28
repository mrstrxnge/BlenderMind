"""Run shell entry points with synthetic processes and a failing compiler."""
from pathlib import Path
import os
import shutil
import subprocess
import tempfile
import unittest

ROOT = Path(__file__).resolve().parents[1]


class MacScripts(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.env = dict(os.environ, PATH=str(self.root), TMPDIR=str(self.root))
        for name in ('dirname', 'mkdir', 'rmdir', 'rm', 'mktemp', 'grep'):
            (self.root / name).symlink_to(shutil.which(name))
        for name in ('pkill', 'open', 'osascript'):
            self.stub(name, 'echo called >> "$TMPDIR/unexpected"')
        self.stub('sleep', 'exit 0')

    def stub(self, name, body):
        path = self.root / name
        path.write_text('#!/bin/bash\n' + body + '\n')
        path.chmod(0o700)

    def test_busy_host(self):
        for pattern in ('BlenderMind.app', 'llama-server', 'Blender.app/Contents/MacOS/Blender'):
            with self.subTest(pattern=pattern):
                self.stub('pgrep', '[[ "$2" == *' + pattern + '* ]] && echo "123 busy"')
                result = subprocess.run(['/bin/bash', ROOT / 'tools/acceptance_app.sh'],
                                        env=self.env, capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 1)
                self.assertIn(b'Vorbedingung', result.stdout)
                self.assertFalse((self.root / 'unexpected').exists())

    def test_native_bundle_preflight(self):
        self.stub("pgrep", "exit 1")
        app = self.root / "BlenderMind.app"
        res = app / "Contents/Resources"
        for name in ("../MacOS/BlenderMind", "Blender.app/Contents/MacOS/Blender", "llama/bin/llama-server",
                     "models/manifest.json", "agent/native.py", "agent/native_view.py",
                     "agent/native_debug.py", "agent/native_items.py", "agent/live.py", "agent/lila_model.py"):
            f = res / name
            f.parent.mkdir(parents=True, exist_ok=True)
            f.write_text("fixture")
            f.chmod(0o700)
        def check():
            return subprocess.run(["/bin/bash", ROOT / "tools/acceptance_app.sh", app],
                                  env=self.env, capture_output=True).returncode
        self.assertEqual(check(), 0)
        (res / "world").mkdir()
        self.assertEqual(check(), 1)
        self.assertFalse((self.root / "unexpected").exists())

    def test_failed_build_preserves_existing_work(self):
        (self.root / 'packaging').mkdir()
        (self.root / 'app/BlenderMind').mkdir(parents=True)
        script = self.root / 'packaging/build_app.sh'
        shutil.copyfile(ROOT / 'packaging/build_app.sh', script)
        self.stub('xcodegen', 'exit 42')
        marker = self.root / 'blendermind_build/other'
        marker.parent.mkdir()
        marker.touch()
        result = subprocess.run(['/bin/bash', script], env=self.env, capture_output=True)
        self.assertEqual(result.returncode, 42)
        self.assertTrue(marker.exists())
        self.assertFalse(list(self.root.glob('blendermind_build.*')))

    def test_concurrent_checkout_and_existing_output_are_refused(self):
        (self.root / "packaging").mkdir()
        (self.root / "app/BlenderMind").mkdir(parents=True)
        script = self.root / "packaging/build_app.sh"
        shutil.copyfile(ROOT / "packaging/build_app.sh", script)
        # Run a second build while the first owns the checkout. No compiler is invoked.
        self.stub("xcodegen", """if [[ -n "$INNER" ]]; then exit 49; fi
INNER=1 /bin/bash "$TMPDIR/packaging/build_app.sh" 35-4b
echo "$?" > "$TMPDIR/inner-status"
exit 42""")
        cmd = ["/bin/bash", script, "35-4b"]
        run = subprocess.run(cmd, env=self.env, capture_output=True, timeout=5)
        self.assertEqual(run.returncode, 42)
        self.assertEqual((self.root / "inner-status").read_text().strip(), "1")
        self.assertFalse((self.root / ".bm-build.lock").exists())
        dist = self.root / "isolated"
        env = dict(self.env, BM_DIST_DIR=str(dist))
        self.assertEqual(subprocess.run(cmd, env=env, capture_output=True).returncode, 42)
        marker = dist / "BlenderMind.app"
        marker.write_text("previous")
        self.assertEqual(subprocess.run(cmd, env=env, capture_output=True).returncode, 1)
        self.assertEqual(marker.read_text(), "previous")
        self.assertFalse((self.root / ".bm-build.lock").exists())

    def test_rebuild_propagates_blender_failure_and_quiet_success(self):
        pack = self.root / "synthetic"
        pack.mkdir()
        (pack / "source.blend").touch()
        for code in (42, 0):
            self.stub("blender", f"exit {code}")
            result = subprocess.run(["/bin/bash", ROOT / "tools/rebuild_map.sh", pack],
                                    env=dict(self.env, BM_BLENDER=str(self.root / "blender")),
                                    capture_output=True)
            self.assertEqual(result.returncode, code)
            self.assertEqual(b"FERTIG" in result.stdout, code == 0)

    def test_image_failure_preserves_previous_file(self):
        # Execute only the image stage, using synthetic directories and shell doubles.
        source = (ROOT / "packaging/build_app.sh").read_text()
        stage = source[source.index('if [ "$DO_DMG"'):source.index('if [ "$DO_INSTALL"')]
        old = self.root / "dist/BlenderMind-35-4b.dmg"
        old.parent.mkdir()
        for name in ("ln", "ls", "mv"):
            (self.root / name).symlink_to(shutil.which(name))
        self.stub("ditto", "exit 0")
        for fail in ("create", "verify", "none"):
            old.write_bytes(b"previous")
            self.stub("hdiutil", 'if [[ "$1" == create ]]; then echo new > "${!#}"; fi\n'
                      'if [[ "$1" == "$FAIL" ]]; then exit 42; fi')
            env = dict(self.env, DIST=str(old.parent), WORK=str(self.root), APP="dummy",
                       APP_NAME="BlenderMind", MODEL="35-4b", DO_DMG="1", FAIL=fail)
            result = subprocess.run(["/bin/bash", "-ec", stage], env=env, capture_output=True)
            self.assertEqual(result.returncode, 0 if fail == "none" else 42)
            self.assertFalse(list(old.parent.glob(".image.*")))
            self.assertEqual(old.read_bytes(), b"new\n" if fail == "none" else b"previous")

    def test_yard_rejects_install_before_build(self):
        result = subprocess.run(["/bin/bash", ROOT / "packaging/build_app.sh", "35-4b", "--install"],
                                env=dict(self.env, BM_TEST_YARD=str(self.root)), capture_output=True)
        self.assertEqual(result.returncode, 2)
        self.assertIn(b"Testprofil", result.stderr)
