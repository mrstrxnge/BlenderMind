"""One local SQLite journal per mind. Immutable inputs and replayable snapshots."""
import json
import math
import sqlite3
import time
from pathlib import Path
from .cognition import initial, reduce_event

# Earlier snapshots may omit another writer’s committed events.
REDUCER_VERSION = 4
EVENT_VERSION = 1


def _number(value):
    return type(value) in (int,float) and math.isfinite(value)


def _vector(value, length):
    return isinstance(value,(list,tuple)) and len(value) == length and all(_number(v) for v in value)


def validate(event):
    """Reject malformed new inputs; historical records remain replayable."""
    if event.get("type") not in ("step","offline"):
        raise ValueError("Unknown event type")
    if not _number(event["dt"]) or event["dt"] < 0:
        raise ValueError("Invalid elapsed time")
    if event["type"] == "offline":
        if event.get("tick") is not None:
            raise ValueError("Offline event must not have a tick")
        return
    if type(event["tick"]) is not int or event["tick"] <= 0:
        raise ValueError("Invalid tick")
    if not _vector(event["pose"],3):
        raise ValueError("Invalid pose")
    need = event["needs"]["muedigkeit"]
    if not _number(need) or not 0 <= need <= 1:
        raise ValueError("Invalid fatigue")
    if not all(isinstance(event[k],str) for k in ("action","source")):
        raise ValueError("Invalid action or source")
    if not isinstance(event["seen"],dict) or not isinstance(event["missing"],list):
        raise ValueError("Invalid observation")
    for key, obj in event["seen"].items():
        if (not isinstance(key,str) or not isinstance(obj,dict)
                or not isinstance(obj.get("name"),str)
                or not _vector([obj.get("x"),obj.get("y")],2)
                or not _number(obj.get("confidence")) or not 0 <= obj["confidence"] <= 1):
            raise ValueError("Invalid observed object")
    if not all(isinstance(key,str) for key in event["missing"]):
        raise ValueError("Invalid missing object ID")
    if not isinstance(event["messages"],list) or not all(
        isinstance(m,(tuple,list)) and len(m)==2 and all(isinstance(v,str) for v in m)
        for m in event["messages"]
    ):
        raise ValueError("Invalid message")
    if type(event["new"]) is not bool:
        raise ValueError("Invalid exploration flag")
    if event.get("status") in ("arrived","aborted") and not _vector(event.get("target"),2):
        raise ValueError("Missing or invalid result target")
    if event.get("target") is not None and not _vector(event["target"],2):
        raise ValueError("Invalid target")


class Journal:
    @classmethod
    def reader(cls,path,world,agent="local"):
        obj = cls.__new__(cls)
        obj.key = json.dumps([world,agent])
        obj.db = sqlite3.connect(Path(path).resolve().as_uri()+"?mode=ro",uri=True)
        return obj

    def __init__(self, path, world, agent="local", *, backup_legacy=True):
        self.key = json.dumps([world, agent])
        self.db = sqlite3.connect(path)
        self.db.executescript("""
        CREATE TABLE IF NOT EXISTS events(id INTEGER PRIMARY KEY, stream TEXT, tick INTEGER,
            payload TEXT, stamp REAL, UNIQUE(stream,tick));
        CREATE TABLE IF NOT EXISTS snapshots(id INTEGER PRIMARY KEY, stream TEXT, state TEXT, version INTEGER DEFAULT 1);
        CREATE INDEX IF NOT EXISTS snap_idx ON snapshots(stream,id);
        CREATE TABLE IF NOT EXISTS legacy(name TEXT PRIMARY KEY, data BLOB);
        """)
        if "version" not in {row[1] for row in self.db.execute("PRAGMA table_info(snapshots)")}:
            self.db.execute("ALTER TABLE snapshots ADD COLUMN version INTEGER DEFAULT 1")
        if (backup_legacy and str(path) != ":memory:" and agent == "local"
                and not self.db.execute("SELECT 1 FROM sqlite_master WHERE name='origin'").fetchone()):
            with self.db:
                for name in ("self.json","world.json","memory.jsonl","chat.jsonl"):
                    p = Path(path).parent/name
                    if p.exists() and not self.db.execute("SELECT 1 FROM legacy WHERE name=?", (name,)).fetchone():
                        self.db.execute("INSERT INTO legacy VALUES (?,?)", (name,p.read_bytes()))
        self._version = self.db.execute("PRAGMA data_version").fetchone()[0]
        self.state = self.replay()

    def replay(self, until=2**63-1, *, use_snapshots=True):
        columns = {row[1] for row in self.db.execute("PRAGMA table_info(snapshots)")}
        row = None
        if use_snapshots and "version" in columns:
            row = self.db.execute("SELECT id,state FROM snapshots WHERE stream=? AND id<=? AND version=? ORDER BY id DESC LIMIT 1",
                                  (self.key,until,REDUCER_VERSION)).fetchone()
        start, s = (row[0],json.loads(row[1])) if row else (0,initial())
        for event_id,data in self.db.execute("SELECT id,payload FROM events WHERE stream=? AND id>? AND id<=? ORDER BY id",
                                     (self.key,start,until)):
            reduce_event(s,dict(json.loads(data),event_id=event_id))
        return s

    def append(self, event):
        validate(event)
        # Normalize through JSON so live and replay use identical lists and values.
        payload = json.dumps(dict(event,schema_version=EVENT_VERSION),allow_nan=False)
        event = json.loads(payload)
        try:
            with self.db:
                self.db.execute("BEGIN IMMEDIATE")
                # Another connection may have committed since this instance loaded.
                # Check under the write lock so replay and the next insert agree.
                version = self.db.execute("PRAGMA data_version").fetchone()[0]
                if version != self._version:
                    self.state = self.replay()
                    self._version = version
                tick = event.get("tick")
                if tick is not None:
                    if self.db.execute("SELECT 1 FROM events WHERE stream=? AND tick=?",
                                       (self.key,tick)).fetchone():
                        return False
                    last = self.db.execute("SELECT max(tick) FROM events WHERE stream=?",
                                           (self.key,)).fetchone()[0]
                    if last is not None and tick < last:
                        raise ValueError("Out-of-order tick")
                row = self.db.execute("INSERT INTO events(stream,tick,payload,stamp) VALUES(?,?,?,?)",
                                      (self.key,tick,payload,time.time()))
                reduce_event(self.state,dict(event,event_id=row.lastrowid))
                if self.state["events"] % 100 == 0:
                    self.db.execute("INSERT INTO snapshots(id,stream,state,version) VALUES(?,?,?,?)",
                                    (row.lastrowid,self.key,json.dumps(self.state),REDUCER_VERSION))
        except Exception:
            self.state = self.replay()
            raise
        return True

    def offline(self, now):
        stamp = self.db.execute("SELECT max(stamp) FROM events WHERE stream=?", (self.key,)).fetchone()[0]
        seconds = min(43200,max(0,now-stamp)) if stamp else 0
        if seconds:
            self.append(dict(type="offline", dt=seconds))
        return seconds

    def fork(self, destination, until):
        """Create a separate journal with only this stream and its evidence through until."""
        destination = Path(destination)
        with destination.open("xb"):
            pass
        world, agent = json.loads(self.key)
        target = Journal(destination,world,agent,backup_legacy=False)
        try:
            with target.db:
                target.db.execute("CREATE TABLE IF NOT EXISTS origin(stream TEXT, event_id INTEGER)")
                last = self.db.execute("SELECT max(id) FROM events WHERE stream=? AND id<=?",
                                       (self.key,until)).fetchone()[0]
                target.db.execute("INSERT INTO origin VALUES(?,?)",(self.key,last or 0))
                target.db.executemany("INSERT INTO events(id,stream,tick,payload,stamp) VALUES(?,?,?,?,?)",
                    self.db.execute("SELECT id,stream,tick,payload,stamp FROM events WHERE stream=? AND id<=? ORDER BY id",
                                    (self.key,until)))
            return target.replay()
        finally:
            target.db.close()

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
