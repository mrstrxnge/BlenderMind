"""Exercise the actual model-free lab CLI on a temporary synthetic world."""
import json
import os
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest


class LabEnduranceTests(unittest.TestCase):
    def run_lab(self, ticks, *options):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory)
            yard = root / 'yard'
            yard.mkdir()
            (yard / 'city.json').write_text(json.dumps({
                'name': 'Synthetic Lab Yard', 'bounds': [-12, 12, -12, 12],
                'spawn': [0, 0, 0], 'ground_z': 0,
                'blockers': [[-2, 2, 2, 2.5], [4, -4, 4.5, 4]],
            }))
            result = subprocess.run(
                [sys.executable, '-m', 'agent.lab', str(root / 'run.sqlite'),
                 '--ticks', str(ticks), *options],
                env=dict(os.environ, BM_WORLD_DIR=str(yard), PYTHONHASHSEED='0'),
                cwd=Path(__file__).resolve().parents[1], capture_output=True,
                text=True, timeout=30, check=True,
            )
            return json.loads(result.stdout)[0]

    def test_synthetic_smoke_and_snapshot_replay(self):
        result = self.run_lab(100)
        self.assertEqual(result['events'], 100)
        self.assertEqual(result['snapshots'], 1)
        self.assertTrue(result['replay_equal'])
        self.assertEqual(result['duplicate_tick_rejections'], 0)
        self.assertEqual(result['false_arrivals'], 0)
        self.assertGreater(result['arrived'], 0)
        self.assertGreater(result['database_bytes'], 0)
        self.assertGreater(result['state_json_bytes'], 0)
        self.assertGreaterEqual(result['step_ms_p95'], result['step_ms_median'])
        self.assertFalse(result['tracing'])
        self.assertNotIn('traced_heap_peak_bytes', result)

    def test_allocation_tracing_is_explicit(self):
        result = self.run_lab(10, '--trace-memory')
        self.assertTrue(result['tracing'])
        self.assertGreaterEqual(result['traced_heap_peak_bytes'], 0)
        self.assertTrue(result['replay_equal'])
        self.assertEqual(result['snapshots'], 0)


if __name__ == '__main__':
    unittest.main()
