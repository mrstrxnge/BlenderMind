"""Echtzeit-Kern für den Lebensmodus (pur, ohne bpy): Playback, Tick-Fälligkeit, ChatGate."""
import math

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
            body[side+"z"] = W.height_at(fx,fy)+lift
        return body

    def visual_pose(self, now):
        # Reparameterise along the checked polyline, never cut corners.
        if self.segs and self.duration and self.t0 < now < self.end_t:
            t = (now-self.t0)/self.duration
            now = self.t0 + self.duration*t*t*(3-2*t)
        return self.lookahead(now)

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
    """Offene Beobachter-Nachrichten ↔ Antworten des Wesens."""

    GENERIC = {"hallo", "hi", "hey", "moin", "servus", "hallo!", "hi!",
               "hallo, wie geht es dir?", "hallo wie geht es dir?", "wie geht es dir?",
               "hallo! wie geht es dir?", "hallo, wie geht's?", "hallo wie geht's?"}

    def __init__(self):
        self.pending = []
        self.force = False
        self.tries = 0
        self.last_answers = []
        # Phase 1: Protokoll der Eingriffe (nur beobachten, Verhalten unverändert)
        self.events = []

    def receive(self, texts, mind, tick):
        got = [t for t in (texts or []) if isinstance(t, str) and t.strip()]
        for text in got:
            text = text.strip()[:2000]
            self.pending.append(text)
            mind.add_chat("beobachter", text)
            mind.add_memory("gespraech", "Beobachter: " + text, tick, origin="statement_other",
                            epistemic_status="unconfirmed",
                            evidence_refs=[{"kind": "chat_message", "von": "beobachter", "tick": tick}])
        if got:
            self.force = True
            self.tries = 0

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
        self.events.append(ev)
        if len(self.events) > 200:
            self.events = self.events[-200:]
        return ev

    def state_lines(self):
        lines = [f"Beobachter sagt: „{t}“" for t in self.pending[:3]]
        if lines:
            last = self.pending[-1].replace("„", "").replace("“", "").replace("\n", " ")[:160]
            lines.append(
                f"AUFGABE JETZT: Der Beobachter hat dir geschrieben: „{last}“. "
                "Setze `sagen` = deine direkte, inhaltliche Antwort darauf (Deutsch, gern ausführlich bis ~200 Wörter; keine Gegenfrage nach dem Ort des Beobachters). "
                "Kein Smalltalk wie „Hallo, wie geht es dir?“, wiederhole nicht, was du schon gesagt hast. "
                "Will er, dass du zu ihm kommst? Dann wähle zusätzlich `aktion` = zu_beobachter (dauer_s 3).")
            if self.tries > 0:
                lines.append("WICHTIG: Deine letzte Antwort war keine echte Antwort auf die Nachricht — "
                             "antworte jetzt KONKRET auf das, was der Beobachter gefragt hat.")
        return lines

    @staticmethod
    def _norm(text):
        """Kleinschreibung, Satzzeichen/Striche weg, Leerraum normalisieren (für Floskel-/Wiederholungsvergleich)."""
        t = "".join(c if (c.isalnum() or c.isspace()) else " " for c in text.lower())
        return " ".join(t.split())

    def answer_with(self, sagen, tick, mind):
        """Wenn eine Nachricht offen ist und das Wesen spricht: ablegen und für beantwortet erklären.
        Reine Grüße oder Wiederholungen der letzten Antworten gelten nicht als Antwort (bis 3 Versuche).

        Phase 1: jeder Eingriff wird protokolliert (Original, Typ, Aktion, Retries, veröffentlichte Antwort),
        das Verhalten selbst bleibt exakt wie vorher."""
        sagen = (sagen or "").strip()
        if not self.pending:
            return False
        prompt_snip = str(self.pending[-1])[:160] if self.pending else ""
        if not sagen:
            self._event(tick=tick, original="", kind="empty", action="no_answer", attempt=self.tries + 1,
                        retries=self.tries, published=None, pending_prompt=prompt_snip)
            return False
        norm = self._norm(sagen)
        generic = norm in {self._norm(g) for g in self.GENERIC}
        repeat = norm in self.last_answers[-3:]
        bad = generic or repeat
        kind = "generic" if generic else ("exact_repeat" if repeat else "")
        if bad and self.tries < 3:
            self.tries += 1
            self._event(tick=tick, original=sagen, kind=kind, action="discard_retry", attempt=self.tries,
                        retries=self.tries, published=None, pending_prompt=prompt_snip)
            return False
        mind.add_chat("wesen", sagen)
        mind.add_memory("gespraech", "Ich: " + sagen, tick, origin="statement_self",
                        epistemic_status="unconfirmed",
                        evidence_refs=[{"kind": "chat_message", "von": "wesen", "tick": tick}])
        self.last_answers.append(norm)
        action = "published_after_max_tries" if bad else "published"
        self._event(tick=tick, original=sagen, kind=kind, action=action, attempt=self.tries + 1,
                    retries=self.tries, published=sagen, pending_prompt=prompt_snip)
        self.pending.clear()
        self.force = False
        self.tries = 0
        return True
