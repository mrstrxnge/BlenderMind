"""Pino-Prinzipien: deterministische Bedürfnisse, Angebote, Autopilot-Regel, Fähigkeiten.

Alles hier ist pur (kein bpy, kein LLM). Das Modell entscheidet Züge, aber was es *fühlt*
(Bedürfnisse) und was gerade *ansteht* (Angebot), rechnet die Welt sekündlich aus —
wie bei Pino (pinos.world/facts): "The model doesn't decide his needs and feelings".
"""
import random

NEEDS = ("muedigkeit", "neugier", "gesellschaft", "ruhe")
LABEL = {"muedigkeit": "Müdigkeit", "neugier": "Neugier", "gesellschaft": "Gesellschaft", "ruhe": "Ruhe"}
START = {"muedigkeit": 0.25, "neugier": 0.55, "gesellschaft": 0.40, "ruhe": 0.35}


def _clamp(v):
    return max(0.0, min(1.0, float(v)))


class Needs:
    """Bedürfnis-Druck 0..1 je Bedürfnis (hoch = zieht stark). Läuft ohne Modell."""

    def __init__(self, values=None):
        src = values or {}
        self.v = {k: _clamp(src.get(k, START[k])) for k in NEEDS}

    def step(self, dt, akt="", new_cell=False, new_objects=0, chat=0, sagte=False):
        dt = max(0.0, float(dt))
        v = self.v
        resting = akt == "warten"
        walking = akt in ("gehen", "geh_zu", "zu_beobachter")
        # Drift (pro Sekunde)
        v["muedigkeit"] += dt * (-0.010 if resting else (0.0016 if walking else 0.0007))
        v["neugier"] += dt * 0.0009
        v["gesellschaft"] += dt * 0.0007
        v["ruhe"] += dt * (-0.010 if resting else (0.0018 if walking else 0.0006))
        # Ereignisse
        if new_cell:
            v["neugier"] -= 0.020
        if new_objects:
            v["neugier"] -= 0.04 * int(new_objects)
        if chat:
            v["gesellschaft"] -= 0.07 * int(chat)
        if sagte:
            v["gesellschaft"] -= 0.02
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
    """Konkrete Züge, die gerade offenstehen, sortiert nach stärkstem Drang (max. 3) — ohne Objektnamen."""
    order = sorted(NEEDS, key=lambda k: -needs.v[k])
    out = []
    for k in order:
        if len(out) >= 3:
            break
        if k == "muedigkeit" and needs.v[k] >= 0.35:
            out.append("warten 3 s (ausruhen — Müdigkeit sinkt)")
        elif k == "neugier" and needs.v[k] >= 0.45:
            out.append("geh weiter und schau dich um (gehen 0 2 und drehen)")
        elif k == "gesellschaft" and needs.v[k] >= 0.45:
            out.append("sagen (dem Beobachter etwas erzählen)")
            out.append("zu_beobachter (zu ihm gehen)")
        elif k == "ruhe" and needs.v[k] >= 0.45:
            out.append("warten 2 s (still stehen und schauen)")
    return out


def needs_signal_line(needs, threshold=0.70):
    """Situative, neutrale Körpersignale: nur starke Werte, als Zahlen — keine Deutung, kein Drang,
    keine Handlungsempfehlung. Unter der Schwelle bleibt die Zeile leer."""
    strong = []
    for k in ("muedigkeit", "neugier", "gesellschaft", "ruhe"):
        v = float(needs.v.get(k, 0.0))
        if v >= threshold:
            strong.append(f"{LABEL[k]} {v:.2f}")
    return ("Körperzustand: " + " · ".join(strong)) if strong else ""


def offers_line(needs, world=None):
    o = offers(needs, world)
    return ("Angebot: " + " · ".join(o)) if o else ""


def autopilot_ok(last_akt, new_objects, new_cell, pending_chat, boredom, still=0, max_still=25):
    """Pino-Regel: Wenn nichts Neues passiert, läuft der letzte Zug weiter — kein Modellaufruf.

    `still` = Anzahl der Autopilot-Runden in Folge (danach wird wieder das Modell gefragt)."""
    if pending_chat or int(new_objects or 0) > 0 or new_cell:
        return False
    if last_akt != "warten":
        return False
    if float(boredom) >= 70.0:
        return False
    return int(still) < int(max_still)


def practice(skills, akt=None, new_cell=False, chat=False):
    """Übung macht Fähigkeiten (0..1) — wie Pinos 'how practised he is'."""
    s = dict(skills or {})

    def add(k, v):
        s[k] = round(min(1.0, float(s.get(k, 0.0)) + v), 3)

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


def heartbeat_factor(needs):
    """ADAPT: Herzschlag an den Zustand anpassen (Pino: 'shift the heartbeat with energy')."""
    if needs.v.get("muedigkeit", 0.0) > 0.6:
        return 1.5
    if needs.v.get("neugier", 0.0) > 0.75:
        return 0.7
    return 1.0


def rut_score(act_hist, pos_hist):
    """EXPLORE: Repetitions-Wächter. True, wenn die letzten Züge im Kreis laufen.

    act_hist: [(aktion, richtung_grad), ...], pos_hist: [(x, y), ...]"""
    if len(act_hist) >= 4:
        last = act_hist[-4:]
        kinds = {a[0] for a in last}
        if kinds == {"drehen"}:
            return {"rut": True, "text": "Du drehst dich seit 4 Zügen im Kreis."}
        if len(kinds) == 1 and last[-1][0] in ("gehen",) and last[0][1] == last[1][1] == last[2][1]:
            return {"rut": True, "text": "Du läufst seit 4 Zügen in dieselbe Richtung."}
    if len(pos_hist) >= 6:
        xs = [p[0] for p in pos_hist[-6:]]
        ys = [p[1] for p in pos_hist[-6:]]
        if max(xs) - min(xs) < 0.8 and max(ys) - min(ys) < 0.8:
            return {"rut": True, "text": "Du kommst seit 5 Zügen nicht von der Stelle."}
    return {"rut": False, "text": ""}


def advance(needs, begin, end, action, start, stop):
    """Charge at most the last five seconds, split at action boundaries."""
    begin = max(begin, end - 5.0)
    left = min(end, max(begin, start))
    right = min(end, max(left, stop))
    for duration, kind in ((left - begin, ""), (right - left, action), (end - right, "")):
        if duration > 0:
            needs.step(duration, akt=kind)
