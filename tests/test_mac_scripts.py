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
        for name in ('dirname', 'mkdir', 'rm', 'mktemp', 'grep'):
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
                result = subprocess.run(['/bin/bash', ROOT / 'tools/acceptance_app.sh', '0'],
                                        env=self.env, capture_output=True, timeout=5)
                self.assertEqual(result.returncode, 1)
                self.assertIn(b'Vorbedingung', result.stdout)
                self.assertFalse((self.root / 'unexpected').exists())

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
