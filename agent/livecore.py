"""Echtzeit-Kern für den Lebensmodus (pur, ohne bpy): Playback, Tick-Fälligkeit, ChatGate."""
import hashlib
import json
import math
import os
import time

from . import act as A
from . import worlddata as W


class Playback:
    """Spielt die laufende Aktion in Echtzeit ab (Bahn interpolieren), während
    der Zustand (CharState/World) schon am Aktionsende steht."""

    def __init__(self, state, world):
        self.state = state
        self.world = world
        self.active = False
        self.t0 = 0.0
        self.end_t = 0.0
        self.a = (state.x, state.y, state.yaw)
        self.b = self.a
        self.dyaw = 0.0
        self.duration = 0.0
        self.last_action = None
        self.last_result = None
        self.segs = None

    @property
    def busy(self):
        return self.active

    def start(self, action, now):
        """Aktion ausführen und Bahn merken. Rückgabe: Ergebnis von act.apply_action."""
        a = (self.state.x, self.state.y, self.state.yaw)
        result = A.apply_action(self.state, self.world, action)
        b = (self.state.x, self.state.y, self.state.yaw)
        dur = 0.0
        if action.get("aktion") in ("gehen", "drehen", "zu_beobachter"):
            dur = float(action.get("dauer_s") or 0.0)
        self.segs = None
        path = result.get("path")
        if path and len(path) >= 2:
            segs = []
            t = 0.0
            for i in range(1, len(path)):
                x0, y0, yaw0 = path[i - 1]
                x1, y1, yaw1 = path[i]
                d = ((x1 - x0) ** 2 + (y1 - y0) ** 2) ** 0.5
                dt = d / W.SPEED if W.SPEED > 0 else 0.0
                segs.append((t, t + dt, x0, y0, yaw0, x1, y1, yaw1))
                t += dt
            self.segs = segs
            dur = t
        self.a, self.b = a, b
        self.dyaw = A.normalize_yaw(b[2] - a[2])
        self.t0 = float(now)
        self.duration = max(0.0, dur)
        self.end_t = self.t0 + self.duration
        self.active = self.duration > 0.0
        self.last_action = action
        self.last_result = result
        return result

    def display(self, now):
        """Sichtbare Position/Blick zum Zeitpunkt now (für Szene + live.json)."""
        if not self.active:
            return (self.state.x, self.state.y, self.state.yaw)
        if self.segs:
            el = min(self.duration, max(0.0, (now - self.t0)))
            for (t0, t1, x0, y0, yaw0, x1, y1, yaw1) in self.segs:
                if el <= t1 + 1e-9:
                    f = 0.0 if t1 <= t0 else min(1.0, max(0.0, (el - t0) / (t1 - t0)))
                    dyaw = A.normalize_yaw(yaw1 - yaw0)
                    return (x0 + (x1 - x0) * f, y0 + (y1 - y0) * f, A.normalize_yaw(yaw0 + dyaw * f))
            last = self.segs[-1]
            return (last[5], last[6], last[7])
        if self.duration <= 0.0:
            frac = 1.0
        else:
            frac = min(1.0, max(0.0, (now - self.t0) / self.duration))
        x = self.a[0] + (self.b[0] - self.a[0]) * frac
        y = self.a[1] + (self.b[1] - self.a[1]) * frac
        yaw = A.normalize_yaw(self.a[2] + self.dyaw * frac)
        return (x, y, yaw)

    def body(self, now, fatigue, arousal):
        walking = bool(self.segs and now < self.end_t)
        phase = (now-self.t0)*math.tau*1.6
        x,y,yaw = self.visual_pose(now)
        a = math.radians(yaw)
        body = dict(sway=.014*math.sin(phase) if walking else 0.,
                    lean=.045*fatigue + (.03*arousal if walking else 0.))
        for side, sign in (("L",-1),("R",1)):
            lateral = sign*.11
            forward = sign*.20*math.cos(phase) if walking else 0.
            fx = x + lateral*math.cos(a)+forward*math.sin(a)
            fy = y - lateral*math.sin(a)+forward*math.cos(a)
            lift = .08*max(0.,-sign*math.sin(phase)) if walking else 0.
            body[side+"x"],body[side+"y"] = fx,fy
            # The native unrigged actor stands at its center. A decorative foot
            # offset can extend outside the supported footprint near a drop.
            floor = W.height_at(x,y) if W.CITY.get("native_version") else W.height_at(fx,fy)
            body[side+"z"] = floor+lift
        return body

    def checkpoint_pose(self, now):
        """Use exactly the displayed curve until the exact logical endpoint is reached."""
        if self.done(now):
            return self.state.x, self.state.y, self.state.yaw
        return self.visual_pose(now)

    def freeze(self, now):
        self.state.x, self.state.y, self.state.yaw = self.checkpoint_pose(now)
        self.active = False
        self.segs = None
        self.end_t = now

    def visual_time(self, now):
        # Reparameterise along the checked polyline, never cut corners.
        if self.segs and self.duration and self.t0 < now < self.end_t:
            t = (now-self.t0)/self.duration
            now = self.t0 + self.duration*t*t*(3-2*t)
        return now

    def visual_pose(self, now):
        return self.lookahead(self.visual_time(now))

    def lookahead(self, now):
        """Nur die sichtbare Blickrichtung verändern, nie Bahn oder CharState."""
        x, y, yaw = self.display(now)
        if not self.segs or now >= self.end_t:
            return x, y, yaw
        tx, ty, _ = self.display(min(now + .9, self.end_t))
        if math.hypot(tx - x, ty - y) >= .01:
            yaw = A.normalize_yaw(math.degrees(math.atan2(tx - x, ty - y)))
        return x, y, yaw

    def done(self, now):
        return (not self.active) or now >= self.end_t

    def shift(self, dt):
        """Pause: Zeiten um dt verschieben, damit die Aktion dort weiterläuft, wo sie war."""
        if self.active:
            self.t0 += dt
            self.end_t += dt


def tick_due(now, playback_done, inflight, last_tick_start, min_tick_s, paused, forced=False):
    """Darf jetzt ein neuer Tick starten?"""
    if paused or inflight or not playback_done:
        return False
    if not forced and (now - float(last_tick_start)) < float(min_tick_s):
        return False
    return True


class ChatGate:
    """Offene Beobachter-Nachrichten ↔ Antworten des Bewohners.

    Überarbeitung 26.12. (Freiheit statt Filter): Das Gate verwirft NICHT mehr. Jede nicht-leere
    Antwort wird veröffentlicht — auch ein kurzes „Hi!“ oder eine Wiederholung. `kind` klassifiziert
    nur noch für Diagnose/Telemetrie (greeting/exact_repeat/empty). Bleibt `sagen` zweimal leer,
    wird die offene Nachricht aus der Warteschlange genommen (sie bleibt im Chatarchiv), damit
    Schweigen die Simulation nicht dauerhaft blockiert."""

    GREETINGS = {"hallo", "hi", "hey", "moin", "servus", "hallo!", "hi!",
                 "hallo, wie geht es dir?", "hallo wie geht es dir?", "wie geht es dir?",
                 "hallo! wie geht es dir?", "hallo, wie geht's?", "hallo wie geht's?"}
    GENERIC = GREETINGS  # alter Name (Kompatibilität)

    def __init__(self, history_path=None, model="", cross_session_filter=False):
        self.pending = []
        self.pending_meta = []
        self.failures = 0
        self.force = False
        self.tries = 0
        self.empty_tries = 0
        self.last_answers = []
        self.events = []
        # Phase 2D: persistente Historie (Profilzugehörig) — nur Diagnose/Vergleichbarkeit.
        # cross_session_filter beeinflusst nur noch die Diagnose-Klassifikation (exact_repeat),
        # nicht mehr die Veröffentlichung.
        self.history_path = history_path
        self.model = str(model or "")
        self.session_id = time.strftime("%Y%m%d-%H%M%S")
        self.cross_session_filter = bool(cross_session_filter)
        self.prev_session_answers = []
        if self.history_path and os.path.exists(self.history_path):
            try:
                with open(self.history_path, encoding="utf-8") as f:
                    for line in f:
                        line = line.strip()
                        if not line:
                            continue
                        try:
                            obj = json.loads(line)
                        except Exception:  # noqa: BLE001
                            continue
                        if isinstance(obj, dict) and isinstance(obj.get("text"), str):
                            self.prev_session_answers.append(self._norm(obj["text"]))
            except Exception:  # noqa: BLE001
                pass
        self.prev_session_answers = self.prev_session_answers[-50:]
        if self.cross_session_filter and self.prev_session_answers:
            self.last_answers = list(self.prev_session_answers[-3:])

    def _append_history(self, tick, sagen, norm):
        if not self.history_path:
            return
        rec = {"t": round(time.time(), 2), "tick": int(tick) if tick is not None else None,
               "session": self.session_id, "model": self.model, "text": str(sagen)[:240],
               "norm_sha1": hashlib.sha1(norm.encode("utf-8")).hexdigest()[:12]}
        try:
            os.makedirs(os.path.dirname(os.path.abspath(self.history_path)), exist_ok=True)
            with open(self.history_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(rec, ensure_ascii=False) + "\n")
                f.flush()
        except Exception:  # noqa: BLE001
            pass

    def receive(self, texts, mind, tick, message_ids=None):
        got = [t for t in (texts or []) if isinstance(t, str) and t.strip()]
        for index, text in enumerate(got):
            text = text.strip()[:2000]
            self.pending.append(text)
            # Chat-Entkopplung (Phase 2D): rohes Gespräch NUR im Chatarchiv (chat.jsonl)
            mid = message_ids[index] if message_ids else None
            entry = mind.add_chat("beobachter", text, message_id=mid)
            self.pending_meta.append((mid, id(entry)))
        if got and len(self.pending) == len(got):
            self.force = True
            self.tries = 0
            self.empty_tries = 0

    @property
    def current_id(self):
        return self.pending_meta[0][0] if self.pending_meta else None

    def _advance(self):
        self.failures = 0
        self.pending.pop(0)
        self.pending_meta.pop(0)
        self.force = bool(self.pending)
        self.empty_tries = self.tries = 0

    def model_failed(self):
        # A transport error is not silence. Bound retries so one bad input cannot block all others.
        self.failures += 1
        if self.failures >= 3:
            self._advance()
            return True
        return False

    def drain_events(self):
        """Gibt die seit dem letzten Aufruf protokollierten ChatGate-Ereignisse zurück."""
        out = list(self.events)
        self.events = []
        return out

    def _event(self, **kw):
        ev = {"tick": kw.get("tick"), "original": kw.get("original", ""), "kind": kw.get("kind", ""),
              "action": kw.get("action", ""), "try": kw.get("attempt", 0), "retries": kw.get("retries", 0),
              "published": kw.get("published"), "pending_prompt": kw.get("pending_prompt", ""),
              "tries_state": self.tries}
        ev.update(message_id=self.current_id, model=self.model, queued=len(self.pending))
        self.events.append(ev)
        if len(self.events) > 200:
            self.events = self.events[-200:]
        return ev

    def state_lines(self):
        """Nur die Nachrichten selbst — keine Aufgabe, kein Antwortzwang, keine Wortvorgaben."""
        return [f"Wahrgenommene Worte: „{t}“" for t in self.pending[:1]]

    @staticmethod
    def _norm(text):
        """Kleinschreibung, Satzzeichen/Striche weg, Leerraum normalisieren (nur für Diagnose)."""
        t = "".join(c if (c.isalnum() or c.isspace()) else " " for c in text.lower())
        return " ".join(t.split())

    def answer_with(self, sagen, tick, mind):
        """Jede nicht-leere Antwort wird veröffentlicht (kein Filter, kein Retry). Leer → no_answer;
        nach zwei leeren Zügen wird die offene Nachricht aus der Warteschlange genommen."""
        sagen = (sagen or "").strip()
        if not self.pending:
            return False
        prompt_snip = str(self.pending[0])[:160] if self.pending else ""
        if not sagen:
            self.empty_tries += 1
            self._event(tick=tick, original="", kind="empty", action="no_answer", attempt=self.empty_tries,
                        retries=0, published=None, pending_prompt=prompt_snip)
            if self.empty_tries >= 2:
                self._advance()
            return False
        norm = self._norm(sagen)
        kind = "greeting" if norm in {self._norm(g) for g in self.GREETINGS} else (
            "exact_repeat" if norm in self.last_answers[-3:] else "")
        mind.add_chat("wesen", sagen, reply_to=self.current_id)          # nur Chatarchiv (eine Quelle für das Gespräch)
        self._append_history(tick, sagen, norm)
        self.last_answers.append(norm)
        self._event(tick=tick, original=sagen, kind=kind, action="published", attempt=1,
                    retries=0, published=sagen, pending_prompt=prompt_snip)
        self._advance()
        return True
