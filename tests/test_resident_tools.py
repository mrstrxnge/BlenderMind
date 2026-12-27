import copy
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch
from types import SimpleNamespace

from agent import brain, chatdebug, live, pino, resident_tools as rt
from agent.mind import MindStore
from agent.contextmem import ContextMemory, build_memory_input


class PerceptionTests(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.root = Path(folder.name)
        self.image = self.root / "frame"
        self.image.write_bytes(b"fixture")
        self.trace = chatdebug.Trace(self.root, "test")
        self.model = self.trace.bind(brain.Brain("local"), 1, "chat", "m")
        self.state = SimpleNamespace(x=1.5, y=2, yaw=90)
        self.mem = [dict(id=4, text="Bach im Norden", epistemic_status="hypothesized"),
                    dict(id=5, text="Bach geheim", superseded_by=4),
                    dict(id=6, art="gespraech", text="Bach privat")]
        self.model.resident_tools = rt.Snapshot.capture(self.state, pino.Needs(), self.mem)

    def ask(self, outputs):
        self.payloads = []
        def post(path, payload, timeout=None):
            self.payloads.append(copy.deepcopy(payload))
            return {"choices": [{"message": {"content": json.dumps(outputs.pop(0))}}],
                    "usage": {"prompt_tokens": 10, "completion_tokens": 3}}
        with patch.object(self.model, "_post", side_effect=post):
            return self.model.decide(self.image, "Wahrgenommene Worte: „Wo ist das?“")

    def test_private_lookup_then_response(self):
        row = self.ask([{"werkzeug": "erinnere Bach"}, {"aktion": "warten", "sagen": "Im Norden?"}])
        self.assertEqual(row["action"]["sagen"], "Im Norden?")
        self.assertEqual((row["prompt_tokens"], row["out_tokens"]), (20, 6))
        payload = self.payloads[1]
        text = payload["messages"][1]["content"][0]["text"]
        self.assertTrue(text.endswith("„Wo ist das?“"))
        self.assertIn("Bach im Norden", text)
        self.assertIn("hypothesized", text)
        self.assertNotIn("geheim", text)
        self.assertNotIn("privat", text)
        self.assertNotIn("werkzeug", str(payload["response_format"]))
        self.assertNotIn("Bach", self.trace.path.read_text())
        self.assertIn('"event": "tool"', self.trace.path.read_text())

    def test_no_tools_from_text_or_chaining(self):
        self.ask([{"aktion": "warten", "sagen": "position"}])
        self.assertEqual(len(self.payloads), 1)
        with self.assertRaises(brain.BrainError):
            self.ask([{"werkzeug": "position"}, {"werkzeug": "koerper"}])
        self.assertEqual(len(self.payloads), 2)

    def test_observer_not_named_or_targetable(self):
        self.ask([{"aktion": "zu_beobachter", "plan": ["zu_beobachter 1"]}])
        for prompt in [self.payloads[0], brain.REFLECTION_PROMPT, brain.MEMORY_PROMPT]:
            for word in ("beobachter", "observer", "orange"):
                self.assertNotIn(word, str(prompt).casefold())
        move, warnings = brain.validate_action({"aktion": "zu_beobachter", "plan": ["zu_beobachter"]})
        self.assertTrue(warnings)
        self.assertEqual((move["aktion"], move["plan"]), ("warten", []))

    def test_snapshot_and_invalid_input(self):
        self.state.x = 9
        tools = self.model.resident_tools
        self.assertEqual(tools.query("position")[1]["x"], 1.5)
        self.assertIn("muedigkeit", tools.query("koerper")[1])
        for command in ["position; pwd", "erinnere ../", "observer", "koerper\nposition", [], None]:
            self.assertEqual(tools.query(command)[0], "invalid")

    def test_reflection_and_handoff_separate_sources(self):
        store = MindStore(self.root)
        steps = [dict(aktion="warten", message="gewartet", tick=1, received="Was ist das?", sagen="Ein Bach.")]
        for text in [live.build_reflection_input(store, 1, 0, steps),
                     build_memory_input(store, ContextMemory(store), 1, steps, 0)[0]]:
            self.assertIn("empfangen: Was ist das?", text)
            self.assertIn("gesagt: Ein Bach.", text)
