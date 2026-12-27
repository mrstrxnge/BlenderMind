"""Local protocol. Optional external process hosts reducer, journal and forecasting."""
import json
import subprocess
import sys
from .cognition import forecast
from . import episodic, motivation
from .journal import Journal


NOTE_LIMIT = 4096
PATH_BYTES = 65536


class Mind:
    def __init__(self, path, world, name="local"):
        self.log = Journal(path,world,name)

    def call(self, kind, **data):
        s = self.log.state
        if kind in ("note_history", "append_note"):
            db = self.log.db
            key = (self.log.key, data["pack"])
            with db:
                db.execute("""CREATE TABLE IF NOT EXISTS live_notes(
                    stream TEXT, pack TEXT, tick INTEGER, note TEXT,
                    PRIMARY KEY(stream,pack,tick))""")
                if kind == "append_note":
                    note = data["note"]
                    if isinstance(note, str) and note.strip() and len(note) <= 1500:
                        # Keep all existing versions. Bound additional writes per stream and map.
                        added = db.execute("""INSERT OR IGNORE INTO live_notes
                            SELECT ?,?,?,? WHERE NOT EXISTS (
                                SELECT 1 FROM live_notes WHERE stream=? AND pack=? LIMIT 1 OFFSET ?)""",
                                           (*key, data["tick"], note, *key, NOTE_LIMIT - 1))
                        if not added.rowcount and not db.execute(
                                "SELECT 1 FROM live_notes WHERE stream=? AND pack=? AND tick=?",
                                (*key, data["tick"])).fetchone():
                            return "full"
                    return
                return db.execute("""SELECT tick,note FROM live_notes WHERE stream=? AND pack=? AND length(CAST(note AS BLOB))<=6000
                                     ORDER BY tick DESC LIMIT 32""", key).fetchall()
        if kind in ("load_paths", "save_paths"):
            # Separate from the predictive reducer, whose step is emitted at start.
            db = self.log.db
            key = (self.log.key, data["pack"])
            with db:
                db.execute("""CREATE TABLE IF NOT EXISTS live_paths(
                    stream TEXT, pack TEXT, payload TEXT, PRIMARY KEY(stream,pack))""")
                if kind == "load_paths":
                    row = db.execute("""SELECT CASE WHEN length(CAST(payload AS BLOB)) <= ?
                                        THEN payload ELSE '{}' END FROM live_paths
                                        WHERE stream=? AND pack=?""", (PATH_BYTES, *key)).fetchone()
                    try:
                        if not row:
                            return None
                        saved = json.loads(row[0])
                        return saved if isinstance(saved, dict) else {}
                    except (ValueError, TypeError, RecursionError):
                        return {}
                db.execute("INSERT OR REPLACE INTO live_paths VALUES (?,?,?)",
                           (*key, json.dumps(data["paths"], allow_nan=False)))
                return
        if kind == "recall":
            return episodic.recall(s,data.get("query",""),data.get("xy"))
        if kind == "places":
            return motivation.remembered_places(s,data["tick"],data["pose"])
        if kind == "revisit_score":
            return motivation.revisit_score(s,data["needs"],data["length"])
        if kind == "completed":
            return s.get("completed",[])
        if kind == "restore":
            return {k:s.get(k) for k in ("pose","last_tick","last_needs")}
        if kind == "known":
            return {k:dict(v) for k,v in s["objects"].items()}
        if kind == "sense":
            self.log.append(data["event"])
        elif kind == "predict":
            return forecast(s,data["needs"],data["goal"])
        elif kind == "offline":
            return self.log.offline(data["now"])
        elif kind == "close":
            self.log.db.close()
            return
        elif kind != "inspect":
            raise ValueError(kind)
        question = next((q for q in s["questions"] if q["status"] == "open"), None)
        return dict(question=question, **{k:s[k] for k in ("mood","control","arousal","mental","goal","sleep","focus",
                                   "boredom","confidence","events","changes","seconds","curiosity")})


class Remote:
    def __init__(self, python, path, world, name="local"):
        from pathlib import Path
        self.proc = subprocess.Popen([python,"-u","-m","agent.decision",path,world,name],
                                     cwd=Path(__file__).resolve().parent.parent,
                                     stdin=subprocess.PIPE,stdout=subprocess.PIPE,text=True)
        self.request = 0

    def call(self, kind, **data):
        self.request += 1
        print(json.dumps(["blendermind/1",self.request,kind,data]),file=self.proc.stdin,flush=True)
        line = self.proc.stdout.readline()
        if not line:
            raise RuntimeError("Mind-Prozess beendet")
        i, result = json.loads(line)
        if i != self.request:
            raise ValueError("Wrong request")
        if kind == "close":
            self.proc.stdin.close()
            self.proc.stdout.close()
            self.proc.wait(timeout=5)
        return result


if __name__ == "__main__":
    mind = Mind(*sys.argv[1:])
    for line in sys.stdin:
        version, request, kind, data = json.loads(line)
        if version != "blendermind/1":
            raise ValueError(version)
        print(json.dumps([request,mind.call(kind,**data)]),flush=True)
        if kind == "close":
            break
