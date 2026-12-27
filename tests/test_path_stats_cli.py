from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class PathStats(unittest.TestCase):
    def test_empty_and_interrupted_logs(self):
        cli = Path(__file__).resolve().parents[1] / "tools/path_stats.py"
        with tempfile.TemporaryDirectory() as root:
            for body, count in [("", 0), ('{"x":1,"y":2}\n{"x":', 1)]:
                with self.subTest(count=count):
                    (Path(root) / "log.jsonl").write_text(body)
                    p = subprocess.run([sys.executable, cli, root], capture_output=True, text=True)
                    self.assertEqual(p.returncode, 0, p.stderr)
                    self.assertIn(f"Ticks: {count} ", p.stdout)
                    if count:
                        self.assertIn("1", p.stderr)
                    else:
                        self.assertNotIn("Pfad:", p.stdout)
