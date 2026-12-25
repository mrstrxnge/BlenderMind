import json
from pathlib import Path
import tempfile
import unittest

from agent.decisionaudit import live_trace
from agent.resident import Resident
from tests.test_resident import Scene
from tools.decision_report import summarize


class DecisionAuditTests(unittest.TestCase):
    def live(self, source="modell", action="warten", intent=None, **fields):
        row = dict(quelle=source, action=dict(aktion=action), result={}, **fields)
        return live_trace(row, intent)

    def test_goal_resolution(self):
        d = self.live(action="geh_zu", intent="explore")
        self.assertEqual((d["owner"], d["target_by"]), ("model", "local"))
        self.assertEqual(self.live(intent="explore")["owner"], "fallback")

    def test_error_and_uncertainty(self):
        self.assertEqual(self.live(llm_fehler="timeout")["owner"], "fallback")
        self.assertEqual(self.live(warnings=["adjusted"])["owner"], "unknown")
        self.assertEqual(self.live("kommando")["owner"], "observer")
        self.assertEqual(self.live("queue")["stage"], "continue")

    def test_resident_diagnostics_stay_out_of_profile(self):
        r = Resident()
        r.values["energy"] = .1
        r.step(Scene())
        self.assertEqual(r.last_decision["reason"], "rest")
        r.values.update(energy=.9, thirst=.9)
        r.step(Scene())
        self.assertEqual(r.last_decision["outcome"], "interaction")
        self.assertNotIn("last_decision", r.saved())
        self.assertNotIn("last_decision", r.snapshot())

    def test_streaming_report(self):
        with tempfile.TemporaryDirectory() as tmp:
            f = Path(tmp)/"events.jsonl"
            rows = [dict(kind="discarded"), dict(kind="action_result"),
                    dict(kind="action_result", decision=self.live(), chat="private")]
            f.write_text("".join(json.dumps(r)+"\n" for r in rows) + "{")
            emitted = []
            summary = summarize(f.parent, emitted.append)
            self.assertEqual(summary["counts"], dict(discarded=1, steps=2,
                                                   unclassified=1, malformed=1))
            self.assertEqual(summary["owner"], {"model": 1})
            self.assertNotIn("private", str(emitted))
