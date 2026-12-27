"""Blender-headless-Tests für agent/live.py mit Fake-Brain (kein LLM) — v6 ohne Objekte/Bälle.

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
WORLD_DIR = os.environ.get("BM_WORLD_DIR") or os.path.join(ROOT, "world")
WORLD = os.path.join(WORLD_DIR, "world.blend")
LIVE = os.path.join(ROOT, "agent", "live.py")
with open(os.path.join(WORLD_DIR, "city.json"), encoding="utf-8") as _f:
    CITY = json.load(_f)
SPAWN = CITY["spawn"]
MAP_NAME = CITY["name"]


def act(aktion, richtung=0, dauer=1.0, sagen="", denken="Test", notiz="", merk="", motiv="", plan=None):
    return {"denken": denken, "sagen": sagen, "aktion": aktion, "richtung_grad": richtung, "dauer_s": dauer,
            "motiv": motiv, "plan": plan or [], "notiz": notiz, "merk": merk}


FAKE = {
    "actions": [
        act("gehen", 0, 1.0, notiz="Ein Stück nach Norden."),                  # T1: läuft los (oder stößt an)
        act("warten", 0, 0.5, merk="Der Bach ist schön.", sagen="Schön hier."),  # T2: erkenntnis + sagen
        act("drehen", 90, 0.5),                                                 # T3
        act("warten", 0, 1.0, notiz="Der Wald ist ruhig."),                     # T4: ruht aus
    ],
    "reflection": {
        "zusammenfassung": "Ich bin ein Stück gelaufen und habe den Wald gesehen.",
        "mag_neu": ["Bach"], "mag_nicht_neu": [], "eigenschaft": "gemütlich",
        "interessen": ["den Bach erkunden"], "vorhaben": ["Noch mehr vom Bach sehen"], "selbstbild": "",
    },
    "handoff": {
        "stand": "Ich stehe am Bach und schaue mich um.",
        "ereignisse": ["Ich bin ein Stück gelaufen."],
        "entwicklungen": [], "entscheidungen": [], "aufgaben": ["Den Bach weiter erkunden"],
        "fakten": ["Der Bach liegt neben dem Dorf."],
        "remarkable_neu": ["Zum ersten Mal den Wald gesehen."],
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
        self.assertEqual([l["action"]["aktion"] for l in logs], ["gehen", "warten", "drehen", "warten"])
        self.assertTrue(all(not l["warnings"] for l in logs))
        self.assertNotIn("ziel", logs[0]["action"])
        self.assertEqual(logs[0]["quelle"], "modell")
        self.assertTrue(all(0.0 <= l["boredom"] <= 100.0 for l in logs))
        # world.json: Tick 4, ohne Bälle/Türen
        wj = read_json(os.path.join(self.mind_dir, "world.json"))
        self.assertEqual(wj["tick"], 4)
        self.assertNotIn("balls", wj)
        self.assertNotIn("held", wj)
        # memory: erkenntnis (merk), reflexion
        mem = read_lines(os.path.join(self.mind_dir, "memory.jsonl"))
        arts = [m["art"] for m in mem]
        self.assertIn("erkenntnis", arts)
        self.assertIn("reflexion", arts)
        self.assertTrue(any(m["text"] == "Der Bach ist schön." for m in mem))
        self.assertTrue(all(isinstance(m.get("id"), int) for m in mem))
        # self.json: Reflexion gemergt, keine seen-Liste mehr
        sd = read_json(os.path.join(self.mind_dir, "self.json"))
        self.assertEqual(sd["mag"], ["Bach"])
        self.assertIn("gemütlich", sd["eigenschaften"])
        self.assertEqual(sd["vorhaben"], ["Noch mehr vom Bach sehen"])
        self.assertNotIn("seen", sd)
        # keine Hobbys/Kunst mehr: kein kunst-Ordner, keine kunst-Zähler
        self.assertFalse(os.path.exists(os.path.join(self.mind_dir, "kunst")))
        self.assertNotIn("kunst", sd)
        self.assertEqual(set(sd["beduerfnisse"].keys()), {"muedigkeit", "neugier", "gesellschaft", "ruhe"})
        # Handoff beim Beenden geschrieben + remarkable
        h = read_json(os.path.join(self.mind_dir, "handoff.json"))
        self.assertEqual(h["tick"], 4)
        self.assertTrue(h["stand"].startswith("Ich stehe am Bach"))
        self.assertEqual(h["aufgaben"], ["Den Bach weiter erkunden"])
        self.assertTrue(os.path.exists(os.path.join(self.mind_dir, "handoffs", "handoff_00004.json")))
        rem = read_lines(os.path.join(self.mind_dir, "remarkable.jsonl"))
        self.assertEqual(rem[0]["text"], "Zum ersten Mal den Wald gesehen.")
        # Frames, current, live.json, live_log
        frames = sorted(f for f in os.listdir(os.path.join(run_dir, "frames")) if f.endswith(".png"))
        self.assertEqual(len(frames), 4)
        self.assertTrue(os.path.exists(os.path.join(run_dir, "current.png")))
        live = read_json(os.path.join(run_dir, "live.json"))
        self.assertEqual(live["tick"], 4)
        for k in ("x", "y", "yaw", "boredom", "aktion", "ts", "pause"):
            self.assertIn(k, live)
        for gone in ("balls", "held", "door_open"):
            self.assertNotIn(gone, live)
        evts = read_lines(os.path.join(run_dir, "live_log.jsonl"))
        kinds = {e.get("evt") for e in evts}
        self.assertIn("tick", kinds)
        self.assertIn("start", kinds)
        self.assertIn("handoff", kinds)
        self.assertIn("klassifiziert", kinds)
        self.assertTrue(any(e.get("evt") == "tick" and e.get("render_ms", 0) > 0 for e in evts))
        # state_text des ersten Ticks: ohne Objektlisten/Blickfeld
        st0 = logs[0]["state_text"]
        self.assertIn(f"Du lebst in {MAP_NAME}", st0)
        self.assertIn("Du siehst dein Kamerabild", st0)
        self.assertNotIn("Selbstbild:", st0)
        self.assertNotIn("neugieriger kleiner Bewohner", st0)
        self.assertNotIn("Langeweile:", st0)
        self.assertNotIn("Bedürfnisse: ", st0)
        self.assertNotIn("Angebot: ", st0)
        self.assertNotIn("Körperzustand:", st0)      # Startwerte alle unter 0,70 → keine Daueranzeige
        self.assertNotIn("Simulation:", st0)
        self.assertIn(f"Tick 1 · Position: (x={SPAWN[0]:.2f}, y={SPAWN[1]:.2f})", st0)
        self.assertIn("Abstände Boden", st0)
        self.assertIn("Notizbuch:", st0)
        for gone in ("Im Blickfeld", "Greifreichweite", "Getragen:", "gehe_nach"):
            self.assertNotIn(gone, st0)
        self.assertIn(logs[0]["stufe"], ("quality", "fast"))
        self.assertEqual(set(logs[0]["beduerfnisse"]), {"muedigkeit", "neugier", "gesellschaft", "ruhe"})

    def test_command_kommen_via_parser(self):
        """Chat-Befehl 'komm zu mir': Parser → Aufgabe → A*-Weg → Statuszeilen im Chat (ohne LLM)."""
        run_dir = os.path.join(self.tmp, "run_cmd")
        os.makedirs(run_dir, exist_ok=True)
        os.makedirs(self.mind_dir, exist_ok=True)
        obs = {"x": SPAWN[0], "y": SPAWN[1] + 6.0, "yaw": 0.0, "t": time.time()}
        with open(os.path.join(run_dir, "observer.json"), "w", encoding="utf-8") as f:
            json.dump(obs, f)
        with open(os.path.join(self.mind_dir, "chat_in.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"text": "komm bitte zu mir", "t": "2026-12-24T22:00:00Z"}) + "\n")
        p = run_live(self.mind_dir, run_dir, self.fake_path, ["--test-ticks", "4"])
        self.assertEqual(p.returncode, 0, p.stdout[-1500:] + p.stderr[-1500:])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertEqual(logs[0]["quelle"], "kommando")
        self.assertEqual(logs[0]["action"]["aktion"], "geh_zu")
        chats = read_lines(os.path.join(self.mind_dir, "chat.jsonl"))
        texts = [c["text"] for c in chats]
        self.assertTrue(any("→ Ich komme zu dir" in t for t in texts), texts)
        self.assertTrue(any(t.startswith("✓") and "angekommen" in t for t in texts), texts)
        # Figur ist beim Beobachter angekommen (≤ 1,5 m)
        wj = read_json(os.path.join(self.mind_dir, "world.json"))
        d = ((wj["x"] - obs["x"]) ** 2 + (wj["y"] - obs["y"]) ** 2) ** 0.5
        self.assertLessEqual(d, 1.5)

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
        self.assertIn("Der Bach ist schön.", st)
        self.assertIn("magst: Bach", st)                              # Selbstbild aus self.json
        self.assertIn("Vorhaben: Noch mehr vom Bach sehen", st)
        self.assertIn("Dein Stand (Handoff von Tick 4): Ich stehe am Bach", st)   # Handoff im Kontext
        self.assertIn("Unverlierbar: ", st)                           # Remarkable-Memory geladen
        self.assertIn("Notizbuch:", st)
        self.assertNotIn("Getragen:", st)
        # DELTA: zweiter Tick schickt unveränderte Kontextblöcke nicht erneut
        self.assertIn("unverändert", logs[1]["state_text"])
        self.assertNotIn("Dein Stand (Handoff von Tick 4)", logs[1]["state_text"])
        meta2 = read_json(os.path.join(run2, "meta.json"))
        self.assertEqual(meta2["ticks"], 6)
        self.assertEqual(meta2["ticks_dieser_lauf"], 2)

    def test_handoff_cycle_with_remarkable(self):
        fake3 = os.path.join(self.tmp, "fake3.json")
        blob = dict(FAKE)
        blob["actions"] = [act("gehen", 0, 1.0), act("warten"), act("warten")]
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
        self.assertIn("Unverlierbar: Zum ersten Mal den Wald", all_st)
        evts = read_lines(os.path.join(run_dir, "live_log.jsonl"))
        self.assertTrue(any(e.get("evt") == "handoff" for e in evts))

    def test_phase1_telemetry_chat_gate_loop_audit_summary(self):
        """Phase 1: Telemetriedateien, ChatGate-Protokoll, Herkunft, Run-Summary — ohne Verhaltensänderung."""
        os.makedirs(self.mind_dir, exist_ok=True)
        with open(os.path.join(self.mind_dir, "chat_in.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps({"t": "2026-12-25T16:00:00", "text": "Hallo, wie geht es dir?"}, ensure_ascii=False) + "\n")
        fake = os.path.join(self.tmp, "fake_p1.json")
        with open(fake, "w", encoding="utf-8") as f:
            json.dump({"actions": [act("warten", sagen="Hallo!"),
                                   act("warten", sagen="Mir geht es gut, danke!", merk="Der Bach ist schön.")]}, f)
        run_dir = os.path.join(self.tmp, "run_p1")
        p = run_live(self.mind_dir, run_dir, fake, ["--test-ticks", "2"])
        self.assertEqual(p.returncode, 0, p.stdout[-1500:] + p.stderr[-1500:])
        # Policy-Snapshot
        snap = read_json(os.path.join(run_dir, "policy_snapshot.json"))
        self.assertEqual(snap["preset"], "baseline")
        self.assertEqual(len(snap["sha256"]), 16)
        self.assertTrue(snap["policy"]["context_audit"]["enabled"])
        # Log-Einträge: Audit-Kurzform + ChatGate-Events
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertEqual(len(logs), 2)
        self.assertTrue(all(l.get("ctx_audit") for l in logs))
        self.assertEqual(logs[0]["ctx_audit"]["total_chars"], len(logs[0]["state_text"]))
        self.assertIn("chars/4", logs[0]["ctx_audit"]["token_estimate_method"])
        # Kontext-Audit: 2 Zeilen, Schätzung gekennzeichnet
        audits = read_lines(os.path.join(run_dir, "context_audit.jsonl"))
        self.assertEqual(len(audits), 2)
        for a in audits:
            self.assertIn("chars/4", a["token_estimate_method"])
            self.assertIn("memory", a["section_tokens_est"])
            self.assertIsInstance(a["memory_ids_served"], list)
        # Loop-Ereignisse: merk (Selbstaussage) + Reflexion wurden beobachtet, Klassifikation gültig
        loops = read_lines(os.path.join(run_dir, "loop_events.jsonl"))
        self.assertGreaterEqual(len(loops), 1)
        allowed = {"opening_loop", "echo_loop", "theme_fixation", "legit_repeat", "normal"}
        self.assertTrue(all(l["classification"] in allowed for l in loops))
        # ChatGate: „Hallo!“ ist eine vollwertige Antwort und wird sofort veröffentlicht (kein Filter)
        gates = read_lines(os.path.join(run_dir, "chat_gate.jsonl"))
        pub = [g for g in gates if g["action"] == "published"]
        self.assertEqual(len(pub), 1)
        self.assertEqual(pub[0]["original"], "Hallo!")
        self.assertEqual(pub[0]["published"], "Hallo!")
        self.assertEqual(pub[0]["kind"], "greeting")
        self.assertEqual(pub[0]["retries"], 0)
        self.assertTrue(pub[0]["pending_prompt"].startswith("Hallo, wie geht es dir?"))
        # Herkunftsmetadaten in memory.jsonl (neu geschrieben: legacy_inferred False)
        mem = read_lines(os.path.join(self.mind_dir, "memory.jsonl"))
        self.assertTrue(all(m.get("origin") in ("world", "action_result", "statement_other", "statement_self",
                                                 "hypothesis", "reflection", "summary", "perception", "unknown")
                            for m in mem))
        self.assertTrue(all(m.get("legacy_inferred") is False for m in mem))
        merk = next(m for m in mem if m["text"] == "Der Bach ist schön.")
        self.assertEqual(merk["origin"], "hypothesis")
        self.assertEqual(merk["epistemic_status"], "hypothesized")
        self.assertEqual(merk["evidence_refs"], [])
        # Chat liegt nur im Chatarchiv (Phase 2D), mit Modell-Metadatum aus dem Runtime-Kontext
        chat = read_lines(os.path.join(self.mind_dir, "chat.jsonl"))
        self.assertIn("Hallo!", [c["text"] for c in chat if c["von"] == "wesen"])
        self.assertEqual([m for m in mem if m["art"] == "gespraech"], [])
        # Run-Summary am Ende
        summ = read_json(os.path.join(run_dir, "run_summary.json"))
        self.assertEqual(summ["ticks"]["total"], 2)
        self.assertEqual(summ["ticks"]["chat_antworten"], 1)
        self.assertEqual(summ["context_audit"]["n"], 2)
        self.assertEqual(summ["chat_gate"]["published"], 1)
        self.assertEqual(summ["chat_gate"]["discarded_attempts"], 0)
        self.assertEqual(summ["chat_gate"]["kinds"].get("greeting"), 1)
        self.assertEqual(summ["loops"]["counts"]["observed"], len(loops))
        self.assertEqual(summ["memory"]["inventory"]["origins"].get("hypothesis"), 1)
        self.assertEqual(summ["policy"]["preset"], "baseline")
        self.assertEqual(summ["policy"]["sha256"], snap["sha256"])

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
        self.assertIn("Wahrgenommene Worte: „Hallo, wie geht es dir?“", logs[0]["state_text"])
        self.assertTrue(logs[0]["chat_antwort"])
        chat = read_lines(os.path.join(self.mind_dir, "chat.jsonl"))
        self.assertEqual([c["von"] for c in chat], ["beobachter", "wesen"])
        self.assertEqual(chat[1]["text"], "Mir geht es gut, danke!")
        self.assertIn("Chatverlauf (zuletzt): Empfangen: Hallo, wie geht es dir? · Ich: Mir geht es gut, danke!",
                      logs[1]["state_text"])                           # Verlauf im nächsten Kontext
        mem = read_lines(os.path.join(self.mind_dir, "memory.jsonl"))
        # Phase 2D: Chat entkoppelt — keine gespraech-Einträge mehr im Gedächtnis (rohes Gespräch in chat.jsonl)
        self.assertEqual(sum(1 for m in mem if m["art"] == "gespraech"), 0)
        self.assertFalse(os.path.exists(os.path.join(self.mind_dir, "chat_in.jsonl.tmp")))

    def test_two_questions_have_distinct_requests_and_replies(self):
        os.makedirs(self.mind_dir)
        questions = ["Warum die Windmühle?", "Was bedrückt dich?"]
        with open(os.path.join(self.mind_dir, "chat_in.jsonl"), "w", encoding="utf-8") as f:
            for q in questions:
                f.write(json.dumps({"text": q}) + "\n")
        with open(self.fake_path, "w", encoding="utf-8") as f:
            json.dump({"actions": [act("warten", sagen=t) for t in
                                   ["Ich mag den Wind.", "Mich bedrückt gerade nichts.", "Hihi!"]]}, f)
        run = os.path.join(self.tmp, "paired")
        result = run_live(self.mind_dir, run, self.fake_path, ["--test-ticks", "3"])
        self.assertEqual(result.returncode, 0, result.stdout[-1500:])
        logs = read_lines(os.path.join(run, "log.jsonl"))
        self.assertNotIn(questions[1], logs[0]["state_text"])
        for row, q in zip(logs, questions):
            self.assertTrue(row["state_text"].endswith("Wahrgenommene Worte: „" + q + "“"))
            self.assertEqual(row["state_text"].count(q), 1)
        events = read_lines(os.path.join(run, "diagnostics.jsonl"))
        ids = [e["message_id"] for e in events if e["event"] == "received"]
        self.assertEqual(len(set(ids)), 2)
        self.assertEqual(ids, [e["message_id"] for e in events if e["event"] == "published"])
        self.assertEqual(ids, [r["message_id"] for r in logs[:2]])
        self.assertEqual([r["request_id"] for r in logs[:2]],
                         [e["request_id"] for e in events if e["event"] == "published"])
        self.assertIn("free_speech", [e["stream"] for e in read_lines(os.path.join(run, "loop_events.jsonl"))])
        self.assertEqual(read_json(os.path.join(run, "run_summary.json"))["phase"], "complete")

    def test_observer_not_identified_in_state(self):
        run_dir = os.path.join(self.tmp, "run_obs")
        os.makedirs(run_dir, exist_ok=True)
        with open(os.path.join(run_dir, "observer.json"), "w", encoding="utf-8") as f:
            json.dump({"x": SPAWN[0], "y": SPAWN[1] + 1.5, "yaw": 180.0, "t": time.time()}, f)
        p = run_live(self.mind_dir, run_dir, self.fake_path, ["--test-ticks", "1"])
        self.assertEqual(p.returncode, 0, p.stdout[-800:])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        for hint in ("Beobachter", "zweiter Charakter", "orange", "1.5 m vor dir", "observer"):
            self.assertNotIn(hint, logs[0]["state_text"])
        self.assertNotIn("Traceback", (p.stdout or "") + (p.stderr or ""))

    def test_pino_queue_and_autopilot(self):
        """Plan-Zug kommt ohne Modellaufruf dran; danach ruht der Autopilot (kein Modell)."""
        fake = os.path.join(self.tmp, "fake_pino.json")
        blob = {"actions": [
            act("warten", 0, 0.5, sagen="", denken="Ich ruh mich kurz aus.",
                plan=[{"aktion": "warten", "richtung_grad": 0, "dauer_s": 0.5, "motiv": ""}]),
        ]}
        with open(fake, "w", encoding="utf-8") as f:
            json.dump(blob, f)
        os.makedirs(self.mind_dir, exist_ok=True)
        with open(os.path.join(self.mind_dir, "self.json"), "w", encoding="utf-8") as f:
            json.dump({"beduerfnisse": {"muedigkeit": .95}}, f)
        run_dir = os.path.join(self.tmp, "run_pino")
        p = run_live(self.mind_dir, run_dir, fake, ["--test-ticks", "4"], autopilot=True)
        self.assertEqual(p.returncode, 0, p.stdout[-1500:] + p.stderr[-1500:])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertEqual([l["action"]["aktion"] for l in logs], ["warten", "warten", "warten", "warten"])
        self.assertEqual([l["quelle"] for l in logs], ["modell", "queue", "autopilot", "autopilot"])
        self.assertEqual([e["decision"]["owner"] for e in logs], ["model", "model", "local", "local"])
        self.assertEqual(logs[1]["decision"]["stage"], "continue")
        self.assertEqual(logs[2]["decision"]["reason"], "forced_rest")
        self.assertIn("beduerfnisse", logs[0])
        self.assertEqual(set(logs[0]["beduerfnisse"]), {"muedigkeit", "neugier", "gesellschaft", "ruhe"})
        st = logs[0]["state_text"]
        self.assertNotIn("Bedürfnisse: ", st)
        self.assertNotIn("stärkster Drang:", st)
        self.assertNotIn("Angebot: ", st)
        self.assertIn("Körperzustand: Müdigkeit 0.95", st)   # nur starke Körpersignale, neutral, ohne Drang

    def test_autonomous_exploration(self):
        os.makedirs(self.mind_dir, exist_ok=True)
        with open(os.path.join(self.mind_dir, "self.json"), "w", encoding="utf-8") as f:
            json.dump({"beduerfnisse": {"neugier": 1.0}}, f)
        run_dir = os.path.join(self.tmp, "explore")
        p = run_live(self.mind_dir, run_dir, self.fake_path, ["--test-ticks", "4"], autopilot=True)
        self.assertEqual(p.returncode, 0, p.stdout[-1500:] + p.stderr[-1500:])
        logs = read_lines(os.path.join(run_dir, "log.jsonl"))
        self.assertEqual(logs[0]["quelle"], "modell")
        for row in logs[1:]:
            self.assertEqual(row["quelle"], "autopilot")
            self.assertEqual(row["auto_intent"], "explore")
            self.assertEqual(row["auto_goal_xy"], row["action"]["_ziel"])
            self.assertEqual(row["render_ms"], 0)
            self.assertEqual(row["prompt_tokens"] + row["out_tokens"], 0)
        arrivals = [r["tick"] for r in logs if r.get("auto_result") == "arrived"]
        self.assertTrue(arrivals)
        memory = read_lines(os.path.join(self.mind_dir, "memory.jsonl"))
        self.assertEqual([e["source_tick"] for e in memory if e.get("tags") == ["ort", "ankunft"]], arrivals)

    def test_stop_saves_state(self):
        run_dir = os.path.join(self.tmp, "run_stop")
        cmd = [BLENDER, "-b", "--python-exit-code", "1", WORLD, "-P", LIVE, "--",
               "--mind-dir", self.mind_dir, "--run-dir", run_dir, "--fake-brain", self.fake_path,
               "--min-tick-s", "0.05", "--no-autopilot"]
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
