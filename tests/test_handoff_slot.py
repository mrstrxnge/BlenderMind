"""Synthetic slot accounting. No model, tokenizer service or profile required."""
import tempfile
import unittest
from unittest.mock import Mock

from agent import brain as B
from agent import contextmem as CM
from agent.mind import MindStore


class HandoffSlotTests(unittest.TestCase):
    def setUp(self):
        root = tempfile.TemporaryDirectory()
        self.addCleanup(root.cleanup)
        self.mind = MindStore(root.name)
        self.cm = CM.ContextMemory(self.mind)
        self.client = B.Brain("local")

    def prompt(self, events):
        return CM.build_memory_input(self.mind, self.cm, 100, events, 0)[0]

    def test_reported_slots_without_count_api(self):
        for prompt, actual in [(3036, 1060), (3380, 716)]:
            self.assertEqual(prompt + actual, 4096)
            self.assertGreater(prompt + 1200, 4096)
            events = [dict(tick=i, aktion="warten", message="ü" * 90 + f" ENDE{i}!")
                      for i in range(1, 46)]
            text = self.prompt(events)
            sizes = []

            def post(path, payload, timeout):
                # Only completions are available. Simulate the historical prompt
                # count when all 45 records are sent, otherwise byte upper bound.
                self.assertEqual(path, "/v1/chat/completions")
                body = "".join(m["content"] for m in payload["messages"])
                size = prompt if body.count("ENDE") == 45 else len(body.encode())
                sizes.append(size)
                self.assertLessEqual(size + payload["max_tokens"] + 256, 4096)
                return {"choices": [{"message": {"content": "{" if len(sizes) == 1 else "{}"},
                                     "finish_reason": "length" if len(sizes) == 1 else "stop"}],
                        "usage": {"prompt_tokens": size}}

            self.client._post = post
            self.client.memory_update(text)
            self.assertEqual(len(sizes), 2)
            self.assertLess(sizes[1], sizes[0])
            self.assertTrue(text.accepted.ticks < text.ticks < set(range(1, 46)))
            for event in events:
                self.assertEqual(event["message"] in text.accepted, event["tick"] in text.accepted.ticks)

    def test_retry_rejects_omitted_and_non_integer_sources(self):
        for i in range(10):
            self.mind.add_memory("erlebnis", f"Notiz {i} " + "ü" * 85 + " Ende", i)
        text = self.prompt([])
        self.assertGreater(len(text.ids), len(text.retry.ids))
        self.assertEqual(text.count(" Ende"), len(text.ids))
        self.client._chat_raw = Mock(side_effect=[("{", "", "length", {}), ("{}", "", "stop", {})])
        self.client.memory_update(text)
        ids = text.accepted.ids
        self.assertEqual(ids, text.ids[:len(ids)])
        for bad in (len(ids) + 1, True, "1", 1.5, -1, 0, None):
            result = {"zusammenfassen": [{"aus": [1, bad], "text": "nicht erlaubt"}],
                      "veraltet": [bad], "beziehungen": [{"a": 1, "b": bad, "text": "ungültig"}]}
            stats = self.cm.apply_llm_consolidation(result, 100, ids)
            self.assertFalse(any(stats.values()))
        self.assertEqual(self.cm.apply_llm_consolidation({"veraltet": [1]}, 101, ids)["stale"], 1)

    def test_deferred_events_rotate_without_mixing_sessions(self):
        queue = CM.DeferredEvents()
        other = CM.DeferredEvents()
        self.addCleanup(queue.close)
        self.addCleanup(other.close)
        events = [dict(tick=i, aktion="warten", message="x" * 200) for i in range(100)]
        events[0]["message"] = "x" * 6000
        first = self.prompt(events)
        queue.finish(events, first.retry.ticks)
        batch = queue.batch([dict(tick=101, aktion="warten", message="neu")])
        self.assertEqual(len(batch), 33)
        self.assertEqual(batch[0], events[0])
        self.assertFalse(other.batch([]))
        second = self.prompt(batch)
        self.assertIn(101, second.ticks)
        self.assertTrue(second.ticks - {101})
        self.assertFalse(first.retry.ticks & second.ticks)
        queue.finish(batch, second.ticks)
        self.assertNotEqual(queue.batch([])[0]["tick"], 0)

    def test_slow_result_cannot_acknowledge_new_spilled_rows(self):
        q = CM.DeferredEvents()
        self.addCleanup(q.close)
        fresh = [dict(tick=1)]
        dispatched = q.batch(fresh)
        for tick in range(2, 10002):
            fresh.append(dict(tick=tick))
            if len(fresh) - 1 > 128:
                q.spill(fresh, 1)
            self.assertLessEqual(len(fresh), 129)
        q.finish(dispatched, {1})
        self.assertEqual(fresh.pop(0), {"tick": 1})
        recovered = []
        while batch := q.batch([]):
            self.assertLessEqual(len(batch), 32)
            recovered.extend(batch)
            q.finish(batch, {e["tick"] for e in batch})
        self.assertEqual([e["tick"] for e in recovered + fresh], list(range(2, 10002)))
        q.finish(fresh, set())
        q.close()
        reopened = CM.DeferredEvents()
        self.addCleanup(reopened.close)
        self.assertEqual(reopened.batch([]), [])

    def test_raw_boundary_and_no_partial_oversize_record(self):
        self.client._chat_raw = Mock(return_value=("{}", "", "stop", {}))
        room = 4096 - 256 - 1200 - len(B.MEMORY_PROMPT.encode())
        self.client.memory_update("a" * room)
        with self.assertRaises(B.BrainError):
            self.client.memory_update("a" * room + "ü")
        self.client._chat_raw.assert_called_once()
        self.mind.add_memory("erlebnis", "ANFANG" + "x" * 5000, 1)
        text = self.prompt([])
        self.assertNotIn("ANFANG", text)
        self.assertFalse(text.ids)
