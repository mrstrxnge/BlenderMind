import tempfile
import unittest
from pathlib import Path
from contextlib import closing

from agent.journal import Journal


class WriterTests(unittest.TestCase):
    def test_interleaved_writers_do_not_persist_partial_snapshot(self):
        with tempfile.TemporaryDirectory() as root:
            path = Path(root) / "life.sqlite"
            first = Journal(path, "yard")
            second = Journal(path, "yard")
            self.addCleanup(first.db.close)
            self.addCleanup(second.db.close)
            first.append(dict(type="offline", dt=2))
            for _ in range(100):
                second.append(dict(type="offline", dt=1))
            full = second.replay(use_snapshots=False)
            self.assertEqual(full["events"], 101)
            self.assertEqual(second.replay(), full)
            self.assertEqual(second.state, full)
            with closing(Journal.reader(path, "yard").db) as reader:
                self.assertEqual(reader.execute("SELECT count(*) FROM snapshots").fetchone()[0], 1)
