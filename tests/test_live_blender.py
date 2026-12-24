"""Blender-headless-Tests für agent/live.py mit Fake-Brain (kein LLM).

Aufruf: python3 -m unittest tests.test_live_blender -v
"""
import json
import os
import shutil
import subprocess
import tempfile
import time
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLENDER = os.environ.get("BM_BLENDER") or shutil.which("blender") or "/Applications/Blender.app/Contents/MacOS/Blender"
WORLD = os.path.join(ROOT, "world", "world.blend")
LIVE = os.path.join(ROOT, "agent", "live.py")


def act(aktion, richtung=0, dauer=1.0, ziel=None, sagen="", denken="Test", notiz="", merk=""):
    return {"denken": denken, "sagen": sagen, "aktion": aktion, "richtung_grad": richtung, "dauer_s": dauer,
            "ziel": ziel, "notiz": notiz, "merk": merk}


FAKE = {
    "actions": [
        act("gehen", 0, 2.25, notiz="Zum Ball", sagen="Ich gehe zum Ball."),         # (0,-1.5) -> (0,1.2)
        act("greifen", 0, 0.5, ziel="red_ball", sagen="Ich nehme den Ball."),         # Ball in der Hand
        act("warten", 0, 0.5, merk="Der rote Ball fühlt sich gut an.", sagen="Schön hier."),
        act("gehen", 180, 0.5, notiz="Ein Stück zurück"),
    ],
    "reflection": {
        "zusammenfassung": "Ich habe den roten Ball gefunden und mich hier ein bisschen umgesehen.",
        "mag_neu": ["roter Ball"], "mag_nicht_neu": [], "eigenschaft": "gemütlich",
        "interessen": ["den Hof erkunden"], "vorhaben": ["Den Ball wiederfinden"], "selbstbild": "",
    },
}


def run_live(mind_dir, run_dir, fake_path, extra=None, timeout=120):
    cmd = [BLENDER, "-b", "--python-exit-code", "1", WORLD, "-P", LIVE, "--",
           "--mind-dir", mind_dir, "--run-dir", run_dir, "--fake-brain", fake_path,
           "--min-tick-s", "0.05"] + (extra or [])
    return subprocess.run(cmd, capture_output=True, text=True, timeout=timeout)


def read_json(path):
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def read_lines(path):
    with open(path, encoding="utf-8") as f:
        return [json.loads(x) for x in f.read().splitlines() if x.strip()]


class LiveBlenderTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm_live_")
        self.mind_dir = os.path.join(self.tmp, "mind")
        self.fake_path = os.path.join(self.tmp, "fake.json")
        with open(self.fake_path, "w", encoding="utf-8") as f:
            json.dump(FAKE, f)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_live_4_ticks_writes_mind_and_logs(self):
        run_dir = os.path.join(self.tmp, "run1")
        p = run_live(self.mind_dir, run_dir, self.fake_path, ["--test-ticks", "4"])
        self.assertEqual(p.returncode, 0, p.stdout[-1500:] + p.stderr[-1500:])
        meta = read_json(os.path.join(run_dir, "meta.json"))
        self.assertTrue(meta["gestoppt"])
        self.assertEqual(meta["ticks"], 4)
        self.assertEqual(meta["ticks_dieser_lauf"], 4)
        self.assertIsNone(meta["error"])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertEqual(len(logs), 4)
        self.assertEqual([l["action"]["aktion"] for l in logs], ["gehen", "greifen", "warten", "gehen"])
        self.assertTrue(logs[1]["result"]["message"].startswith("roter Ball") or "gegriffen" in logs[1]["result"]["message"])
        self.assertTrue(logs[0]["neue_zelle"])                 # Tick 1: neue Zelle betreten
        self.assertGreaterEqual(logs[0]["neues_objekt"], 1)    # Tick 1: neues Objekt gesehen
        self.assertLessEqual(logs[1]["boredom"], logs[0]["boredom"])   # Interaktion senkt Langeweile
        self.assertAlmostEqual(logs[2]["boredom"], logs[1]["boredom"] + 3.0, places=1)  # Warten: +2, +1
        # world.json: Tick 4, Ball in der Hand, Position nach tick 4 (zurück)
        wj = read_json(os.path.join(self.mind_dir, "world.json"))
        self.assertEqual(wj["tick"], 4)
        self.assertEqual(wj["held"], "red_ball")
        self.assertEqual(wj["balls"]["red_ball"]["support"], "held")
        self.assertAlmostEqual(wj["x"], 0.0, places=2)
        self.assertAlmostEqual(wj["y"], 0.6, places=1)
        self.assertIn("boredom", wj)
        # memory: erlebnis + erkenntnis + reflexion
        mem = read_lines(os.path.join(self.mind_dir, "memory.jsonl"))
        arts = [m["art"] for m in mem]
        self.assertIn("erlebnis", arts)
        self.assertIn("erkenntnis", arts)
        self.assertIn("reflexion", arts)
        self.assertTrue(any("roten Ball gegriffen" in m["text"] for m in mem))
        self.assertTrue(any(m["text"] == "Der rote Ball fühlt sich gut an." for m in mem))
        # self.json: Reflexion gemergt
        sd = read_json(os.path.join(self.mind_dir, "self.json"))
        self.assertEqual(sd["mag"], ["roter Ball"])
        self.assertIn("gemütlich", sd["eigenschaften"])
        self.assertEqual(sd["vorhaben"], ["Den Ball wiederfinden"])
        # Frames, current, live.json, live_log
        frames = sorted(f for f in os.listdir(os.path.join(run_dir, "frames")) if f.endswith(".png"))
        self.assertEqual(len(frames), 4)
        self.assertTrue(os.path.exists(os.path.join(run_dir, "current.png")))
        live = read_json(os.path.join(run_dir, "live.json"))
        self.assertEqual(live["tick"], 4)
        self.assertEqual(live["held"], "red_ball")
        for k in ("x", "y", "yaw", "balls", "door_open", "boredom", "aktion", "ts", "pause"):
            self.assertIn(k, live)
        evts = read_lines(os.path.join(run_dir, "live_log.jsonl"))
        kinds = {e.get("evt") for e in evts}
        self.assertIn("tick", kinds)
        self.assertIn("start", kinds)
        self.assertTrue(any(e.get("evt") == "tick" and e.get("render_ms", 0) > 0 for e in evts))
        # state_text des ersten Ticks enthält Selbst/Langeweile/Blick
        st0 = logs[0]["state_text"]
        self.assertIn("Du lebst im Hof", st0)
        self.assertIn("Selbstbild:", st0)
        self.assertIn("Langeweile:", st0)
        self.assertIn("Tick 1 · Position: (x=0.00, y=-1.50)", st0)

    def test_restart_continues(self):
        run1 = os.path.join(self.tmp, "run1")
        p1 = run_live(self.mind_dir, run1, self.fake_path, ["--test-ticks", "4"])
        self.assertEqual(p1.returncode, 0, p1.stdout[-800:])
        fake2 = os.path.join(self.tmp, "fake2.json")
        with open(fake2, "w", encoding="utf-8") as f:
            json.dump({"actions": [act("warten"), act("warten")]}, f)
        run2 = os.path.join(self.tmp, "run2")
        p2 = run_live(self.mind_dir, run2, fake2, ["--test-ticks", "2"])
        self.assertEqual(p2.returncode, 0, p2.stdout[-800:])
        logs = read_lines(os.path.join(run2, "log.jsonl"))
        self.assertEqual([l["tick"] for l in logs], [5, 6])           # Tick-Zähler läuft weiter
        st = logs[0]["state_text"]
        self.assertIn("Position: (x=0.00, y=0.60)", st)               # Position aus world.json wiederhergestellt
        self.assertIn("Getragen: roter Ball", st)                     # Ball noch in der Hand
        self.assertIn("Erinnerung:", st)                              # Erinnerungen wieder da
        self.assertIn("Der rote Ball fühlt sich gut an.", st)
        self.assertIn("magst: roter Ball", st)                        # Selbstbild aus self.json
        self.assertIn("Vorhaben: Den Ball wiederfinden", st)
        meta2 = read_json(os.path.join(run2, "meta.json"))
        self.assertEqual(meta2["ticks"], 6)
        self.assertEqual(meta2["ticks_dieser_lauf"], 2)

    def test_chat_message_reaches_state_and_answer(self):
        os.makedirs(self.mind_dir, exist_ok=True)
        with open(os.path.join(self.mind_dir, "chat_in.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"t": "2026-12-24T16:00:00", "text": "Hallo, wie geht es dir?"}, ensure_ascii=False) + "\n")
        fake = os.path.join(self.tmp, "fake_chat.json")
        with open(fake, "w", encoding="utf-8") as f:
            json.dump({"actions": [act("warten", sagen="Mir geht es gut, danke!")]}, f)
        run_dir = os.path.join(self.tmp, "run_chat")
        p = run_live(self.mind_dir, run_dir, fake, ["--test-ticks", "1"])
        self.assertEqual(p.returncode, 0, p.stdout[-800:])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertEqual(len(logs), 1)
        self.assertIn("Beobachter sagt: „Hallo, wie geht es dir?“", logs[0]["state_text"])
        self.assertTrue(logs[0]["chat_antwort"])
        chat = read_lines(os.path.join(self.mind_dir, "chat.jsonl"))
        self.assertEqual([c["von"] for c in chat], ["beobachter", "wesen"])
        self.assertEqual(chat[1]["text"], "Mir geht es gut, danke!")
        mem = read_lines(os.path.join(self.mind_dir, "memory.jsonl"))
        self.assertGreaterEqual(sum(1 for m in mem if m["art"] == "gespraech"), 2)
        self.assertFalse(os.path.exists(os.path.join(self.mind_dir, "chat_in.jsonl.tmp")))

    def test_observer_visible_in_state(self):
        run_dir = os.path.join(self.tmp, "run_obs")
        os.makedirs(run_dir, exist_ok=True)
        with open(os.path.join(run_dir, "observer.json"), "w", encoding="utf-8") as f:
            json.dump({"x": 0.0, "y": 0.0, "yaw": 0.0, "t": time.time()}, f)
        fake = os.path.join(self.tmp, "fake_obs.json")
        with open(fake, "w", encoding="utf-8") as f:
            json.dump({"actions": [act("warten")]}, f)
        p = run_live(self.mind_dir, run_dir, fake, ["--test-ticks", "1"])
        self.assertEqual(p.returncode, 0, p.stdout[-800:])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertIn("Beobachter (zweiter Charakter, orange): 1.5 m vor dir.", logs[0]["state_text"])
        # keine Blender-Fehler beim Anlegen/Setzen der Beobachter-Figur
        self.assertNotIn("Traceback", (p.stdout or "") + (p.stderr or ""))

    def test_stop_saves_state(self):
        run_dir = os.path.join(self.tmp, "run_stop")
        cmd = [BLENDER, "-b", "--python-exit-code", "1", WORLD, "-P", LIVE, "--",
               "--mind-dir", self.mind_dir, "--run-dir", run_dir, "--fake-brain", self.fake_path,
               "--min-tick-s", "0.05"]
        proc = subprocess.Popen(cmd, stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True)
        live_path = os.path.join(run_dir, "live.json")
        deadline = time.time() + 60
        tick_seen = 0
        while time.time() < deadline:
            try:
                tick_seen = read_json(live_path).get("tick", 0)
                if tick_seen >= 2:
                    break
            except Exception:  # noqa: BLE001
                pass
            time.sleep(0.2)
        with open(os.path.join(run_dir, "CONTROL"), "w", encoding="utf-8") as f:
            f.write("stop\n")
        try:
            out, _ = proc.communicate(timeout=60)
        except subprocess.TimeoutExpired:
            proc.kill()
            out, _ = proc.communicate()
            self.fail("live.py hat auf CONTROL stop nicht reagiert:\n" + (out or "")[-1000:])
        self.assertEqual(proc.returncode, 0, (out or "")[-1200:])
        self.assertGreaterEqual(tick_seen, 2)
        meta = read_json(os.path.join(run_dir, "meta.json"))
        self.assertTrue(meta["gestoppt"])
        self.assertGreaterEqual(meta["ticks"], 2)
        wj = read_json(os.path.join(self.mind_dir, "world.json"))
        self.assertEqual(wj["tick"], meta["ticks"])


if __name__ == "__main__":
    unittest.main(verbosity=2)
