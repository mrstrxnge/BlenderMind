"""Local Live diagnostics. No prompt, response body or image in the sidecar."""
import copy
import itertools
import json
import re
import sys
import threading
import time
from pathlib import Path
from uuid import uuid4

from .similarity import content_tokens


class Trace:
    def __init__(self, directory, model):
        self.path = Path(directory) / "diagnostics.jsonl"
        self.model = model
        self.session = uuid4().hex[:10]
        self.ids = itertools.count(1)
        self.lock = threading.Lock()
        self.start = time.monotonic()
        self.failures = 0

    def uid(self):
        return f"{self.session}-{next(self.ids)}"

    def emit(self, event, tick, **fields):
        with self.lock:
            try:
                row = dict(schema=1, session=self.session, event=event, tick=tick,
                           ms=round((time.monotonic()-self.start)*1000), **fields)
                with self.path.open("a", encoding="utf-8") as f:
                    f.write(json.dumps(row, ensure_ascii=False) + "\n")
            except (OSError, ValueError, TypeError) as error:
                self.failures += 1
                if self.failures == 1:
                    print("diagnostics.jsonl:", type(error).__name__, file=sys.stderr)

    def bind(self, brain, tick, operation, message_id=None, **context):
        # The scheduler can defer a job past a model switch. Metadata belongs to one call.
        client = copy.copy(brain)
        client.request_id = self.uid()
        client.chat_turn = message_id is not None
        client.tag = self.model
        client.response_model = None
        fields = dict(request_id=client.request_id, operation=operation, message_id=message_id)
        self.emit("request", tick, **fields, **context)

        def attempt(diag):
            safe = {k: diag.get(k) for k in (
                "attempt", "error_class", "model", "model_source", "finish_reason", "elapsed_s",
                "max_tokens", "prompt_tokens", "completion_tokens", "content_chars", "reasoning_chars")}
            pos = re.search(r"line (\d+) column (\d+)", diag.get("error_text") or "")
            if pos:
                safe.update(line=int(pos[1]), column=int(pos[2]))
            if safe["model_source"] == "response" and safe["model"] != self.model:
                self.emit("model_change", tick, previous=self.model, model=safe["model"], **fields)
                self.model = safe["model"]
            self.emit("attempt", tick, **fields, **safe)

        client.trace_tool = lambda name, size: self.emit("tool", tick, **fields, tool=name, result_chars=size)
        client.trace_attempt = attempt
        return client


def profile_flags(data):
    def names(key):
        return {s.strip().casefold() for s in data.get(key, []) if isinstance(s, str)}
    return dict(preference_conflicts=len(names("mag") & names("mag_nicht")),
                suspect_traits=sum(len(s) >= 40 or "," in s for s in names("eigenschaften")),
                protected_traits=len(names("saat")), self_chars=len(data.get("selbstbild", "")))


def links(prompt, answer, channels):
    """Lexical evidence for manual review. No sentiment or relevance verdict."""
    q, a = set(content_tokens(prompt)), set(content_tokens(answer))
    overlap = {}
    for name, lines in channels.items():
        words = set(content_tokens(" ".join(lines)))
        overlap[name] = len((a - q) & words)
    return dict(question_terms=len(q), shared_terms=len(q & a), answer_terms=len(a),
                other_matches=overlap)
