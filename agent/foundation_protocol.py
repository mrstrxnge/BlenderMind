"""Small versioned local IPC contract. No bpy, LLM or macOS dependencies."""
import json
import os
from pathlib import Path
import tempfile
import uuid

VERSION = 1
COMMANDS = frozenset(("run", "pause", "step", "chat", "stop", "pickup", "drop", "camera"))


def atomic_json(path, value):
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    fd, tmp = tempfile.mkstemp(prefix=".tmp-", dir=path.parent)
    try:
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            f.write(json.dumps(value, ensure_ascii=False, allow_nan=False, separators=(",", ":")))
            f.flush()
            os.fsync(f.fileno())
        os.replace(tmp, path)
    finally:
        if os.path.exists(tmp):
            os.unlink(tmp)


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def envelope(session, **fields):
    return dict(version=VERSION, session=session, **fields)


def command(session, sequence, kind, text=""):
    return envelope(session, sequence=sequence, kind=kind, text=text)


def validate_command(value, session, sequence):
    if (not isinstance(value, dict) or type(value.get("version")) is not int
            or value["version"] != VERSION or value.get("session") != session
            or type(value.get("sequence")) is not int or value["sequence"] != sequence
            or value.get("kind") not in COMMANDS):
        raise ValueError("Invalid protocol, session, sequence or command")
    text = value.get("text", "")
    if not isinstance(text, str) or len(text) > 500:
        raise ValueError("Text must contain at most 500 characters")
    if value["kind"] == "chat" and not text.strip():
        raise ValueError("Chat is empty")
    return value


class Mailbox:
    """One runtime owns one unique run directory for its entire life."""

    def __init__(self, directory, session):
        self.root = Path(directory).resolve()
        self.session = str(uuid.UUID(session))
        self.root.mkdir(parents=True, exist_ok=True)
        # Never resume or silently overwrite a session; even after a crash.
        with (self.root / "runtime.lock").open("x", encoding="utf-8") as f:
            f.write(self.session)
        self.commands = self.root / "commands"
        self.acks = self.root / "acks"
        self.frames = self.root / "frames"
        for folder in (self.commands, self.acks, self.frames):
            folder.mkdir(exist_ok=True)
        self.revision = 0
        self.last_sequence = 0
        self.event_id = 0

    def snapshot(self, **fields):
        self.revision += 1
        atomic_json(self.root / "state.json", envelope(
            self.session, revision=self.revision, last_sequence=self.last_sequence, **fields))

    def event(self, kind, **fields):
        self.event_id += 1
        event = envelope(self.session, event_id=self.event_id, kind=kind, **fields)
        with (self.root / "events.jsonl").open("a", encoding="utf-8") as f:
            f.write(json.dumps(event, ensure_ascii=False, allow_nan=False) + "\n")
            f.flush()
            os.fsync(f.fileno())
        return self.event_id

    def poll(self):
        rows = []
        # A command is addressed by sequence. Ignore gaps until the producer
        # publishes the missing command atomically; malformed inputs are rejected.
        for _ in range(128):
            seq = self.last_sequence + 1
            path = self.commands / f"{seq:012d}.json"
            if not path.is_file():
                break
            self.last_sequence = seq
            try:
                value = validate_command(read_json(path), self.session, seq)
            except (OSError, ValueError, TypeError, RecursionError) as e:
                self.ack(seq, False, str(e))
            else:
                rows.append(value)
        return rows

    def ack(self, sequence, accepted, reason=""):
        atomic_json(self.acks / f"{sequence:012d}.json",
                    envelope(self.session, sequence=sequence, accepted=accepted, reason=reason))
