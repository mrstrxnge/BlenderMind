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
with open(os.path.join(ROOT, "world", "city.json"), encoding="utf-8") as _f:
    CITY = json.load(_f)
SPAWN = CITY["spawn"]


def act(aktion, richtung=0, dauer=1.0, ziel=None, sagen="", denken="Test", notiz="", merk="", motiv="", plan=None):
    return {"denken": denken, "sagen": sagen, "aktion": aktion, "richtung_grad": richtung, "dauer_s": dauer,
            "ziel": ziel, "motiv": motiv, "plan": plan or [], "notiz": notiz, "merk": merk}


FAKE = {
    "actions": [
        act("gehe_nach", 0, 1.0, ziel="blue_ball"),                                   # T1: läuft zum blauen Ball (kommt an)
        act("warten", 0, 0.5, merk="Der rote Ball ist schön.", sagen="Schön hier."),  # T2: erkenntnis + sagen
        act("drehen", 90, 0.5),                                                        # T3
        act("gehen", 180, 0.5, notiz="Ein Stück zurück"),                              # T4: notiz
    ],
    "reflection": {
        "zusammenfassung": "Ich habe den roten Ball gefunden und mich hier ein bisschen umgesehen.",
        "mag_neu": ["roter Ball"], "mag_nicht_neu": [], "eigenschaft": "gemütlich",
        "interessen": ["den Hof erkunden"], "vorhaben": ["Den Ball wiederfinden"], "selbstbild": "",
    },
    "handoff": {
        "stand": "Ich stehe beim roten Ball und schaue mich um.",
        "ereignisse": ["Ich bin zum roten Ball gelaufen."],
        "entwicklungen": [], "entscheidungen": [], "aufgaben": ["Den Hof weiter erkunden"],
        "fakten": ["Der rote Ball liegt im Norden."],
        "remarkable_neu": ["Zum ersten Mal den roten Ball aus der Nähe gesehen."],
        "zusammenfassen": [], "veraltet": [], "beziehungen": [],
    },
}


def run_live(mind_dir, run_dir, fake_path, extra=None, timeout=120, autopilot=False):
    extra = list(extra or [])
    if not autopilot:
        extra.append("--no-autopilot")
    cmd = [BLENDER, "-b", "--python-exit-code", "1", WORLD, "-P", LIVE, "--",
           "--mind-dir", mind_dir, "--run-dir", run_dir, "--fake-brain", fake_path,
           "--min-tick-s", "0.05"] + extra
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
        self.assertEqual([l["action"]["aktion"] for l in logs], ["gehe_nach", "warten", "drehen", "gehen"])
        self.assertIn("angekommen", logs[0]["result"]["message"])
        self.assertTrue(all(not l["warnings"] for l in logs))
        self.assertGreaterEqual(logs[1]["boredom"], logs[0]["boredom"])   # Warten nach der Ankunft: Langeweile steigt leicht
        self.assertTrue(all(0.0 <= l["boredom"] <= 100.0 for l in logs))
        # world.json: Tick 4, Bälle nur mit Koordinaten (kein held/support mehr)
        wj = read_json(os.path.join(self.mind_dir, "world.json"))
        self.assertEqual(wj["tick"], 4)
        self.assertNotIn("held", wj)
        self.assertEqual(set(wj["balls"]["red_ball"].keys()), {"x", "y", "z"})
        # memory: erlebnis (neue Zelle), erkenntnis (merk), reflexion
        mem = read_lines(os.path.join(self.mind_dir, "memory.jsonl"))
        arts = [m["art"] for m in mem]
        self.assertIn("erlebnis", arts)
        self.assertIn("erkenntnis", arts)
        self.assertIn("reflexion", arts)
        self.assertTrue(any(m["text"] == "Der rote Ball ist schön." for m in mem))
        self.assertTrue(all(isinstance(m.get("id"), int) for m in mem))
        # self.json: Reflexion gemergt
        sd = read_json(os.path.join(self.mind_dir, "self.json"))
        self.assertEqual(sd["mag"], ["roter Ball"])
        self.assertIn("gemütlich", sd["eigenschaften"])
        self.assertEqual(sd["vorhaben"], ["Den Ball wiederfinden"])
        # Handoff beim Beenden geschrieben + remarkable
        h = read_json(os.path.join(self.mind_dir, "handoff.json"))
        self.assertEqual(h["tick"], 4)
        self.assertTrue(h["stand"].startswith("Ich stehe beim roten Ball"))
        self.assertEqual(h["aufgaben"], ["Den Hof weiter erkunden"])
        self.assertTrue(os.path.exists(os.path.join(self.mind_dir, "handoffs", "handoff_00004.json")))
        rem = read_lines(os.path.join(self.mind_dir, "remarkable.jsonl"))
        self.assertEqual(rem[0]["text"], "Zum ersten Mal den roten Ball aus der Nähe gesehen.")
        # Frames, current, live.json, live_log
        frames = sorted(f for f in os.listdir(os.path.join(run_dir, "frames")) if f.endswith(".png"))
        self.assertEqual(len(frames), 4)
        self.assertTrue(os.path.exists(os.path.join(run_dir, "current.png")))
        live = read_json(os.path.join(run_dir, "live.json"))
        self.assertEqual(live["tick"], 4)
        self.assertNotIn("held", live)
        for k in ("x", "y", "yaw", "balls", "door_open", "boredom", "aktion", "ts", "pause"):
            self.assertIn(k, live)
        evts = read_lines(os.path.join(run_dir, "live_log.jsonl"))
        kinds = {e.get("evt") for e in evts}
        self.assertIn("tick", kinds)
        self.assertIn("start", kinds)
        self.assertIn("handoff", kinds)
        self.assertTrue(any(e.get("evt") == "tick" and e.get("render_ms", 0) > 0 for e in evts))
        # state_text des ersten Ticks: Selbst, Blickfeld, Langeweile; keine Greif-Zeilen mehr
        st0 = logs[0]["state_text"]
        self.assertIn("Du lebst im Waldlager", st0)
        self.assertIn("Selbstbild:", st0)
        self.assertIn("Langeweile:", st0)
        self.assertIn(f"Tick 1 · Position: (x={SPAWN[0]:.2f}, y={SPAWN[1]:.2f})", st0)
        self.assertIn("Im Blickfeld: ", st0)
        self.assertIn("Notizbuch:", st0)
        self.assertNotIn("Greifreichweite", st0)
        self.assertNotIn("Getragen:", st0)

    def test_restart_continues(self):
        run1 = os.path.join(self.tmp, "run1")
        p1 = run_live(self.mind_dir, run1, self.fake_path, ["--test-ticks", "4"])
        self.assertEqual(p1.returncode, 0, p1.stdout[-800:])
        wj = read_json(os.path.join(self.mind_dir, "world.json"))
        fake2 = os.path.join(self.tmp, "fake2.json")
        with open(fake2, "w", encoding="utf-8") as f:
            json.dump({"actions": [act("warten"), act("warten")]}, f)
        run2 = os.path.join(self.tmp, "run2")
        p2 = run_live(self.mind_dir, run2, fake2, ["--test-ticks", "2"])
        self.assertEqual(p2.returncode, 0, p2.stdout[-800:])
        logs = read_lines(os.path.join(run2, "log.jsonl"))
        self.assertEqual([l["tick"] for l in logs], [5, 6])           # Tick-Zähler läuft weiter
        st = logs[0]["state_text"]
        self.assertIn(f"Position: (x={wj['x']:.2f}, y={wj['y']:.2f})", st)   # Position aus world.json wiederhergestellt
        self.assertIn("Erinnerung:", st)                              # Erinnerungen wieder da
        self.assertIn("Der rote Ball ist schön.", st)
        self.assertIn("magst: roter Ball", st)                        # Selbstbild aus self.json
        self.assertIn("Vorhaben: Den Ball wiederfinden", st)
        self.assertIn("Dein Stand (Handoff von Tick 4): Ich stehe beim roten Ball", st)   # Handoff im Kontext
        self.assertIn("Unverlierbar: ", st)                           # Remarkable-Memory geladen
        self.assertIn("Notizbuch:", st)
        self.assertNotIn("Getragen:", st)
        meta2 = read_json(os.path.join(run2, "meta.json"))
        self.assertEqual(meta2["ticks"], 6)
        self.assertEqual(meta2["ticks_dieser_lauf"], 2)

    def test_handoff_cycle_with_remarkable(self):
        fake3 = os.path.join(self.tmp, "fake3.json")
        blob = dict(FAKE)
        blob["actions"] = [act("gehe_nach", 0, 1.0, ziel="tisch"), act("warten"), act("warten")]
        with open(fake3, "w", encoding="utf-8") as f:
            json.dump(blob, f)
        run_dir = os.path.join(self.tmp, "run_h")
        p = run_live(self.mind_dir, run_dir, fake3, ["--test-ticks", "3", "--handoff-every", "1"])
        self.assertEqual(p.returncode, 0, p.stdout[-1200:])
        h = read_json(os.path.join(self.mind_dir, "handoff.json"))
        self.assertEqual(h["stand"], FAKE["handoff"]["stand"])
        hs = os.listdir(os.path.join(self.mind_dir, "handoffs"))
        self.assertGreaterEqual(len(hs), 2)                            # laufender + finaler Handoff
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        all_st = "\n".join(l["state_text"] for l in logs)
        self.assertIn("Dein Stand (Handoff von Tick", all_st)          # Handoff im späteren Zustandstext
        self.assertIn("Unverlierbar: Zum ersten Mal den roten Ball", all_st)
        evts = read_lines(os.path.join(run_dir, "live_log.jsonl"))
        self.assertTrue(any(e.get("evt") == "handoff" for e in evts))

    def test_chat_message_reaches_state_and_answer(self):
        os.makedirs(self.mind_dir, exist_ok=True)
        with open(os.path.join(self.mind_dir, "chat_in.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"t": "2026-12-24T16:00:00", "text": "Hallo, wie geht es dir?"}, ensure_ascii=False) + "\n")
        fake = os.path.join(self.tmp, "fake_chat.json")
        with open(fake, "w", encoding="utf-8") as f:
            json.dump({"actions": [act("warten", sagen="Mir geht es gut, danke!"), act("warten", sagen="Alles klar.")]}, f)
        run_dir = os.path.join(self.tmp, "run_chat")
        p = run_live(self.mind_dir, run_dir, fake, ["--test-ticks", "2"])
        self.assertEqual(p.returncode, 0, p.stdout[-800:])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertEqual(len(logs), 2)
        self.assertIn("Beobachter sagt: „Hallo, wie geht es dir?“", logs[0]["state_text"])
        self.assertTrue(logs[0]["chat_antwort"])
        chat = read_lines(os.path.join(self.mind_dir, "chat.jsonl"))
        self.assertEqual([c["von"] for c in chat], ["beobachter", "wesen"])
        self.assertEqual(chat[1]["text"], "Mir geht es gut, danke!")
        self.assertIn("Chatverlauf (zuletzt): Beobachter: Hallo, wie geht es dir? · Ich: Mir geht es gut, danke!",
                      logs[1]["state_text"])                           # Verlauf im nächsten Kontext
        mem = read_lines(os.path.join(self.mind_dir, "memory.jsonl"))
        self.assertGreaterEqual(sum(1 for m in mem if m["art"] == "gespraech"), 2)
        self.assertFalse(os.path.exists(os.path.join(self.mind_dir, "chat_in.jsonl.tmp")))

    def test_observer_visible_in_state(self):
        run_dir = os.path.join(self.tmp, "run_obs")
        os.makedirs(run_dir, exist_ok=True)
        with open(os.path.join(run_dir, "observer.json"), "w", encoding="utf-8") as f:
            json.dump({"x": SPAWN[0], "y": SPAWN[1] + 1.5, "yaw": 180.0, "t": time.time()}, f)
        p = run_live(self.mind_dir, run_dir, self.fake_path, ["--test-ticks", "1"])
        self.assertEqual(p.returncode, 0, p.stdout[-800:])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertIn("Beobachter (zweiter Charakter, orange): 1.5 m vor dir.", logs[0]["state_text"])
        self.assertNotIn("Traceback", (p.stdout or "") + (p.stderr or ""))

    def test_pino_queue_and_autopilot(self):
        """Plan-Zug kommt ohne Modellaufruf dran; danach ruht der Autopilot (kein Modell)."""
        fake = os.path.join(self.tmp, "fake_pino.json")
        blob = {"actions": [
            act("warten", 0, 0.5, sagen="", denken="Ich ruh mich kurz aus.",
                plan=[{"aktion": "warten", "richtung_grad": 0, "dauer_s": 0.5, "ziel": None, "motiv": ""}]),
        ]}
        with open(fake, "w", encoding="utf-8") as f:
            json.dump(blob, f)
        run_dir = os.path.join(self.tmp, "run_pino")
        p = run_live(self.mind_dir, run_dir, fake, ["--test-ticks", "4"], autopilot=True)
        self.assertEqual(p.returncode, 0, p.stdout[-1500:] + p.stderr[-1500:])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertEqual([l["action"]["aktion"] for l in logs], ["warten", "warten", "warten", "warten"])
        self.assertEqual([l["quelle"] for l in logs], ["modell", "queue", "autopilot", "autopilot"])
        self.assertIn("beduerfnisse", logs[0])
        self.assertEqual(set(logs[0]["beduerfnisse"]), {"muedigkeit", "neugier", "gesellschaft", "ausdruck", "ruhe"})
        st = logs[0]["state_text"]
        self.assertIn("Bedürfnisse: ", st)
        self.assertIn("stärkster Drang:", st)
        self.assertIn("Angebot: ", st)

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
