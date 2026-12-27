import io
import unittest
from unittest.mock import patch
from agent import brain


class BudgetTests(unittest.TestCase):
    def test_large_valid_json(self):
        with patch("urllib.request.urlopen", return_value=io.BytesIO(b"{}" + b" " * 1048576)):
            with self.assertRaisesRegex(ValueError, "too large"):
                brain.Brain("http://127.0.0.1")._post("/test", {})

    def test_error_body_is_not_drained(self):
        body = io.BytesIO(b"x" * 50000)
        self.assertEqual(len(brain._http_body(body)), 800)
        self.assertLessEqual(body.tell(), 3200)
