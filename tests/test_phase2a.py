"""Phase 2A: Inferenzdiagnostik — Fehlerklassen, finish_reason/max_tokens/usage, Defekte ohne Gedächtniswirkung.

Läuft gegen einen lokalen Mini-HTTP-Server (kein Modell, kein Blender).
"""
import json
import os
import shutil
import sys
import tempfile
import threading
import unittest
from http.server import BaseHTTPRequestHandler, HTTPServer

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent import brain as B     # noqa: E402
from agent import runsummary as RS  # noqa: E402

PNG_1X1 = bytes.fromhex(
    "89504e470d0a1a0a0000000d49484452000000010000000108060000001f15c489"
    "0000000a49444154789c63000100000500010d0a2db40000000049454e44ae426082")


def _resp(content="", finish_reason="stop", usage=None, timings=None, reasoning=None):
    msg = {"role": "assistant", "content": content}
    if reasoning is not None:
        msg["reasoning_content"] = reasoning
    return {"choices": [{"index": 0, "finish_reason": finish_reason, "message": msg}],
            "usage": usage or {"prompt_tokens": 100, "completion_tokens": 20, "total_tokens": 120},
            "timings": timings or {"predicted_per_second": 30.0}}


class FakeHandler(BaseHTTPRequestHandler):
    script = []          # Liste von (status, body_dict | str, headers)
    requests = []        # empfangene Payloads

    def log_message(self, *a):  # noqa: D401
        pass

    def do_POST(self):
        n = int(self.headers.get("Content-Length") or 0)
        raw = self.rfile.read(n)
        try:
            payload = json.loads(raw.decode("utf-8"))
        except Exception:  # noqa: BLE001
            payload = {}
        FakeHandler.requests.append(payload)
        status, body = FakeHandler.script.pop(0) if FakeHandler.script else (500, {"error": "script leer"})
        data = json.dumps(body).encode("utf-8") if isinstance(body, (dict, list)) else str(body).encode("utf-8")
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


class BrainDiagTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.srv = HTTPServer(("127.0.0.1", 0), FakeHandler)
        cls.port = cls.srv.server_address[1]
        cls.thread = threading.Thread(target=cls.srv.serve_forever, daemon=True)
        cls.thread.start()
        cls.tmp = tempfile.mkdtemp(prefix="bm_2a_")
        cls.png = os.path.join(cls.tmp, "f.png")
        with open(cls.png, "wb") as f:
            f.write(PNG_1X1)

    @classmethod
    def tearDownClass(cls):
        cls.srv.shutdown()
        cls.srv.server_close()
        shutil.rmtree(cls.tmp, ignore_errors=True)

    def setUp(self):
        FakeHandler.script = []
        FakeHandler.requests = []
        self.brain = B.Brain(f"http://127.0.0.1:{self.port}", tag="testmodell")

    def test_classify_legacy_texts(self):
        self.assertEqual(B.classify_error_text("Unterminated string starting at: line 1 column 12 (char 11)"), "invalid_json")
        self.assertEqual(B.classify_error_text("BrainError: ... HTTP Error 503: Service Unavailable"), "transport_error")
        self.assertEqual(B.classify_error_text("Expecting value: line 1 column 1 (char 0)"), "invalid_json")
        self.assertEqual(B.classify_error_text("timed out"), "timeout")
        self.assertEqual(B.classify_error_text("HTTP Error 400: context size exceeded"), "context_overflow")
        self.assertEqual(B.classify_error_text("irgendwas ganz anderes"), "unknown")

    def test_success_includes_diag(self):
        good = json.dumps({"denken": "Ich sehe den Bach.", "sagen": "", "aktion": "warten", "richtung_grad": 0,
                           "dauer_s": 1.0, "motiv": "", "plan": [], "notiz": "", "merk": ""})
        FakeHandler.script = [(200, _resp(good, finish_reason="stop",
                                          usage={"prompt_tokens": 2600, "completion_tokens": 321, "total_tokens": 2921}))]
        dec = self.brain.decide(self.png, "Zustand", fast=False)
        self.assertEqual(dec["action"]["aktion"], "warten")
        d = dec["llm_diag"]
        self.assertIsNone(d["error_class"])
        self.assertEqual(d["finish_reason"], "stop")
        self.assertEqual(d["max_tokens"], 1400)
        self.assertEqual(d["prompt_tokens"], 2600)
        self.assertEqual(d["completion_tokens"], 321)
        self.assertEqual(d["attempt"], 1)
        self.assertTrue(d["request_has_image"])
        self.assertEqual(d["content_chars"], len(good))
        self.assertEqual(len(FakeHandler.requests), 1)

    def test_invalid_json_then_success_and_retry_hint(self):
        good = json.dumps({"denken": "ok", "sagen": "", "aktion": "warten", "richtung_grad": 0,
                           "dauer_s": 1.0, "motiv": "", "plan": [], "notiz": "", "merk": ""})
        FakeHandler.script = [(200, _resp('{"denken": "Ich bin m')),
                              (200, _resp(good))]
        dec = self.brain.decide(self.png, "Zustand")
        self.assertEqual(dec["llm_diag"]["attempt"], 2)
        self.assertIsNone(dec["llm_diag"]["error_class"])
        self.assertEqual(len(FakeHandler.requests), 2)
        p2 = FakeHandler.requests[1]
        self.assertIn("NUR mit gültigem JSON", p2["messages"][1]["content"][0]["text"])
        self.assertEqual(p2["max_tokens"], 1400)   # kein Truncation-Befund → Budget unverändert

    def test_output_truncated_retry_gets_more_budget_then_raises(self):
        FakeHandler.script = [(200, _resp('{"denken": "Ich bin', finish_reason="length",
                                          usage={"prompt_tokens": 2700, "completion_tokens": 1000, "total_tokens": 3700})),
                              (200, _resp('{"denken": "Ich bin', finish_reason="length",
                                          usage={"prompt_tokens": 2700, "completion_tokens": 1600, "total_tokens": 4300}))]
        with self.assertRaises(B.BrainError) as cm:
            self.brain.decide(self.png, "Zustand")
        d = cm.exception.diag
        self.assertEqual(d["error_class"], "output_truncated")
        self.assertEqual(d["finish_reason"], "length")
        self.assertEqual(d["attempt"], 2)
        self.assertEqual(d["max_tokens"], 1600)               # erhöhtes Budget im 2. Versuch
        self.assertEqual(d["content_head"], '{"denken": "Ich bin')
        self.assertEqual(len(FakeHandler.requests), 2)
        self.assertEqual(FakeHandler.requests[1]["max_tokens"], 1600)
        self.assertIn("kürzer", FakeHandler.requests[1]["messages"][1]["content"][0]["text"].lower())
        self.assertIn("output_truncated", str(cm.exception))

    def test_chat_turn_grounds_speaker_roles(self):
        good = json.dumps({"denken": "ok", "sagen": "Hallo.", "aktion": "warten", "richtung_grad": 0,
                           "dauer_s": 1.0, "motiv": "", "plan": [], "notiz": "", "merk": ""})
        FakeHandler.script = [(200, _resp(good))]
        self.brain.chat_turn = True
        self.brain.decide(self.png, "Wahrgenommene Worte: „Ich bin Lukas.“")
        sysmsg = FakeHandler.requests[0]["messages"][0]["content"]
        self.assertIn("anderen Person", sysmsg)
        self.assertIn("nicht deine eigenen", sysmsg)

    def test_memory_update_respects_slot_and_shrinks_on_truncation(self):
        ok = json.dumps({"stand": "ok"})
        FakeHandler.script = [
            (200, _resp('{"stand":"x', finish_reason="length",
                        usage={"prompt_tokens": 3200, "completion_tokens": 896, "total_tokens": 4096})),
            (200, _resp(ok, usage={"prompt_tokens": 3200, "completion_tokens": 10, "total_tokens": 3210})),
        ]
        out = self.brain.memory_update("Text")
        self.assertEqual(out["stand"], "ok")
        second = FakeHandler.requests[1]
        self.assertLessEqual(second["max_tokens"], 4096 - 3200 - 64)
        self.assertGreaterEqual(second["max_tokens"], 256)
        self.assertIn("knapp", second["messages"][1]["content"].lower())

    def test_invalid_json_both_attempts(self):
        FakeHandler.script = [(200, _resp('{"denken": "ab')), (200, _resp('{"denken": "ab'))]
        with self.assertRaises(B.BrainError) as cm:
            self.brain.decide(self.png, "Zustand")
        self.assertEqual(cm.exception.diag["error_class"], "invalid_json")
        self.assertEqual(cm.exception.diag["content_chars"], len('{"denken": "ab'))
        self.assertEqual(cm.exception.diag["model"], "testmodell")

    def test_empty_response_and_reasoning_overflow(self):
        FakeHandler.script = [(200, _resp("", finish_reason="stop")), (200, _resp("", finish_reason="stop"))]
        with self.assertRaises(B.BrainError) as cm:
            self.brain.decide(self.png, "Zustand")
        self.assertEqual(cm.exception.diag["error_class"], "empty_response")
        FakeHandler.script = [(200, _resp("", finish_reason="stop", reasoning="lange Gedankenkette...")),
                              (200, _resp("", finish_reason="length", reasoning="noch mehr"))]
        with self.assertRaises(B.BrainError) as cm:
            self.brain.decide(self.png, "Zustand")
        d = cm.exception.diag
        self.assertEqual(d["error_class"], "reasoning_overflow")
        self.assertGreater(d["reasoning_chars"], 0)

    def test_schema_violation(self):
        FakeHandler.script = [(200, _resp("[]")), (200, _resp('"nur ein String"'))]
        with self.assertRaises(B.BrainError) as cm:
            self.brain.decide(self.png, "Zustand")
        self.assertEqual(cm.exception.diag["error_class"], "schema_violation")

    def test_http_503_transport_and_context_overflow(self):
        FakeHandler.script = [(503, {"error": "Service Unavailable"}), (503, {"error": "Service Unavailable"})]
        with self.assertRaises(B.BrainError) as cm:
            self.brain.decide(self.png, "Zustand")
        self.assertEqual(cm.exception.diag["error_class"], "transport_error")
        FakeHandler.script = [(400, {"error": {"message": "the request exceeds the available context size"}}),
                              (400, {"error": {"message": "the request exceeds the available context size"}})]
        with self.assertRaises(B.BrainError) as cm:
            self.brain.decide(self.png, "Zustand")
        self.assertEqual(cm.exception.diag["error_class"], "context_overflow")

    def test_reflect_and_memory_update_diag(self):
        FakeHandler.script = [(200, _resp('{"zusammenfassung": "ab', finish_reason="stop"))]
        with self.assertRaises(B.BrainError) as cm:
            self.brain.reflect("Text")
        self.assertEqual(cm.exception.diag["error_class"], "invalid_json")
        self.assertEqual(cm.exception.diag["max_tokens"], 1400)
        FakeHandler.script = [(200, _resp('{"stand": "x', finish_reason="length")),
                              (200, _resp('{"stand": "x', finish_reason="length"))]
        with self.assertRaises(B.BrainError) as cm:
            self.brain.memory_update("Text")
        self.assertEqual(cm.exception.diag["error_class"], "output_truncated")
        self.assertEqual(cm.exception.diag["max_tokens"], 1800)   # 2. Versuch nutzt wie bisher 1800


class ErrorAggregationTests(unittest.TestCase):
    def test_error_classes_new_and_legacy(self):
        logs = [
            {"llm_fehler": "BrainError: ... Unterminated string starting at: line 1 column 12 (char 11)"},
            {"llm_fehler": "BrainError: ... HTTP Error 503: Service Unavailable"},
            {"llm_fehler": "BrainError: ...", "llm_fehler_art": "output_truncated"},
            {"llm_fehler": None},
        ]
        c = RS._error_classes(logs)
        self.assertEqual(c.get("invalid_json"), 1)
        self.assertEqual(c.get("transport_error"), 1)
        self.assertEqual(c.get("output_truncated"), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
