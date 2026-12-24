"""Pino-Prinzipien: deterministische Bedürfnisse, Angebote, Autopilot-Regel, Fähigkeiten.

Alles hier ist pur (kein bpy, kein LLM). Das Modell entscheidet Züge, aber was es *fühlt*
(Bedürfnisse) und was gerade *ansteht* (Angebot), rechnet die Welt sekündlich aus —
wie bei Pino (pinos.world/facts): "The model doesn't decide his needs and feelings".
"""
import random

NEEDS = ("muedigkeit", "neugier", "gesellschaft", "ausdruck", "ruhe")
LABEL = {"muedigkeit": "Müdigkeit", "neugier": "Neugier", "gesellschaft": "Gesellschaft",
         "ausdruck": "Ausdruck", "ruhe": "Ruhe"}
START = {"muedigkeit": 0.25, "neugier": 0.55, "gesellschaft": 0.40, "ausdruck": 0.35, "ruhe": 0.35}


def _clamp(v):
    return max(0.0, min(1.0, float(v)))


class Needs:
    """Bedürfnis-Druck 0..1 je Bedürfnis (hoch = zieht stark). Läuft ohne Modell."""

    def __init__(self, values=None):
        src = values or {}
        self.v = {k: _clamp(src.get(k, START[k])) for k in NEEDS}

    def step(self, dt, akt="", new_cell=False, new_objects=0, chat=0, malen=False, sagte=False):
        dt = max(0.0, float(dt))
        v = self.v
        resting = akt == "warten"
        walking = akt in ("gehen", "gehe_nach")
        # Drift (pro Sekunde)
        v["muedigkeit"] += dt * (-0.010 if resting else (0.0016 if walking else 0.0007))
        v["neugier"] += dt * 0.0009
        v["gesellschaft"] += dt * 0.0007
        v["ausdruck"] += dt * 0.0008
        v["ruhe"] += dt * (-0.010 if resting else (0.0018 if walking else 0.0006))
        # Ereignisse
        if new_cell:
            v["neugier"] -= 0.020
        if new_objects:
            v["neugier"] -= 0.04 * int(new_objects)
        if chat:
            v["gesellschaft"] -= 0.07 * int(chat)
            v["ausdruck"] -= 0.01 * int(chat)
        if sagte:
            v["gesellschaft"] -= 0.02
        if malen:
            v["ausdruck"] -= 0.25
        for k in NEEDS:
            v[k] = _clamp(v[k])
        return self.v

    def strongest(self):
        k = max(NEEDS, key=lambda x: self.v[x])
        return k, self.v[k]

    def to_dict(self):
        return {k: round(self.v[k], 3) for k in NEEDS}

    @classmethod
    def from_dict(cls, d):
        return cls(d or {})


def needs_text(needs):
    parts = " · ".join(f"{LABEL[k]} {needs.v[k]:.2f}" for k in NEEDS)
    top, val = needs.strongest()
    return f"Bedürfnisse: {parts} — stärkster Drang: {LABEL[top]} ({val:.2f})."


def offers(needs, world=None):
    """Konkrete Züge, die gerade offenstehen, sortiert nach stärkstem Drang (max. 3)."""
    order = sorted(NEEDS, key=lambda k: -needs.v[k])
    out = []

    def target(k):
        try:
            from . import worlddata as W
            names = list(W.SIGHT_OBJECTS)[:6]
        except Exception:  # noqa: BLE001
            names = []
        return names[int(needs.v[k] * 100) % len(names)] if names else "huette"

    for k in order:
        if len(out) >= 3:
            break
        if k == "muedigkeit" and needs.v[k] >= 0.35:
            out.append("warten 3 s (ausruhen — Müdigkeit sinkt)")
        elif k == "neugier" and needs.v[k] >= 0.45:
            out.append("gehe_nach zu einem Ort, den du noch nicht kennst (z. B. " + target(k) + ")")
        elif k == "ausdruck" and needs.v[k] >= 0.45:
            out.append('malen (motiv: z. B. "Wald" oder "Feuerstelle")')
        elif k == "gesellschaft" and needs.v[k] >= 0.45:
            out.append("sagen (dem Beobachter etwas erzählen) oder zu ihm gehen")
        elif k == "ruhe" and needs.v[k] >= 0.45:
            out.append("warten 2 s (still stehen und schauen)")
    return out


def offers_line(needs, world=None):
    o = offers(needs, world)
    return ("Angebot: " + " · ".join(o)) if o else ""


def autopilot_ok(last_akt, new_objects, new_cell, pending_chat, boredom, still=0, max_still=25):
    """Pino-Regel: Wenn nichts Neues passiert, läuft der letzte Zug weiter — kein Modellaufruf.

    `still` = Anzahl der Autopilot-Runden in Folge (danach wird wieder das Modell gefragt)."""
    if pending_chat or int(new_objects or 0) > 0 or new_cell:
        return False
    if last_akt not in ("warten", "malen"):
        return False
    if float(boredom) >= 70.0:
        return False
    return int(still) < int(max_still)


def practice(skills, akt=None, new_cell=False, chat=False):
    """Übung macht Fähigkeiten (0..1) — wie Pinos 'how practised he is'."""
    s = dict(skills or {})

    def add(k, v):
        s[k] = round(min(1.0, float(s.get(k, 0.0)) + v), 3)

    if akt == "malen":
        add("malen", 0.05)
    if akt == "gehe_nach":
        add("navigation", 0.01)
    if new_cell:
        add("erkunden", 0.02)
    if chat:
        add("reden", 0.03)
    return s


def skills_line(skills):
    if not skills:
        return ""
    parts = " · ".join(f"{k} {float(v):.2f}" for k, v in sorted(skills.items(), key=lambda kv: -kv[1]))
    return f"Fähigkeiten: {parts}."
