import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
from tools import speed_bench as bench


class Cleanup(unittest.TestCase):
    def test_failed_boot_stops_own_server(self):
        with tempfile.TemporaryDirectory() as root, patch.object(bench.subprocess, "Popen") as start, \
                patch.object(bench, "wait_health", return_value=False), patch.object(bench, "stop_server") as stop:
            with self.assertRaises(RuntimeError):
                bench.start_server("model", "projector", 8123, [], Path(root)/"server.log")
            stop.assert_called_once_with(start.return_value)
            self.assertTrue(start.call_args.kwargs["stdout"].closed)

    def test_reaped_process_is_never_signalled(self):
        with patch.object(bench.os, "killpg") as signal, patch.object(bench.os, "getpgid") as group:
            child = unittest.mock.Mock()
            child.poll.return_value = 1
            bench.stop_server(child)
            group.assert_not_called()
            signal.assert_not_called()
