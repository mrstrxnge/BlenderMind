import json
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from agent import brain, chatdebug, chatreport, contextmem, kommando, livecore, mind, policy, runsummary


def response(content, model="new", finish="stop"):
    return {"model": model, "choices": [{"message": {"content": content}, "finish_reason": finish}]}


class ChatTraceTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.root = Path(tmp.name)
        self.store = mind.MindStore(tmp.name)
        self.gate = livecore.ChatGate()
        self.trace = chatdebug.Trace(tmp.name, "old")

    def test_silence_and_transport_do_not_consume_followup(self):
        self.gate.receive(["eins", "zwei"], self.store, 0, ["a", "b"])
        self.gate.answer_with("", 1, self.store)
        self.gate.receive(["drei"], self.store, 1, ["c"])
        self.assertFalse(self.gate.model_failed())
        self.gate.answer_with("", 2, self.store)
        self.assertEqual(self.gate.current_id, "b")
        self.assertEqual([self.gate.model_failed() for _ in range(3)], [False, False, True])
        self.assertEqual(self.gate.current_id, "c")

    def test_pairing_after_reload(self):
        self.gate.receive(["Frage A", "Frage B"], self.store, 0, ["a", "b"])
        self.gate.answer_with("Antwort A", 1, self.store)
        self.gate.answer_with("Antwort B", 2, self.store)
        cm = contextmem.ContextMemory(mind.MindStore(self.root))
        history = cm.chat_history_lines()[0]
        self.assertIn("Frage A · Ich: Antwort A · Empfangen: Frage B · Ich: Antwort B", history)

    def test_chat_payload_retry_model_and_redaction(self):
        frame = self.root / "image.png"
        frame.write_bytes(b"fake")
        client = self.trace.bind(brain.Brain("local"), 4, "chat", "m")
        q = "Beobachter sagt: „Privater Inhalt?“"
        ok = json.dumps(dict(aktion="warten", sagen="Privates Ergebnis"))
        with patch.object(client, "_post", side_effect=[response('{"x":', finish="length"), response(ok)]) as post:
            result = client.decide(frame, q)
        self.assertEqual(result["llm_diag"]["model"], "new")
        for call in post.call_args_list:
            self.assertEqual(call.args[1]["messages"][1]["content"][0]["text"], q)
        rows = runsummary.read_jsonl(self.trace.path)
        self.assertEqual([e["event"] for e in rows], ["request","model_change","attempt","attempt"])
        self.assertEqual(rows[2]["error_class"], "output_truncated")
        self.assertIsNone(rows[3]["error_class"])
        self.assertNotIn("Privat", self.trace.path.read_text())
        self.assertEqual(self.trace.bind(client, 5, "action").tag, "new")

    def test_summary_before_shutdown_and_invalid_tail(self):
        self.trace.emit("received", 4, message_id="m", route="chat")
        self.trace.emit("published", 5, message_id="m", model="m4")
        with self.trace.path.open("ab") as f:
            f.write(b'{"partial":')
        runsummary.write_run_summary(self.root, phase="stopping")
        r = chatreport.analyze(self.root)
        self.assertEqual(r["phase"], "stopping")
        self.assertEqual(r["review"]["missing_tick"], 1)
        self.assertEqual(r["malformed"]["diagnostics.jsonl"], 1)

    def test_legacy_repetition_across_streams(self):
        text = "Hihi! Die Windmühle ist immer noch da."
        rows = [dict(tick=1, action=dict(sagen=text), quelle="modell"),
                dict(tick=5, action=dict(sagen=text), quelle="modell", chat_antwort=True,
                     state_text="Beobachter sagt: „Was bedrückt dich?“")]
        (self.root / "log.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
        r = chatreport.analyze(self.root)
        self.assertNotIn("Windmühle", str(r))
        self.assertEqual(r["messages"][0]["repeat_tick"], 1)
        self.assertEqual(r["review"]["no_shared_terms"], 1)
        self.assertEqual(chatreport.analyze(self.root, show_text=True)["messages"][0]["answer"], text)

    def test_search_does_not_copy_the_chat(self):
        row = dict(tick=40, state_text="Selbstbild: müde\nErinnerung: müde",
                   action={"denken": "Müde", "sagen": "Hallo"}, beduerfnisse={"muedigkeit": .31})
        (self.root / "log.jsonl").write_text(json.dumps(row)+"\n")
        result = chatreport.analyze(self.root, find="müde")
        self.assertEqual(result["watch_counts"], {"self": 1, "memory": 1, "denken": 1})
        self.assertEqual(result["watch"][0]["fatigue"], .31)
        self.assertNotIn("Hallo", str(result))
        self.assertEqual(runsummary.write_run_summary(self.root)["dialogue"]["counts"]["free_speech"], 1)

    def test_report_cli_handles_partial_records_and_unknown_fields(self):
        import subprocess
        import sys
        rows = [{"event":"received","message_id":"m"},
                {"event":"received","message_id":"m","ms":3,"route":"chat"},
                {"event":"request","message_id":"m","ms":4},
                {"event":"tool","tool":"position","text":"PRIVATE"},
                {"event":"stop","ms":9,"answer":"PRIVATE"}]
        self.trace.path.write_text("".join(json.dumps(row)+"\n" for row in rows))
        cli = Path(__file__).resolve().parents[1] / "tools/chat_report.py"
        out = subprocess.check_output([sys.executable, cli, self.root, "--json"], text=True)
        report = json.loads(out)
        self.assertEqual(report["malformed"]["diagnostics.jsonl"], 2)
        self.assertEqual(report["tools"]["position"], 1)
        self.assertNotIn("PRIVATE", out)

    def test_handoff_attempts(self):
        client = self.trace.bind(brain.Brain("local"), 3, "handoff")
        with patch.object(client, "_post", side_effect=[response('{"a":\n"secret'), response("{}")]):
            client.memory_update("Private Erinnerung")
        attempts = chatreport.analyze(self.root)["attempts"]
        self.assertEqual([d["max_tokens"] for d in attempts], [1200, 1800])
        self.assertEqual(attempts[0]["line"], 2)
        self.assertNotIn("secret", str(attempts))

    def test_question_routing(self):
        for question in ("Warum kommst du zu mir?", "Wieso folgst du mir?", "Was bedrückt dich?"):
            self.assertIsNone(kommando.parse_command(question))
        self.assertEqual(kommando.parse_command("Komm zu mir!")["typ"], "kommen")
        self.assertFalse(policy.load_policy()["chat_gate"]["filter"])

    def test_free_speech_is_independent_of_chat(self):
        from agent.loopmonitor import LoopMonitor
        monitor = LoopMonitor()
        self.assertEqual(monitor.on_free_speech(1, "Hihi!")[0]["stream"], "free_speech")
        for tick in range(2, 5):
            item = monitor.on_free_speech(tick, "Ich suche immer noch die Windmühle.")[0]
        self.assertTrue(item["is_loop"])
        self.assertFalse(monitor.on_chat(5, "Was suchst du?", "Ich suche immer noch die Windmühle.")[0]["is_loop"])

    def test_failed_trace_sink_does_not_break_chat(self):
        self.trace.path = self.root
        with patch("sys.stderr"):
            self.trace.emit("start", 0)
        self.assertEqual(self.trace.failures, 1)
