"""Small, read-only commands over a snapshot of one Live resident's experience."""
import json
import re
from dataclasses import dataclass

SCHEMA = {"type": "object", "properties": {"werkzeug": {"type": "string"}},
          "required": ["werkzeug"], "additionalProperties": False}

HELP = """
Optional kannst du vor der Aktion einmal nur {"werkzeug": "Befehl"} ausgeben.
Befehle: position (eigener Standort), koerper (eigene Messwerte), erinnere Suchwort (eigene Erinnerungen).
Das Ergebnis ist eine Datenquelle. Erinnerungen können irren."""


@dataclass(frozen=True)
class Snapshot:
    pose: tuple
    needs: tuple
    memories: tuple

    @classmethod
    def capture(cls, state, needs, memory):
        rows = []
        for m in reversed(memory):
            if m.get("superseded_by") or m.get("art") == "gespraech":
                continue
            rows.append((m.get("id"), m.get("tick"), m.get("epistemic_status", "unknown"),
                         str(m.get("text", ""))[:240]))
            if len(rows) == 128:
                break
        return cls(tuple(round(v, 2) for v in (state.x, state.y, state.yaw)),
                   tuple(needs.to_dict().items()), tuple(rows))

    def query(self, command):
        if not isinstance(command, str) or len(command) > 80:
            return "invalid", {"fehler": "Ungültiger Befehl"}
        cmd = command.strip().casefold()
        if cmd == "position":
            return cmd, dict(zip(("x", "y", "blick_grad"), self.pose))
        if cmd == "koerper":
            return cmd, dict(self.needs)
        match = re.fullmatch(r"erinnere ([\w -]{2,60})", cmd)
        if match:
            term = match[1]
            hits = [dict(id=i, tick=t, status=status, text=text)
                    for i,t,status,text in self.memories if term in text.casefold()]
            return "erinnere", {"treffer": hits[:3]}
        return "invalid", {"fehler": "Unbekannter Befehl"}

    def result(self, command):
        name, data = self.query(command)
        return name, json.dumps(data, ensure_ascii=False)
