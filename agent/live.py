"""Lebensmodus-Schleife (Blender headless, wall clock).

blender -b world/world.blend -P agent/live.py -- --server URL --mind-dir DIR --run-dir DIR
        [--model-label 8b] [--fake-brain FILE] [--test-ticks N] [--min-tick-s 1.0] [--reflect-every 15]

Steuerung: <run-dir>/CONTROL (`pause`, `resume`, `stop`) · Chat-Eingang: <mind-dir>/chat_in.jsonl
Ausgaben: <run-dir>/live.json (10 Hz), log.jsonl (je Tick), live_log.jsonl (Takt/Render),
          frames/tick_XXXX.png, current.png, meta.json (am Ende), mind/ (self, memory, world, chat)
"""
import argparse
import json
import math
import os
import queue
import re
import sys
import time
import traceback
import urllib.request

# Native workers already run with -I -B. Also protect direct Blender -P runs.
if __name__ == "__main__":
    sys.dont_write_bytecode = True

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent.decisionaudit import experience_label, live_trace
from agent import chatdebug as CD
from agent import resident_tools as RT, paths
from agent import decision, perception, executive, planning, motivation
from agent import autonomy as AU  # noqa: E402
from agent import act as A        # noqa: E402
from agent import brain as B      # noqa: E402
from agent import kommando as KM   # noqa: E402
from agent import contextmem as CM  # noqa: E402
from agent import contextaudit as CA  # noqa: E402
from agent import loopmonitor as LM   # noqa: E402
from agent import policy as POL       # noqa: E402
from agent import runsummary as RS    # noqa: E402
from agent import livecore as LC      # noqa: E402
from agent import log as L        # noqa: E402
from agent import mind as M       # noqa: E402
from agent import observe as O    # noqa: E402
from agent import pino as P       # noqa: E402
from agent import scene as S      # noqa: E402
from agent import worlddata as W  # noqa: E402

LOOP_HZ = 60


def parse_args(argv):
    p = argparse.ArgumentParser(prog="live.py")
    p.add_argument("--server", default=None)
    p.add_argument("--mind-dir", required=True)
    p.add_argument("--run-dir", default=None)
    p.add_argument("--model-label", default="unknown")
    p.add_argument("--fake-brain", default=None)
    p.add_argument("--test-ticks", type=int, default=0)
    p.add_argument("--min-tick-s", type=float, default=1.0)
    p.add_argument("--no-resident-tools", action="store_true", help="Keine lokalen Abfragen im Modellzug")
    p.add_argument("--legacy-seed", action="store_true", help="Frisches Profil mit früherer Persönlichkeit starten")
    p.add_argument("--reflect-every", type=int, default=15)
    p.add_argument("--handoff-every", type=int, default=100)
    p.add_argument("--intents", action="store_true", help="Zusätzlich explore/rest für freie Modellzüge anbieten")
    p.add_argument("--no-autopilot", action="store_true", help="Autopilot/Leerlauf-Modus aus (Tests)")
    p.add_argument("--mind-python", help="Python für optionalen separaten Kognitionsprozess")
    p.add_argument("--offline-rest", action="store_true")
    p.add_argument("--background", action="store_true", help="Autonomer Lauf ohne POV und Modell")
    p.add_argument("--policy", default=None, help="Cognitive-Policy JSON (Phase 1: nur Telemetrie-Schalter wirksam)")
    p.add_argument("--preset", default=None, choices=["baseline", "dedupe", "homeostasis", "active"],
                   help="Policy-Preset (Standard: baseline)")
    p.add_argument("--native-revision")
    p.add_argument("--native-parent", type=int)
    return p.parse_args(argv)


def iso_now():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def write_atomic(path, obj):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(json.dumps(obj, ensure_ascii=False, separators=(",", ":")))
    os.replace(tmp, path)


def read_control(path):
    try:
        with open(path, encoding="utf-8") as f:
            text = f.read()
    except FileNotFoundError:
        return None
    except Exception:  # noqa: BLE001
        return None
    for line in reversed(text.splitlines()):
        line = line.strip().lower()
        if line:
            return line
    return None


def health_ok(server, timeout=1.5):
    try:
        with urllib.request.urlopen(server.rstrip("/") + "/health", timeout=timeout) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


class FakeBrain:
    """Antwortet aus einer Datei (ohne LLM) — für Tests und Trockenläufe."""

    def __init__(self, path):
        blob = {}
        if path:
            with open(path, encoding="utf-8") as f:
                blob = json.load(f)
        self.actions = blob.get("actions", [])
        self.reflection = blob.get("reflection") or {
            "zusammenfassung": "Test-Reflexion.", "mag_neu": [], "mag_nicht_neu": [], "eigenschaft": "",
            "interessen": [], "vorhaben": [], "selbstbild": "",
        }
        self.handoff = blob.get("handoff") or {
            "stand": "Test-Handoff: Ich stehe im Hof und schaue mich um.",
            "ereignisse": ["Ich habe etwas Neues gesehen."], "entwicklungen": [], "entscheidungen": [],
            "aufgaben": ["Den Hof erkunden"], "fakten": [], "remarkable_neu": ["Der erste Test-Handoff."],
            "zusammenfassen": [], "veraltet": [], "beziehungen": [],
        }
        self._actions = iter(self.actions)

    def memory_update(self, summary_text, timeout=None):
        return dict(self.handoff)

    def decide(self, png_path, state_text, task_text="", fast=False, intents=False):
        raw = next(self._actions, {"aktion": "warten"})
        action, warnings = B.validate_action(raw, native=getattr(self,"native_actions",False))
        return {"raw": json.dumps(raw, ensure_ascii=False), "action": action, "warnings": warnings,
                "intent_input": "intent" in raw,
                "latency_s": 0.0, "prompt_tokens": 0, "out_tokens": 0, "tok_per_s": 0.0}

    def reflect(self, summary_text, timeout=None):
        return dict(self.reflection)


def _decide_worker(brain, frame, state_text, q, fast=False, intents=False, deadline=None):
    try:
        if deadline and time.time() > deadline:
            q.put({"expired": True})
            return
        dec = brain.decide(frame, state_text, "", fast=fast, intents=intents)
        if deadline and time.time() > deadline:
            q.put({"expired": True})
            return
        q.put({"state_text": state_text, "deadline": deadline, **dec})
    except Exception as e:  # noqa: BLE001
        q.put({"state_text": state_text, "deadline": deadline, "error": f"{type(e).__name__}: {e}", "diag": getattr(e, "diag", None)})


def _reflect_worker(brain, text, q):
    try:
        q.put({"result": brain.reflect(text), "model": getattr(brain, "response_model", None)})
    except Exception as e:  # noqa: BLE001
        q.put({"error": f"{type(e).__name__}: {e}", "diag": getattr(e, "diag", None)})


def _memory_worker(brain, text, q):
    try:
        q.put({"result": brain.memory_update(text), "model": getattr(brain, "response_model", None)})
    except Exception as e:  # noqa: BLE001
        q.put({"error": f"{type(e).__name__}: {e}", "diag": getattr(e, "diag", None)})


def read_observer(run_dir):
    """observer.json des Beobachter-Charakters (frisch ≤ 10 s) oder None."""
    try:
        with open(os.path.join(run_dir, "observer.json"), encoding="utf-8") as f:
            o = json.load(f)
        if isinstance(o, dict) and "x" in o and "y" in o and time.time() - float(o.get("t", 0)) <= 10.0:
            return {"x": float(o["x"]), "y": float(o["y"]), "yaw": float(o.get("yaw", 0.0))}
    except Exception:  # noqa: BLE001
        pass
    return None


def build_reflection_input(mind, tick, boredom, recent_ticks):
    lines = mind.format_self_lines()
    lines.append("Deine letzten Erlebnisse:")
    for t in recent_ticks[-15:]:
        s = f"- Tick {t['tick']} ({experience_label(t)}): {t['aktion']} → {t['message']}"
        if t.get("received"):
            s += f" | empfangen: {t['received'][:180]}"
        if t.get("sagen"):
            s += f" | gesagt: {t['sagen']}"
        if t.get("merk"):
            s += f" | gemerkt: {t['merk']}"
        lines.append(s)
    if not recent_ticks:
        lines.append("- (noch keine)")
    lines.append(f"Jetzt: Tick {tick}.")
    lines.append("Halte kurz inne und antworte mit dem Reflexions-JSON.")
    return "\n".join(lines)


def _hint(act_hist, pos_hist, last_collided, boredom, last_msg=""):
    hint = ""
    def _key(a):
        return ("drehen",) if a[0] == "drehen" else a
    last3 = act_hist[-3:]
    drei_dreh = len(act_hist) >= 3 and all(a[0] == "drehen" for a in last3)
    repeat = len(act_hist) >= 3 and len({_key(a) for a in last3}) == 1 and act_hist[-1][0] in ("gehen", "drehen")
    circle = False
    if len(pos_hist) >= 5:
        xs = [p[0] for p in pos_hist[-5:]]
        ys = [p[1] for p in pos_hist[-5:]]
        circle = max(xs) - min(xs) < 0.6 and max(ys) - min(ys) < 0.6
    if hint:
        pass
    elif drei_dreh:
        hint = "Hinweis: Du hast dich zuletzt dreimal hintereinander gedreht."
    elif repeat:
        hint = "Hinweis: Deine letzten drei Züge waren dieselbe Aktion."
    elif last_collided:
        hint = "Hinweis: Vor dir war ein Hindernis."
    elif circle:
        hint = "Hinweis: Du bist zuletzt kaum von der Stelle gekommen."
    return hint


def main(argv):
    args = parse_args(argv)
    run_dir = os.path.abspath(args.run_dir or os.path.join(ROOT, "runs", time.strftime("%Y%m%d-%H%M%S") + "-leben"))
    native = None
    if args.native_revision:
        from agent.native_link import Link
        native = Link(run_dir, W.CITY, args.native_revision, args.native_parent)
    logger = L.EpisodeLogger(run_dir)
    policy = POL.load_policy(path=args.policy, preset=args.preset)
    try:
        POL.write_snapshot(run_dir, policy)
    except Exception:  # noqa: BLE001
        pass
    live_path = os.path.join(run_dir, "live.json")
    control_path = os.path.join(run_dir, "CONTROL")
    live_log_path = os.path.join(run_dir, "live_log.jsonl")
    live_log = open(live_log_path, "a", encoding="utf-8")
    started = time.time()
    meta = {"mode": "leben", "model": args.model_label, "scripted": bool(args.fake_brain),
            "started_at": iso_now(), "ticks": 0, "ticks_dieser_lauf": 0, "gestoppt": False, "error": None}

    def evt(d):
        d = dict(d)
        d["t"] = round(time.time() - started, 2)
        live_log.write(json.dumps(d, ensure_ascii=False) + "\n")
        live_log.flush()

    deferred = None
    trace = CD.Trace(run_dir, args.model_label)
    active_request = None
    active_message = None
    active_channels = {}
    engine = scheduler = None
    loop_log = gate_log = audit_log = policy_log = None
    loopmon = None
    audits_by_tick = {}
    try:
        mind = M.MindStore(args.mind_dir, legacy_seed=args.legacy_seed)
        mind.set_runtime_context(model=args.model_label, policy=policy, policy_version=policy.get("version"),
                                 world_id=W.NAME)
        cm = CM.ContextMemory(mind)
        world = W.World()
        state = A.CharState()
        if mind.world:
            w = mind.world
            state = A.CharState(float(w.get("x", W.SPAWN[0])), float(w.get("y", W.SPAWN[1])), float(w.get("yaw", 0.0)))
            tick = int(w.get("tick", 0))
        else:
            tick = 0
        boredom = float(mind.boredom)
        if not args.background and not native:
            S.ensure_observer()
        obs = None
        obs_read_at = -1e9
        if args.background or args.fake_brain:
            brain = FakeBrain(args.fake_brain)
        else:
            if not args.server:
                raise ValueError("ohne --fake-brain wird --server gebraucht")
            brain = B.Brain(args.server, args.model_label, timeout=25)

        trace.emit("start", tick, model=args.model_label, scripted=bool(args.fake_brain),
                   **CD.profile_flags(mind.self_data))
        playback = LC.Playback(state, world)
        gate = LC.ChatGate(history_path=os.path.join(mind.dir, "chat_gate_history.jsonl"),
                           model=args.model_label,
                           cross_session_filter=bool((policy.get("chat_gate") or {}).get("cross_session_filter", False)))
        # Phase 1: passive Telemetrie (ändern weder Prompt noch Verhalten)
        loopmon = LM.LoopMonitor(policy=policy, seed_chat=mind.chat, window_only=True)
        loop_log = open(os.path.join(run_dir, "loop_events.jsonl"), "a", encoding="utf-8")
        gate_log = open(os.path.join(run_dir, "chat_gate.jsonl"), "a", encoding="utf-8")
        audit_log = open(os.path.join(run_dir, "context_audit.jsonl"), "a", encoding="utf-8")
        policy_log = open(os.path.join(run_dir, "memory_policy.jsonl"), "a", encoding="utf-8")

        def _append_jsonl(fh, rec):
            if fh is not None:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                fh.flush()

        def _drain_memory_policy():
            try:
                for _me in mind.drain_ingest_events():
                    _append_jsonl(policy_log, _me)
            except Exception:  # noqa: BLE001
                pass

        def _log_loop(rec):
            try:
                _append_jsonl(loop_log, rec)
                if rec.get("is_loop"):
                    evt({"evt": "loop_monitor", "tick": rec.get("tick"), "classification": rec.get("classification"),
                         "stream": rec.get("stream"), "opener": rec.get("opener"), "types": rec.get("types")})
            except Exception:  # noqa: BLE001
                pass
        result_q = queue.Queue()
        refl_q = queue.Queue()
        mem_q = queue.Queue()
        inflight = False
        refl_inflight = False
        mem_inflight = False
        handoff_count = 0
        fresh_count = 0
        since_handoff = []
        last_tick_start = -1e18
        cooldown_until = 0.0
        notebook = ""
        last_result = {"message": "noch keine"}
        recent = []
        recent_ticks = []          # Zusammenfassung seit letzter Reflexion
        reflect_count = 0
        act_hist = []
        pos_hist = [(state.x, state.y)]
        last_collided = False
        paused = False
        pause_started = None
        pending_stop = False
        ticks_run = 0
        last_live_write = 0.0
        last_world_write = 0.0
        last_cadence = time.time()
        last_health = -1e18
        server_dead_logged = False
        iters = 0
        render_ms_last = 0.0
        current_action = ""
        # --- Pino-Prinzip: Bedürfnisse, Plan-Warteschlange, Autopilot ---
        needs = P.Needs(mind.needs_data())
        db = os.path.join(mind.dir, "life.sqlite")
        engine = (decision.Remote(args.mind_python, db, W.NAME) if args.mind_python
                  else decision.Mind(db, W.NAME))
        saved = engine.call("restore")
        if (saved["last_tick"] or 0) > tick:
            tick = saved["last_tick"]
            state.x, state.y, state.yaw = saved["pose"]
            needs = P.Needs(saved["last_needs"])
        if native:
            from agent.native_map import valid_pose
            if not valid_pose(W.CITY, (state.x, state.y, state.yaw)):
                raise ValueError("Native pose obstructed")
        pack = os.path.realpath(mind.dir if native else W._WORLD_DIR)
        trail = None if args.no_resident_tools else paths.Trail(engine.call("load_paths", pack=pack))
        notes_enabled = not (args.no_resident_tools or args.fake_brain or args.background)
        history = engine.call("note_history", pack=pack) if notes_enabled else []
        archive_full = False
        scheduler = executive.Scheduler()
        if args.offline_rest:
            elapsed = engine.call("offline", now=time.time())
            needs.step(elapsed, akt="warten")
        eyes = perception.Eyes(W.OBJECTS, W.all_colliders())
        known = engine.call("known")
        summary = engine.call("inspect")
        summary["question"] = None  # never resume motion directly after restart
        pending_messages = []
        activity = []
        activity_tick = -10
        scores = {}
        last_scores = {}
        elapsed = 0.
        cancelled = False
        skills = mind.skills_data()
        plan_queue = []
        task = None          # Kommando-Aufgabe vom Beobachter (kommen/folgen/warten/geh_zu)
        pilot = AU.Pilot()
        pilot.completed.update(W.cell_of(*xy) for xy in engine.call("completed"))
        stale_decision = False
        active_from = active_until = 0.0

        def candidate():
            return pilot.candidate(W.nav_grid(), state, world, W.cell_of, tick)

        last_akt = ""
        last_new_objs = 0
        last_needs_t = time.time()
        last_ctx_sig = None

        evt({"evt": "start", "tick": tick, "x": round(state.x, 2), "y": round(state.y, 2), "yaw": round(state.yaw, 1),
             "boredom": boredom, "model": args.model_label})

        def save_world_now(at):
            x, y, yaw = playback.checkpoint_pose(at)
            write_atomic(mind.world_path, {
                "tick": tick, "x": x, "y": y, "yaw": yaw,
                **({"unit_scale": W.CITY.get("scale", 1.), "floor_m": W.height_at(x,y)} if native else {}),
                **({"native_items": W.CITY["item_state"]} if native and W.CITY.get("item_state") else {}),
                "boredom": boredom, "t": round(time.time(), 1),
            })
            mind.world = {"tick": tick, "boredom": boredom}

        if native:
            from agent.native_debug import Observer
            observer_debug = Observer()
        native_thought = native_speech = ""
        def write_live(now):
            dx, dy, dyaw = playback.visual_pose(now)
            write_atomic(live_path, {
                "tick": tick, "x": round(dx, 3), "y": round(dy, 3), "yaw": round(dyaw, 1),
                "boredom": boredom, "aktion": current_action,
                "aktion_bis": round(playback.end_t, 2) if playback.busy else 0,
                **({"revision": native.revision, "needs": needs.to_dict(), "thought": native_thought,
                    "speech": native_speech,
                    "observer_debug": observer_debug.snapshot(
                        playback, now, inflight, "Test" if args.fake_brain else
                        "offline" if server_dead_logged else "offen" if last_health < 0 else "OK",
                        pending_stop),
                    "dialogue": [[m.get("von",""), m.get("text","")[:120]] for m in mind.chat[-2:]]}
                   if native else {}),
                "mind": summary, "scores": last_scores,
                "body": playback.body(now, needs.v["muedigkeit"], summary["arousal"]),
                "pause": paused, "ts": round(now, 2),
            })

        # --- Kommando-Helfer: Statuszeilen, Kommando → Aufgabe, Aufgabe → nächster Schritt ----------
        def _status(text):
            mind.add_chat("system", text)
            evt({"evt": "kommando_status", "text": text})

        def _finish_task(msg):
            nonlocal task
            task = None
            if msg:
                _status(msg)

        def _cmd_handle(cmd, now, had_auto):
            nonlocal task
            typ = cmd.get("typ")
            if typ == "stop":
                if task is None and not had_auto and not plan_queue:
                    _status("⏹ Nichts zu stoppen.")
                else:
                    task = None
                    plan_queue.clear()
                    _status("⏹ Gestoppt.")
                return
            if typ == "wo_warst":
                mind.add_chat("wesen", mind.whereabouts())
                return
            if typ == "wo":
                mind.add_chat("wesen", f"Ich stehe gerade bei x={state.x:.1f}, y={state.y:.1f}.")
                return
            plan_queue.clear()
            if typ in ("kommen", "folgen"):
                if obs is None:
                    _status("✗ Ich sehe dich gerade nicht.")
                    return
                d = math.hypot(obs["x"] - state.x, obs["y"] - state.y)
                if typ == "kommen":
                    if d <= 1.3:
                        task = None
                        _status(f"✓ Ich bin schon bei dir ({d:.1f} m).")
                        return
                    task = {"typ": "kommen", "label": "Ruf", "tol": 1.2, "start": now,
                            "versuche": 0, "max_s": 180.0}
                    _status(f"→ Ich komme zu dir ({d:.1f} m).")
                else:
                    task = {"typ": "folgen", "label": "Ruf", "tol": 1.6, "start": now,
                            "versuche": 0, "max_s": 600.0}
                    _status("→ Ich folge dir.")
                return
            if typ == "warten":
                dauer = min(120.0, max(2.0, float(cmd.get("dauer_s") or 15.0)))
                task = {"typ": "warten", "label": "warten", "bis": now + dauer, "start": now, "versuche": 0}
                _status(f"→ Ich warte hier ({int(round(dauer))} s).")
                return
            if typ == "gehen_zu":
                obj = KM.resolve_object(cmd.get("name", ""), state.x, state.y)
                if obj is None:
                    _status(f"✗ Ich kenne hier nichts namens „{cmd.get('name', '')}“.")
                    return
                nav = W.nav_grid()
                npt = nav.nearest(float(obj["x"]), float(obj["y"]), 8.0)
                if npt is None:
                    _status(f"✗ Bei „{obj['name']}“ ist kein Platz zum Stehen.")
                    return
                task = {"typ": "geh_zu", "label": str(obj["name"]), "ziel": npt, "tol": 1.0,
                        "start": now, "versuche": 0, "max_s": 180.0}
                _status(f"→ Ich gehe zu „{obj['name']}“.")

        def _task_item(now):
            nonlocal task
            t = task
            if t is None:
                return None
            base = {"warnings": [], "raw": "", "latency_s": 0.0, "prompt_tokens": 0, "out_tokens": 0,
                    "tok_per_s": 0.0, "state_text": "", "source": "kommando"}
            if t["typ"] == "warten":
                if now >= t["bis"]:
                    _finish_task("✓ Fertig gewartet.")
                    return None
                a = {"denken": "(Kommando: warten)", "sagen": "", "aktion": "warten", "richtung_grad": 0,
                     "dauer_s": round(min(3.0, max(0.5, t["bis"] - now)), 2), "motiv": "warten",
                     "plan": [], "notiz": "", "merk": ""}
                return dict(base, action=a)
            if t.get("max_s") and now - t["start"] > t["max_s"]:
                label = t["label"]
                _finish_task(f"✗ {label}: Zeit abgelaufen — ich gebe auf.")
                return None
            if t["typ"] in ("kommen", "folgen"):
                if obs is None:
                    _finish_task("✗ Ich sehe dich gerade nicht mehr.")
                    return None
                zx, zy = obs["x"], obs["y"]
                d = math.hypot(zx - state.x, zy - state.y)
                if t["typ"] == "kommen" and d <= t["tol"]:
                    _finish_task("✓ Bei dir angekommen.")
                    return None
                if t["typ"] == "folgen" and d <= t["tol"]:
                    a = {"denken": "(Kommando: ich bin direkt bei dir)", "sagen": "", "aktion": "warten",
                         "richtung_grad": 0, "dauer_s": 1.0, "motiv": "folgen", "plan": [], "notiz": "", "merk": ""}
                    return dict(base, action=a)
            else:
                zx, zy = t["ziel"]
                if math.hypot(zx - state.x, zy - state.y) <= t["tol"]:
                    label = t["label"]
                    _finish_task(f"✓ Bei „{label}“ angekommen.")
                    return None
            a = {"denken": f"(Kommando: unterwegs zu {t['label']})", "sagen": "", "aktion": "geh_zu",
                 "richtung_grad": 0, "dauer_s": 3.0, "motiv": t["label"], "plan": [], "notiz": "", "merk": "",
                 "_ziel": (zx, zy), "_tol": t["tol"]}
            return dict(base, action=a)

        while True:
            now = time.time()
            iters += 1

            if not paused:
                elapsed += max(0, now-last_needs_t)
                P.advance(needs, last_needs_t, now, last_akt, active_from, active_until)
                last_needs_t = now

            # --- Steuerung ---
            cmd = native.command() if native else read_control(control_path)
            if native and cmd == "edit":
                pending_stop = True
                stale_decision = True
            if cmd == "pause" and not paused:
                if native and inflight and active_request:
                    stale_decision = True
                paused = True
                pause_started = now
                save_world_now(now)
                write_live(now)
                evt({"evt": "pause"})
            elif cmd == "resume" and paused:
                paused = False
                if pause_started is not None:
                    delta = now - pause_started
                    playback.shift(delta)
                    active_from += delta
                    active_until += delta
                    if pilot.rest_until:
                        pilot.rest_until += delta
                    if task:
                        task["start"] += delta
                        if "bis" in task:
                            task["bis"] += delta
                    last_needs_t = now
                    pause_started = None
                evt({"evt": "resume"})
            elif cmd == "stop":
                pending_stop = True

            # --- Beobachter-Charakter (Position aus observer.json) ---
            if now - obs_read_at >= 0.2:
                obs_read_at = now
                obs = read_observer(run_dir)

            # --- Chat-Eingang: Kommandos (Parser) → Aufgabe, Rest → freier Chat (LLM) ---
            new_msgs = [] if paused or (native and pending_stop) else mind.read_chat_in()
            if new_msgs:
                # A follow-up waits its turn. An unrelated action can still be interrupted.
                if inflight and active_message is None:
                    stale_decision = True
                had_auto = pilot.goal is not None or pilot.rest_until > now
                pilot.cancel()
                if last_akt == "warten":
                    active_until = min(active_until, now)
                free, free_ids = [], []
                for _raw_msg in new_msgs:
                    _txt = str(_raw_msg).strip()[:2000]
                    if not _txt:
                        continue
                    pending_messages.append(["observer", _txt])
                    _cmd = KM.parse_command(_txt)
                    mid = trace.uid()
                    trace.emit("received", tick, message_id=mid, chars=len(_txt),
                               route=_cmd["typ"] if _cmd else "chat", busy=inflight)
                    if _cmd:
                        cancelled = True
                        stale_decision = inflight
                    if _cmd is not None:
                        mind.add_chat("beobachter", _txt, message_id=mid)   # nur Chatarchiv (Phase 2D: entkoppelt vom Gedächtnis)
                        evt({"evt": "kommando", "typ": _cmd.get("typ"), "name": _cmd.get("name")})
                        _cmd_handle(_cmd, now, had_auto)
                    else:
                        free.append(_txt)
                        free_ids.append(mid)
                if free:
                    gate.receive(free, mind, tick, free_ids)
                boredom = M.update_boredom(boredom, chat=len(new_msgs))
                needs.step(0.0, chat=len(new_msgs))
                evt({"evt": "chat_in", "n": len(new_msgs)})

            if pending_stop:
                # Final handoff can take seconds. Freeze before doing any shutdown work.
                stopped_at = pause_started if paused else now
                save_world_now(stopped_at)
                if trail and trail.finish(playback, stopped_at, cancelled) and trail.writable:
                    engine.call("save_paths", pack=pack, paths=trail.dump())
                playback.freeze(stopped_at)
                write_live(stopped_at)
                break

            if paused:
                time.sleep(0.05)
                continue

            if trail and trail.finish(playback, now, cancelled) and trail.writable:
                save_world_now(now)  # Persist exact arrival before publishing its edges.
                engine.call("save_paths", pack=pack, paths=trail.dump())

            # --- Ergebnis vom Entscheidungs-Worker ---
            try:
                item = result_q.get_nowait()
                inflight = False
                request_id, message_id = active_request, active_message
                active_request = active_message = None
                if item.get("deadline") and now > item["deadline"]:
                    item["expired"] = True
                if stale_decision or item.get("expired"):
                    trace.emit("expired" if item.get("expired") else "superseded", tick + 1,
                               request_id=request_id, message_id=message_id)
                    stale_decision = False
                    continue
                llm_fehler = None
                llm_diag = None
                llm_fehler_art = None
                if item.get("error"):
                    llm_fehler = str(item.get("error"))[:300]
                    llm_diag = item.get("diag") or None
                    llm_fehler_art = (llm_diag or {}).get("error_class") or B.classify_error_text(llm_fehler)
                    # Defekte Modellantwort: nur warten — keine Erinnerung, kein Erlebnis, keine Persönlichkeitsänderung
                    action, warnings = B.validate_action({"aktion": "warten"})
                    warnings = [f"llm_fehler[{llm_fehler_art}]: {llm_fehler}"] + warnings
                    raw, lat, ptok, otok, tps = "", 0.0, 0, 0, 0.0
                    cooldown_until = now + 5.0
                else:
                    action, warnings, raw = item["action"], item["warnings"], item["raw"]
                    lat, ptok, otok, tps = item["latency_s"], item["prompt_tokens"], item["out_tokens"], item["tok_per_s"]
                    llm_diag = item.get("llm_diag")

                model = (llm_diag or {}).get("model") if (llm_diag or {}).get("model_source") == "response" else trace.model
                gate.model = model
                mind.set_runtime_context(model=model)
                intent = action.get("intent")
                if intent:
                    goal = candidate() if intent == "explore" else None
                    if intent == "explore" and goal is None:
                        action, _ = B.validate_action({"aktion": "warten", "dauer_s": 1})
                        warnings.append("Kein lokales Erkundungsziel → 1 s warten")
                    else:
                        action = AU.action(goal[:2] if goal else None)

                if not native:
                    tick += 1
                    ticks_run += 1
                akt = action["aktion"]

                # Aktion ausführen (Playback läuft ab jetzt in Echtzeit)
                prev_cells = set(world.visited_cells)
                coords_before = (state.x, state.y, state.yaw)
                res = playback.start(action, now)
                if native and akt == "interagieren":
                    effect = native.interact(state, item.get("deadline",0))
                    if effect is None:
                        continue
                    if effect != "none":
                        world._reachable = None
                    res.update(effect=effect, message={
                        "none": "Keine Veränderung bemerkt.",
                        "up": "Ein Gegenstand bewegt sich jetzt mit mir.",
                        "down": "Der Gegenstand liegt jetzt vor mir."
                    }[effect])
                plan_queue.extend(action.get("plan") or [])
                if (akt == "gehen" and res.get("collided") and res.get("moved_m") == 0
                        and item.get("source", "modell") in ("modell", "queue")):
                    # Drop only consecutive identical attempts against the same obstacle.
                    while plan_queue and all(plan_queue[0].get(k) == action.get(k)
                                             for k in ("aktion", "richtung_grad", "dauer_s")):
                        plan_queue.pop(0)
                        warnings.append("Identischen blockierten Planschritt übersprungen")
                if trail:
                    trail.begin(playback)
                if native:
                    current_action = akt
                    origin = "error" if llm_fehler else "intent" if intent else item.get("source", "modell")
                    observer_debug.begin(playback, origin, tick + 1)
                    if playback.active:
                        completed = native.animate(playback, write_live, save_world_now)
                        # animate shifts playback by the time paused. Charge only active time.
                        last_needs_t += max(0., playback.t0 - now)
                        now = time.time()
                        if not completed:
                            observer_debug.finish(playback, False)
                            active_from, active_until = playback.t0, playback.end_t
                            last_akt = akt
                            pending_stop = cancelled = True
                            continue
                    observer_debug.finish(playback, True)
                    native_thought, native_speech = action["denken"], action["sagen"]
                    # A native pause/abort must not checkpoint an uncommitted tick.
                    tick += 1
                    ticks_run += 1
                active_from = playback.t0 if native and playback.active else now
                active_until = playback.end_t
                if akt == "warten":
                    active_until = now + action["dauer_s"]
                    if item.get("source") == "kommando" and task and task["typ"] == "warten":
                        active_until = min(active_until, task["bis"])
                source = item.get("source", "modell")
                if intent == "explore" and akt == "geh_zu":
                    pilot.cancel()
                    pilot.goal = action["_ziel"]
                continuing = source == "autopilot" and pilot.goal is not None and pilot.moves > 0
                auto_log = pilot.record(source, res, tick, W.cell_of, active_until,
                                        model_goal=intent == "explore" and akt == "geh_zu")
                if source == "modell" and akt == "warten" and (intent or item.get("intent_input")):
                    pilot.rest_until = active_until
                if auto_log.get("auto_result") in ("arrived", "aborted") and auto_log.get("auto_intent") == "explore":
                    xy = (state.x, state.y) if res.get("arrived") else auto_log["auto_goal_xy"]
                    mind.record_exploration(auto_log["auto_result"], tick, *xy)
                msg = res["message"]
                # Kommando-Aufgabe: Ankunft/Blockade auswerten (Statuszeile im Chat schreibt der Code)
                if item.get("source") == "kommando" and task is not None:
                    if res.get("arrived") and task["typ"] in ("geh_zu", "kommen"):
                        _label = task["label"]
                        _finish_task(f"✓ Bei „{_label}“ angekommen." if task["typ"] == "geh_zu" else "✓ Bei dir angekommen.")
                    elif res.get("blocked") or res.get("stuck"):
                        task["versuche"] += 1
                        if task["versuche"] >= 3:
                            _label = task["label"]
                            _finish_task(f"✗ {_label}: kein Weg — ich bleibe stehen.")
                new_cells = world.visited_cells - prev_cells
                new_cell = bool(new_cells)
                current_action = akt
                new_objs = []

                interacted = False  # No reward for attempts or successful effects.
                if native and akt == "interagieren" and res["effect"] != "none":
                    mind.add_memory("erlebnis", msg, tick, origin="world", epistemic_status="confirmed",
                                    evidence_refs=[{"kind":"interaction","tick":tick,"effect":res["effect"]}])
                if new_cell:
                    cx, cy = sorted(new_cells)[0]
                    mind.add_memory("erlebnis", f"Neue Ecke bei (x={int(cx + 0.5)}, y={int(cy + 0.5)}) entdeckt.", tick,
                                    origin="world", epistemic_status="confirmed",
                                    evidence_refs=[{"kind": "cell_entered", "tick": tick}])
                if action["merk"].strip():
                    mind.add_memory("erkenntnis", action["merk"], tick, wichtig=True, origin="hypothesis",
                                    epistemic_status="hypothesized", evidence_refs=[])
                    if loopmon is not None:
                        for _rec in loopmon.on_self_statement(tick, action["merk"], source="merk"):
                            _log_loop(_rec)

                boredom = M.update_boredom(boredom, waited=(akt == "warten"), new_objects=len(new_objs),
                                           new_cell=new_cell, interacted=interacted)
                _pending_before = list(gate.pending)
                first_perception = bool(_pending_before) and not gate.empty_tries
                chat_antwort = False
                if gate.pending:
                    message_id = gate.current_id
                    if llm_fehler:
                        status = "failed" if gate.model_failed() else "model_error"
                        if status == "failed":
                            _status("Modellfehler: Eine Chatnachricht konnte nicht beantwortet werden.")
                    else:
                        chat_antwort = gate.answer_with(action["sagen"], tick, mind)
                        status = "published" if chat_antwort else "silent" if gate.current_id != message_id else "empty"
                    trace.emit(status, tick, message_id=message_id, request_id=request_id, model=model,
                               queued=len(gate.pending), **CD.links(_pending_before[0], action["sagen"], active_channels))
                elif action["sagen"] and loopmon is not None:
                    for _rec in loopmon.on_free_speech(tick, action["sagen"]):
                        _log_loop(_rec)
                if chat_antwort and loopmon is not None:
                    _prompt = _pending_before[0] if _pending_before else ""
                    for _rec in loopmon.on_chat(tick, _prompt, action["sagen"]):
                        _log_loop(_rec)
                # Only carry the last outward remark and motive into an interruption.
                # Never feed back the private monologue or attribute a routine to the model.
                if source == "modell" and not llm_fehler:
                    activity = []
                    if not _pending_before:
                        activity_tick = tick
                        if action.get("motiv"):
                            activity.append("Vorherige Absicht: " + action["motiv"][:120])
                        if action["sagen"].strip():
                            activity.append("Eben selbst gesagt: " + action["sagen"][:180])
                gate_events_tick = gate.drain_events() if hasattr(gate, "drain_events") else []
                for _ge in gate_events_tick:
                    _ge["tick"] = _ge.get("tick") if _ge.get("tick") is not None else tick
                    _ge["request_id"] = request_id
                    _append_jsonl(gate_log, _ge)
                _drain_memory_policy()
                needs.step(0.0, akt=akt, new_cell=new_cell, new_objects=0,
                           sagte=bool(action["sagen"].strip()))
                mind.save_needs(needs.v)
                skills = P.practice(skills, akt=akt, new_cell=new_cell, chat=bool(chat_antwort))
                mind.save_skills(skills)
                last_akt, last_new_objs = akt, len(new_objs)

                if action["notiz"].strip():
                    notebook = action["notiz"].strip()
                recent = (recent + [f"{akt}: {msg}"])[-2:]
                last_result = {"message": msg}
                act_hist.append((akt, int(action["richtung_grad"])))
                pos_hist.append((state.x, state.y))
                # Keep exactly the largest windows used by rut_score and _hint.
                del act_hist[:-4]
                del pos_hist[:-6]
                last_collided = bool(res.get("collided"))
                entry = {"tick": tick, "t": round(now, 2), "x": round(coords_before[0], 3), "y": round(coords_before[1], 3),
                         "yaw": round(coords_before[2], 1), "state_text": item.get("state_text", ""),
                         "raw": raw, "action": action, "warnings": warnings, "result": res,
                         "latency_s": lat, "prompt_tokens": ptok, "out_tokens": otok, "tok_per_s": tps,
                         "render_ms": round(render_ms_last, 1), "boredom": boredom,
                         "neue_zelle": new_cell, "chat_antwort": chat_antwort,
                         "merk": action["merk"] or None, "llm_fehler": llm_fehler,
                         "llm_fehler_art": llm_fehler_art, "llm_diag": llm_diag,
                         "quelle": item.get("source", "modell"), "beduerfnisse": needs.to_dict(),
                         "stufe": item.get("stufe", "skip" if item.get("source") in ("queue", "autopilot", "kommando") else "quality"),
                         "chat_gate": gate_events_tick,
                         "ctx_audit": CA.compact(audits_by_tick.pop(tick, None))}
                if source in ("queue", "kommando", "autopilot"):
                    entry["render_ms"] = 0.0
                entry.update(auto_log)
                entry.update(model=model, request_id=request_id, message_id=message_id)
                entry["decision"] = live_trace(entry, intent, item.get("forced_rest", False), continuing)
                if not args.background and not llm_fehler:
                    experience = dict(tick=tick, aktion=akt, message=msg, sagen=action["sagen"],
                                      merk=action["merk"], decision=entry["decision"])
                    if first_perception:
                        experience["received"] = _pending_before[0]
                    recent_ticks.append(experience)
                    since_handoff.append(experience)
                    fresh_count += 1
                    if len(since_handoff) - handoff_count > 128:
                        if deferred is None:
                            deferred = CM.DeferredEvents()
                        deferred.spill(since_handoff, handoff_count)
                if item.get("check"):
                    entry.update(check=item["check"],render_ms=0.,stufe="skip")
                pose = [state.x, state.y, state.yaw]
                check = item.get("check")
                if check and check["kind"] == "inspect":
                    known[check["key"]]["checking"] = True
                seen, missing = eyes.scan(pose, known) if W.OBJECTS_READY else ({},[])
                if check:
                    known[check["key"]].pop("checking",None)
                known.update(seen)
                for key in missing:
                    known[key]["missing"] = True
                event = dict(type="step", tick=tick, dt=elapsed, pose=pose, action=akt,
                             source=source, status=auto_log.get("auto_result"),
                             target=auto_log.get("auto_goal_xy"), intent=auto_log.get("auto_intent"), check=check, needs=needs.to_dict(),
                             seen=seen, missing=missing, messages=list(pending_messages),
                             cancel=cancelled, new=new_cell, raw=raw, scores=scores)
                # Journal step records the logical endpoint. Checkpoint the visible
                # pose first so a newer journal tick cannot restore an unfinished move.
                save_world_now(now)
                summary = engine.call("sense", event=event)
                if notes_enabled and source == "modell" and not llm_fehler and action["notiz"].strip():
                    archive_full = engine.call("append_note", pack=pack, tick=tick, note=action["notiz"]) == "full"
                    if archive_full:
                        evt({"evt": "notizarchiv_voll", "tick": tick})
                    history = engine.call("note_history", pack=pack)
                pending_messages.clear()
                cancelled = False
                elapsed = 0.
                summary["focusName"] = known.get(summary["focus"], {}).get("name")
                last_scores = scores
                entry.update(mind=summary, scores=scores)
                scores = {}
                logger.log_tick(entry)
                evt({"evt": "tick", "tick": tick, "aktion": akt, "render_ms": entry["render_ms"],
                     "decide_s": lat, "boredom": boredom, "collided": bool(res.get("collided"))})

                # Reflexion fällig?
                if not args.background and len(recent_ticks) >= max(1, args.reflect_every) and not refl_inflight:
                    refl_inflight = True
                    reflect_count = len(recent_ticks)
                    scheduler.submit(20, _reflect_worker, trace.bind(brain, tick, "reflection"),
                                     build_reflection_input(mind, tick, boredom, recent_ticks), refl_q)

                # Handoff + Konsolidierung fällig?
                if not args.background and fresh_count >= max(1, args.handoff_every) and not mem_inflight:
                    mem_inflight = True
                    fresh_count = 0
                    handoff_count = len(since_handoff)
                    if deferred is None:
                        deferred = CM.DeferredEvents()
                    batch = deferred.batch(since_handoff)
                    mem_text, _ = CM.build_memory_input(
                        mind, cm, tick, batch, boredom, pos=(state.x, state.y))
                    scheduler.submit(15, _memory_worker, trace.bind(brain, tick, "handoff"), mem_text, mem_q)
                if tick % CM.CONSOLIDATE_TICKS == 0:
                    try:
                        cm.consolidate(tick)
                    except Exception:  # noqa: BLE001
                        pass

                if args.test_ticks and ticks_run >= args.test_ticks:
                    pending_stop = True
            except queue.Empty:
                pass

            # --- Reflexions-Ergebnis ---
            try:
                ritem = refl_q.get_nowait()
                refl_inflight = False
                if ritem.get("error"):
                    # Failed requests retry with only the latest 15 experiences.
                    del recent_ticks[:-max(15, args.reflect_every)]
                    _rd = ritem.get("diag") or {}
                    evt({"evt": "reflexion_fehler", "error": ritem["error"][:200],
                         "art": _rd.get("error_class") or B.classify_error_text(ritem["error"]),
                         "finish_reason": _rd.get("finish_reason")})
                else:
                    _res_ref = ritem.get("result") or {}
                    mind.set_runtime_context(model=ritem.get("model") or trace.model)
                    changes = mind.merge_reflection(_res_ref, tick)
                    mind.set_runtime_context(model=trace.model)
                    trace.emit("profile", tick, **CD.profile_flags(mind.self_data))
                    _drain_memory_policy()
                    if loopmon is not None and isinstance(_res_ref.get("zusammenfassung"), str) and _res_ref["zusammenfassung"].strip():
                        for _rec in loopmon.on_self_statement(tick, _res_ref["zusammenfassung"], source="reflexion"):
                            _log_loop(_rec)
                    del recent_ticks[:reflect_count]
                    evt({"evt": "reflexion", "changes": sorted(changes.keys())})
            except queue.Empty:
                pass

            # --- Handoff-/Konsolidierungs-Ergebnis ---
            try:
                mitem = mem_q.get_nowait()
                mem_inflight = False
                if mitem.get("error"):
                    _hd = mitem.get("diag") or {}
                    evt({"evt": "handoff_fehler", "error": mitem["error"][:200],
                         "art": _hd.get("error_class") or B.classify_error_text(mitem["error"]),
                         "finish_reason": _hd.get("finish_reason")})
                    cm.fallback_handoff(since_handoff[:handoff_count], tick, (state.x, state.y))
                    deferred.finish(batch, set())
                else:
                    hres = mitem.get("result") or {}
                    mind.set_runtime_context(model=mitem.get("model") or trace.model)
                    cm.add_handoff(hres, tick)
                    applied = cm.apply_llm_consolidation(hres, tick, mem_text.accepted.ids)
                    mind.set_runtime_context(model=trace.model)
                    cstats = cm.consolidate(tick)
                    deferred.finish(batch, mem_text.accepted.ticks)
                    evt({"evt": "handoff", "tick": tick, "consolidate": cstats, "llm": applied})
                del since_handoff[:handoff_count]
                handoff_count = 0
            except queue.Empty:
                pass

            # --- Neuen Tick starten? ---
            if now >= cooldown_until or ((task or plan_queue) and not (gate.pending or gate.force)):
                due = LC.tick_due(now, playback.done(now), inflight, last_tick_start,
                                  args.min_tick_s * P.heartbeat_factor(needs), paused, forced=gate.force)
                if new_msgs and not gate.pending and not gate.force and task is None:
                    due = False
                if due and not (gate.pending or gate.force or plan_queue):
                    if task is None and (now < pilot.rest_until or (args.background and now < active_until)):
                        due = False
                    elif task and task["typ"] == "warten" and last_akt == "warten" and now < active_until:
                        due = False
                if due and not pending_stop:
                    # Prio: offene Chatfrage (→ LLM) > Kommando-Aufgabe (Code) > Plan-Warteschlange > Autopilot > LLM
                    auto_item = None
                    chat_open = bool(gate.pending) or bool(gate.force)
                    if chat_open or task or plan_queue:
                        pilot.cancel()
                    if not chat_open:
                        if task is not None:
                            auto_item = _task_item(now)
                            if auto_item is None:
                                continue
                        if auto_item is None and task is None and plan_queue:
                            mv = plan_queue.pop(0)
                            auto_item = {"action": dict(mv, denken="", sagen="", notiz="", merk="", plan=[]),
                                         "warnings": [], "raw": "", "latency_s": 0.0, "prompt_tokens": 0,
                                         "out_tokens": 0, "tok_per_s": 0.0, "state_text": "", "source": "queue"}
                        if (auto_item is None and summary.get("question") and not cancelled
                                and not args.no_autopilot and ticks_run and pilot.goal is None
                                and not summary["sleep"] and needs.v["muedigkeit"] < .8 and pilot.still < 25):
                            move, check = planning.next_action(summary["question"],
                                (state.x,state.y,state.yaw),W.nav_grid(),W.cell_of,pilot.excluded)
                            auto_item = dict(action=move,check=check,warnings=[],raw="",latency_s=0.,
                                             prompt_tokens=0,out_tokens=0,tok_per_s=0.,
                                             state_text="",source="investigation")
                        if auto_item is None:
                            forced_rest = needs.v["muedigkeit"] >= .85 or (summary["sleep"] and needs.v["muedigkeit"] > .45)
                            if (args.no_autopilot or not ticks_run or (not forced_rest and
                                    (boredom >= 70 or last_new_objs or pilot.still >= 25))):
                                pilot.cancel()
                            else:
                                goal = candidate() if pilot.goal is None else None
                                scores = engine.call("predict", needs=needs.v, goal=goal)
                                weights = dict(needs.v, ruhe=scores["rest"])
                                if goal:
                                    weights["neugier"] = scores["explore"]+.02*goal[2]
                                if forced_rest:
                                    pilot.cancel()
                                    move = AU.action()
                                    scores = {"rest": max(.85, needs.v["muedigkeit"])}
                                else:
                                    move = pilot.select(weights, lambda: goal, mind.explore_bonus)
                                if not forced_rest and (pilot.goal is None or goal):
                                    scores["rest"] -= .1*min(pilot.repeats,3)
                                    if goal:
                                        scores["explore"] += mind.explore_bonus
                                elif not forced_rest:
                                    scores = {}
                                if move is None and needs.v["muedigkeit"] < .75:
                                    places = engine.call("places", tick=tick, pose=[state.x,state.y,state.yaw])
                                    other = motivation.revisit(W.nav_grid(), (state.x,state.y), places, W.cell_of, pilot.excluded)
                                    if other:
                                        scores["revisit"] = engine.call("revisit_score", needs=needs.v, length=other[2])
                                        if scores["revisit"] >= max(.45,scores["rest"]):
                                            pilot.goal, pilot.goal_kind = other[:2], "revisit"
                                            move = AU.action(pilot.goal)
                                            move["motiv"] = "vertrauten Ort erneut besuchen"
                                if move:
                                    auto_item = dict(action=move, warnings=[], raw="", latency_s=0.0,
                                                     prompt_tokens=0, out_tokens=0, tok_per_s=0.0,
                                                     state_text="", source="autopilot", forced_rest=forced_rest)
                    if args.background and auto_item is None:
                        a = AU.action()
                        if chat_open:
                            a["sagen"] = "Im Hintergrund ist das Sprachmodell ausgeschaltet."
                        auto_item = dict(action=a, warnings=[], raw="", latency_s=0.,
                                         prompt_tokens=0, out_tokens=0, tok_per_s=0.,
                                         state_text="", source="background")
                    if auto_item is not None:
                        result_q.put(auto_item)
                        last_tick_start = now
                        inflight = True
                        evt({"evt": auto_item["source"], "tick": tick + 1})
                    else:
                        if args.server and not args.fake_brain and now - last_health >= 1.5:
                            last_health = now
                            if not health_ok(args.server):
                                if not server_dead_logged:
                                    server_dead_logged = True
                                    evt({"evt": "health_fail", "tick": tick})
                                    trace.emit("health_fail", tick, message_id=gate.current_id)
                                cooldown_until = now + 2.0
                                continue
                            server_dead_logged = False
                        tick_no = tick + 1
                        frame = logger.frame_path(tick_no)
                        t0 = time.time()
                        if native:
                            if not native.frame(state, frame):
                                continue
                        else:
                            S.setup_world_objects(state, world)
                            if obs:
                                S.set_observer(obs["x"], obs["y"], obs["yaw"])
                            else:
                                S.set_observer(None)
                            S.use_char_camera()
                            O.render_pov(frame)
                        render_ms_last = (time.time() - t0) * 1000.0
                        logger.copy_current(frame)
                        kw = mind.keywords(" ".join(gate.pending[:1])) if gate.pending else []
                        kw += mind.keywords(notebook)
                        kw = kw or None
                        self_lines = mind.format_self_lines()
                        handoff_lines = cm.handoff_lines()
                        remarkable_lines = cm.remarkable_lines(kw=kw, limit=4)
                        chat_hist = cm.chat_history_lines(4, exclude={ref for _, ref in gate.pending_meta},
                                                          chars=360 if chat_open else 120)
                        mem_entries = mind.memory_entries(kw=kw, k=2)
                        mem_lines = [mind.format_memory_line(e, tick_no) for e in mem_entries]
                        mem_ids = [e.get("id") for e in mem_entries]
                        # DELTA: unveränderte Kontextblöcke nicht jedes Mal neu schicken (Tokens sparen)
                        mem_sig = [re.sub(r"\[vor \d+ (Tick|Ticks)\]", "[vor N]", x) for x in mem_lines]
                        ctx_sig = json.dumps([self_lines, handoff_lines, remarkable_lines, chat_hist, mem_sig],
                                             ensure_ascii=False, sort_keys=True)
                        if ctx_sig == last_ctx_sig and not gate.pending and not gate.force:
                            delta_line = "(Selbstbild, Handoff, Erinnerungen und Chatverlauf sind unverändert seit dem letzten Tick.)"
                            self_lines, handoff_lines, remarkable_lines, chat_hist, mem_lines = [], [], [], [], []
                            mem_ids = []
                        else:
                            delta_line = ""
                            last_ctx_sig = ctx_sig
                        # EXPLORE: Repetitions-Wächter
                        rut = P.rut_score(act_hist, pos_hist)
                        hint = _hint(act_hist, pos_hist, last_collided, boredom, last_result.get("message", ""))
                        if rut["rut"]:
                            hint = (hint + " " + rut["text"]).strip()
                        # CLASSIFY: Stufe wählen (skip = Autopilot/Warteschlange oben, fast = kurze Antwort, quality = voll)
                        stufe = "fast" if (not gate.pending and not gate.force and boredom < 35.0 and not rut["rut"]
                                           and last_akt in ("warten", "gehen", "drehen")) else "quality"
                        # ADAPT: Herzschlag an Müdigkeit/Neugier anpassen
                        heartbeat = P.heartbeat_factor(needs)
                        task_line = (f"Auftrag: {task['label']} — du bist unterwegs."
                                     if task else "")
                        # Kontext ohne Vorgaben: keine Langeweile-/Bedürfnis-Daueranzeige, keine
                        # Handlungsempfehlungen oder Positionen anderer Figuren.
                        boredom_line = ""
                        gate_lines = gate.state_lines()
                        observer_line_txt = ""  # The rendered POV is the only evidence for a visible figure.
                        needs_line = P.needs_signal_line(needs)
                        offers_line = ""
                        skills_line = P.skills_line(skills)
                        state_text = O.build_life_state_text(
                            state, world, tick_no, self_lines, boredom_line,
                            mem_lines, [], last_result, recent, notebook, hint,
                            observer_line_txt, handoff_lines, remarkable_lines, chat_hist,
                            needs_line=needs_line, offers_line=offers_line,
                            skills_line=skills_line, delta_line=delta_line, task_line=task_line)
                        last_tick_start = now
                        inflight = True
                        evt({"evt": "klassifiziert", "tick": tick_no, "stufe": stufe, "rut": rut["rut"], "heartbeat": heartbeat})
                        if summary.get("changes"):
                            notices = [(known[k]["name"][:40],kind) for k,kind in summary["changes"] if kind!="noticed"]
                            if notices:
                                state_text += "\nGemessene Kartenänderungen: "+repr(notices[:3])
                        episodes = engine.call("recall", query=" ".join(gate.pending[:1]), xy=[state.x,state.y])
                        # The journal may already contain the whole incoming batch.
                        # Don't replay pending questions or duplicate the visible dialogue.
                        if gate.pending:
                            waiting = {text[:240] for text in gate.pending}
                            episodes = [e for e in episodes if e["origin"] != "statement:observer"
                                        or (e["text"] not in waiting and not any(
                                            e["text"] in line for line in chat_hist))]
                        episode_lines = []
                        if episodes:
                            episode_lines = ["Ereigniserinnerungen (Aussagen sind unbestätigt): "+repr([
                                (m["tick"], "empfangen" if m["origin"] == "statement:observer" else m["origin"],
                                 m["text"][:90]) for m in episodes])]
                            state_text += "\n" + episode_lines[0]
                        interrupted = activity if gate_lines and tick - activity_tick <= 3 else []
                        if gate_lines:
                            state_text += "\n" + "\n".join(interrupted + gate_lines)
                        active_message = gate.current_id
                        active_channels = dict(self=self_lines, memory=mem_lines, history=chat_hist, activity=interrupted,
                                               handoff=handoff_lines, episodes=episode_lines, notebook=[notebook or ""])
                        client = trace.bind(brain, tick_no, "chat" if chat_open else "action", active_message,
                                            queued=len(gate.pending), memory_ids=mem_ids,
                                            state_chars=len(state_text), current_last=bool(gate_lines and state_text.endswith(gate_lines[0])),
                                            channel_chars={k: sum(map(len, v)) for k,v in active_channels.items()})
                        if not args.no_resident_tools and not args.fake_brain:
                            current_pose = [state.x, state.y, state.yaw]
                            if native:
                                visible = native.visible
                            else:
                                visible, _ = eyes.scan(current_pose, {}) if W.OBJECTS_READY else ({}, [])
                            client.resident_tools = RT.Snapshot.capture(
                                state, needs, mind.memory, trail=trail, seen=visible, notebook=notebook,
                                world=W.NAME, tick=tick_no, history=history, archive_full=archive_full)
                        client.native_actions = bool(native)
                        active_request = client.request_id
                        # keine vorformulierte Gefühls-/Fokus-Ansage mehr im Zustandstext
                        sim_line = ""
                        # KONTEXT-AUDIT (Phase 1): nur messen — der Zustandstext oben bleibt unverändert
                        if policy.get("context_audit", {}).get("enabled", True):
                            try:
                                _sections = {
                                    "self": list(self_lines), "handoff": list(handoff_lines),
                                    "remarkable": list(remarkable_lines), "memory": list(mem_lines),
                                    "chat_history": list(chat_hist), "chat_current": list(gate_lines),
                                    "needs": [x for x in (needs_line, offers_line, skills_line) if x],
                                    "observer": [observer_line_txt] if observer_line_txt else [],
                                    "task": [task_line] if task_line else [], "episodes": list(episode_lines),
                                    "simulation": [], "delta": [delta_line] if delta_line else [],
                                    "hint": [hint] if hint else [],
                                    "notebook": [f"Notizbuch: {notebook}"] if notebook else [],
                                    "recent": list(recent) + interrupted + [f"Letzte Aktion: {last_result.get('message', '')}"],
                                }
                                _ca_cfg = policy.get("context_audit", {}) or {}
                                _audit = CA.build_audit(
                                    tick_no, _sections, total_chars=len(state_text),
                                    budget_tokens_est=_ca_cfg.get("budget_tokens_est", 1400),
                                    memory_ids=mem_ids,
                                    remarkable_served=[re.sub(r"^Unverlierbar: ", "", str(x)) for x in remarkable_lines],
                                    duplicate_threshold=float(_ca_cfg.get("duplicate_threshold", 0.65)))
                                _audit.update(request_id=active_request, message_id=active_message)
                                _append_jsonl(audit_log, _audit)
                                audits_by_tick[tick_no] = _audit
                                if len(audits_by_tick) > 20:
                                    for _old in sorted(audits_by_tick)[:-10]:
                                        audits_by_tick.pop(_old, None)
                            except Exception as _e:  # noqa: BLE001
                                evt({"evt": "context_audit_fehler", "error": f"{type(_e).__name__}: {_e}"[:160]})
                        deadline = time.time() + 55.
                        client.decision_cancelled = lambda end=deadline: (
                            stale_decision or pending_stop or time.time() > end)
                        scheduler.submit(100 if chat_open else 85, _decide_worker,
                                         client, frame, state_text, result_q, stufe == "fast",
                                         args.intents and not chat_open, deadline)

            # --- Anzeige/Live-Zustand ---
            if now - last_live_write >= 0.1:
                write_live(now)
                last_live_write = now
            if now - last_world_write >= 0.25:
                save_world_now(now)
                last_world_write = now

            if now - last_cadence >= 1.0:
                evt({"evt": "cadence", "hz": round(iters / (now - last_cadence), 1), "tick": tick})
                iters = 0
                last_cadence = now

            time.sleep(1.0 / LOOP_HZ)

        trace.emit("stopping", tick, pending=[i for i, _ in gate.pending_meta], failures=trace.failures)
        try:
            RS.write_run_summary(run_dir, policy=policy, phase="stopping")
        except Exception as e:
            evt({"evt": "runsummary_fehler", "phase": "stopping", "error": str(e)[:160]})
        mind.save_needs(needs.v)
        scheduler.close()
        scheduler = None
        # --- Abschluss (stop): erst Handoff, dann Reflexion — seriell (GPU: parallel wäre langsamer) ---
        if deferred is not None:
            since_handoff = deferred.batch(since_handoff)
        editing = native and native.command() == "edit"
        if not editing and not args.background and len(since_handoff) > 0:
            cm.fallback_handoff(since_handoff, tick, (state.x, state.y))   # Not-Handoff schreiben, gleich ggf. überschreiben
            try:
                mt, _ = CM.build_memory_input(mind, cm, tick, since_handoff, boredom, pos=(state.x, state.y))
                final_client = trace.bind(brain, tick, "handoff", final=True)
                hres = final_client.memory_update(mt)
                mind.set_runtime_context(model=final_client.response_model or trace.model)
                cm.add_handoff(hres, tick)
                applied = cm.apply_llm_consolidation(hres, tick, mt.accepted.ids)
                cstats = cm.consolidate(tick)
                evt({"evt": "handoff", "tick": tick, "final": True, "consolidate": cstats, "llm": applied})
            except Exception as e:  # noqa: BLE001
                evt({"evt": "handoff_fehler", "error": f"{type(e).__name__}: {e}"[:200]})
        if not editing and not args.background and len(recent_ticks) > 0:
            try:
                final_client = trace.bind(brain, tick, "reflection", final=True)
                res_ref = final_client.reflect(build_reflection_input(mind, tick, boredom, recent_ticks))
                mind.set_runtime_context(model=final_client.response_model or trace.model)
                mind.merge_reflection(res_ref, tick)
                evt({"evt": "reflexion", "changes": ["final"]})
            except Exception as e:  # noqa: BLE001
                evt({"evt": "reflexion_fehler", "error": f"{type(e).__name__}: {e}"[:200]})
        write_live(time.time())
        meta.update({"ticks": tick, "ticks_dieser_lauf": ticks_run, "gestoppt": True, "error": None,
                     "dauer_s": round(time.time() - started, 1), "boredom": boredom,
                     "final": {"x": round(state.x, 3), "y": round(state.y, 3), "yaw": round(state.yaw, 1)},
                     "finished_at": iso_now()})
        logger.write_meta(meta)
        evt({"evt": "stop", "tick": tick})
        trace.emit("stop", tick, model=trace.model, failures=trace.failures, **CD.profile_flags(mind.self_data))
        _drain_memory_policy()
        try:
            RS.write_run_summary(run_dir, mind=mind, policy=policy)
        except Exception as e:  # noqa: BLE001
            evt({"evt": "runsummary_fehler", "error": f"{type(e).__name__}: {e}"[:160]})
        for _fh in (loop_log, gate_log, audit_log, policy_log):
            try:
                _fh.close()
            except Exception:  # noqa: BLE001
                pass
        logger.close()
        live_log.close()
        print("LIVE_OK", json.dumps({k: meta[k] for k in ("ticks", "ticks_dieser_lauf", "dauer_s", "gestoppt")}))
        return 0
    except Exception as e:  # noqa: BLE001
        err = traceback.format_exc()
        meta.update({"error": err[-2000:], "ticks": meta.get("ticks", 0), "dauer_s": round(time.time() - started, 1)})
        try:
            logger.write_meta(meta)
        except Exception:  # noqa: BLE001
            pass
        print("LIVE_ERROR", e)
        print(err)
        try:
            logger.close()
            live_log.close()
        except Exception:  # noqa: BLE001
            pass
        return 1
    finally:
        for _fh in (deferred, loop_log, gate_log, audit_log, policy_log):
            try:
                if _fh:
                    _fh.close()
            except Exception:  # noqa: BLE001
                pass
        if scheduler:
            scheduler.close()
        if engine:
            engine.call("close")


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    sys.exit(main(argv))
