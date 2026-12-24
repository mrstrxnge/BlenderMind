"""One local SQLite journal per mind. Immutable inputs and replayable snapshots."""
import json
import sqlite3
import time
from pathlib import Path
from .cognition import initial, reduce_event


class Journal:
    @classmethod
    def reader(cls,path,world,agent="local"):
        obj = cls.__new__(cls)
        obj.key = json.dumps([world,agent])
        obj.db = sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)
        return obj

    def __init__(self, path, world, agent="local"):
        self.key = json.dumps([world, agent])
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, stream TEXT, tick INTEGER,
            payload TEXT, stamp REAL, UNIQUE(stream,tick));
        CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY, stream TEXT, state TEXT);
        CREATE INDEX IF NOT EXISTS snap_idx ON snapshots(stream,id);
        CREATE TABLE IF NOT EXISTS legacy(name TEXT PRIMARY KEY, data BLOB);
        """)
        if str(path) != ":memory:" and agent == "local":
            with self.db:
                for name in ("self.json","world.json","memory.jsonl","chat.jsonl"):
                    p = Path(path).parent/name
                    if p.exists() and not self.db.execute("SELECT 1 FROM legacy WHERE name=?", (name,)).fetchone():
                        self.db.execute("INSERT INTO legacy VALUES (?,?)", (name,p.read_bytes()))
        self.state = self.replay()

    def replay(self, until=2**63-1):
        row = self.db.execute("SELECT id,state FROM snapshots WHERE stream=? AND id<=? ORDER BY id DESC LIMIT 1",
                              (self.key,until)).fetchone()
        start, s = (row[0],json.loads(row[1])) if row else (0,initial())
        for data, in self.db.execute("SELECT payload FROM events WHERE stream=? AND id>? AND id<=? ORDER BY id",
                                     (self.key,start,until)):
            reduce_event(s,json.loads(data))
        return s

    def append(self, event):
        with self.db:
            row = self.db.execute("INSERT OR IGNORE INTO events(stream,tick,payload,stamp) VALUES(?,?,?,?)",
                                  (self.key,event.get("tick"),json.dumps(event,allow_nan=False),time.time()))
            if row.rowcount == 0:
                return False
            reduce_event(self.state,event)
            if self.state["events"] % 100 == 0:
                self.db.execute("INSERT INTO snapshots VALUES(?,?,?)",
                                (row.lastrowid,self.key,json.dumps(self.state)))
        return True

    def offline(self, now):
        stamp = self.db.execute("SELECT max(stamp) FROM events WHERE stream=?", (self.key,)).fetchone()[0]
        seconds = min(43200,max(0,now-stamp)) if stamp else 0
        if seconds:
            self.append(dict(type="offline", dt=seconds))
        return seconds

    def biography(self, until=2**63-1):
        day = None
        elapsed = 0.
        for i,payload in self.db.execute("SELECT id,payload FROM events WHERE stream=? AND id<=? ORDER BY id",
                                         (self.key,until)):
            e = json.loads(payload)
            elapsed += e["dt"]
            current = int(elapsed//86400)+1
            if current != day:
                if day is None or (current-1)//7 != (day-1)//7:
                    yield f"# Woche {(current-1)//7+1}"
                day = current
                yield f"## Tag {day}"
            if e.get("status") == "arrived":
                yield f'[{i}] Tick {e["tick"]}: Ankunft bei {e["pose"][:2]}'
            if e.get("status") == "aborted":
                yield f'[{i}] Tick {e["tick"]}: Ziel {e["target"]} aufgegeben.'
            if e.get("type") == "offline":
                yield f'[{i}] Simulierte Ruhezeit {e["dt"]:.1f} s.'
            for key in e.get("missing",[]):
                yield f'[{i}] Objekt {key!r} am bekannten Ort nicht mehr sichtbar.'
