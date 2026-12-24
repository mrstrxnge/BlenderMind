"""LLM-Gehirn: Schema, Systemprompt, Validierung, llama-server-Client. Kein bpy."""
import base64
import json
import time
import urllib.error
import urllib.request

from . import worlddata as W

ALLOWED_ACTIONS = ("gehen", "drehen", "greifen", "ablegen", "oeffnen", "warten")

ACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "denken": {"type": "string"},
        "sagen": {"type": "string"},
        "aktion": {"type": "string", "enum": list(ALLOWED_ACTIONS)},
        "richtung_grad": {"type": "integer"},
        "dauer_s": {"type": "number"},
        "ziel": {"type": ["string", "null"]},
        "notiz": {"type": "string"},
    },
    "required": ["denken", "sagen", "aktion", "richtung_grad", "dauer_s", "ziel", "notiz"],
    "additionalProperties": False,
}

SYSTEM_PROMPT = """Du bist ein neugieriger kleiner Roboter in einem Hof. Du hast einen Körper (Augenhöhe 1,6 m, Radius 0,3 m) und siehst die Welt nur durch deine Kamera.
Du bekommst pro Schritt GENAU EIN Bild aus deinen Augen und darunter deinen Zustand als Text.

So arbeitest du:
1. Schau auf das Bild. Überlege kurz, was du siehst und ob es zu deiner Aufgabe passt.
2. Wähle genau EINE Aktion.
3. Antworte NUR mit einem JSON-Objekt, ohne Erklärung, ohne Markdown, genau nach diesem Schema:
{"denken": "...", "sagen": "...", "aktion": "gehen"|"drehen"|"greifen"|"ablegen"|"oeffnen"|"warten", "richtung_grad": 0, "dauer_s": 1.0, "ziel": null, "notiz": "..."}

Felder:
- denken: dein kurzer, ehrlicher Gedanke (1–2 Sätze).
- sagen: was du laut sagst (1 Satz).
- aktion: eine der sechs Aktionen.
- richtung_grad: -180 bis 180, relativ zu deiner aktuellen Blickrichtung. 0 = geradeaus, -90 = links, 90 = rechts.
- dauer_s: 0.25 bis 3.0 Sekunden. Beim Gehen schaffst du 1,2 m pro Sekunde (3 s = 3,6 m).
- ziel: optional der Name eines Objekts (red_ball, blue_ball, table, crate_1, crate_2, tree, door) — nur bei greifen/ablegen/oeffnen nötig, sonst null.
- notiz: dein Notizbuch für spätere Schritte (was du gesehen hast, was du vorhast). Max. 300 Zeichen; es ersetzt die alte Notiz.

Aktionen:
- gehen: läuft in richtung_grad für dauer_s. Läuft gegen ein Hindernis, bleibst du stehen (steht dann im Zustand).
- drehen: dreht dich auf der Stelle um richtung_grad.
- greifen: nimmt einen Ball in Reichweite (max. 1,0 m Abstand) auf.
- ablegen: legt den getragenen Ball 0,6 m vor dir ab (auf den Tisch, wenn die Stelle auf der Tischplatte liegt).
- oeffnen: öffnet die Tür, wenn du nah genug dran bist (max. 1,5 m).
- warten: du bleibst stehen.

Regeln:
- Du siehst nur, was auf dem Bild ist, und weißt nur, was im Zustandstext steht. Erfinde keine Objekte.
- Entfernungen („Abstände") kommen aus dem Zustandstext, nicht aus dem Bild. Sie gelten für Hindernisse in Bodenhöhe im Bereich geradeaus/links/rechts.
- Ein Bild zeigt nur deinen Blick nach vorne. Was hinter dir liegt, siehst du nicht — drehe dich um, wenn du etwas suchst.
- Bewege dich in Schritten von 1–3 Sekunden und schau danach wieder auf dein neues Bild.
- Wenn du feststeckst oder etwas nicht klappt, ändere deine Strategie (andere Richtung, umdrehen, woanders suchen).
- Ziel ist die Aufgabe im Zustandstext. Bleibe bei der Aufgabe, bis du sie erledigt hast oder sicher bist, dass du sie nicht kannst.
- Sprich Deutsch."""


class BrainError(RuntimeError):
    pass


def validate_action(obj):
    """Prüft/klemmt eine Modell-Aktion. Rückgabe (action, warnings)."""
    if not isinstance(obj, dict):
        raise ValueError("Aktion ist kein JSON-Objekt")

    def _num(key, default):
        try:
            return float(obj.get(key, default) if obj.get(key) is not None else default)
        except (TypeError, ValueError):
            return None

    warnings = []
    aktion = obj.get("aktion")
    if aktion not in ALLOWED_ACTIONS:
        warnings.append(f"unbekannte Aktion {aktion!r} → warten")
        aktion = "warten"

    r = _num("richtung_grad", 0.0)
    if r is None:
        warnings.append("richtung_grad unlesbar → 0")
        r = 0.0
    ri = int(round(r))
    if ri != r or ri < -180 or ri > 180:
        if ri < -180:
            warnings.append(f"richtung_grad {r} < -180 → -180")
            ri = -180
        elif ri > 180:
            warnings.append(f"richtung_grad {r} > 180 → 180")
            ri = 180
        else:
            warnings.append(f"richtung_grad {r} gerundet → {ri}")

    d = _num("dauer_s", 1.0)
    if d is None:
        warnings.append("dauer_s unlesbar → 1.0")
        d = 1.0
    if d < 0.25:
        warnings.append(f"dauer_s {d} < 0.25 → 0.25")
        d = 0.25
    elif d > 3.0:
        warnings.append(f"dauer_s {d} > 3.0 → 3.0")
        d = 3.0
    d = round(d, 2)

    ziel = obj.get("ziel")
    if ziel is not None:
        if not isinstance(ziel, str) or ziel not in W.OBJECT_NAMES:
            warnings.append(f"ziel {ziel!r} unbekannt → null")
            ziel = None
        elif aktion not in ("greifen", "ablegen", "oeffnen"):
            ziel = None
    if aktion == "greifen" and ziel is None:
        ziel = None  # Auto-Auswahl per Reichweite

    action = {
        "denken": str(obj.get("denken") or "")[:600],
        "sagen": str(obj.get("sagen") or "")[:300],
        "aktion": aktion,
        "richtung_grad": ri,
        "dauer_s": d,
        "ziel": ziel,
        "notiz": str(obj.get("notiz") or "")[:300],
    }
    return action, warnings


class Brain:
    """HTTP-Client für llama-server (/v1/chat/completions)."""

    def __init__(self, server, tag="", timeout=180):
        self.server = server.rstrip("/")
        self.tag = tag
        self.timeout = timeout

    def _post(self, path, payload):
        req = urllib.request.Request(
            self.server + path, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=self.timeout) as resp:
            return json.loads(resp.read())

    def decide(self, png_path, state_text, task_text=""):
        """Bild + Zustand → validierte Aktion. Wirft BrainError nach 2 Fehlversuchen."""
        with open(png_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        user_text = state_text + "\nBeschreibe kurz, was du siehst, und wähle deine nächste Aktion."
        messages = [
            {"role": "system", "content": SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "text", "text": user_text},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}},
            ]},
        ]
        payload = {
            "messages": messages, "temperature": 0.2, "max_tokens": 300,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "action", "schema": ACTION_SCHEMA, "strict": True}},
        }
        last_err = None
        for attempt in range(2):
            t0 = time.time()
            try:
                res = self._post("/v1/chat/completions", payload)
                dt = time.time() - t0
                msg = res["choices"][0]["message"]
                content = (msg.get("content") or "").strip()
                obj = json.loads(content)
                action, warnings = validate_action(obj)
                usage = res.get("usage") or {}
                timings = res.get("timings") or {}
                return {
                    "raw": content, "action": action, "warnings": warnings,
                    "latency_s": round(dt, 2),
                    "prompt_tokens": int(usage.get("prompt_tokens") or 0),
                    "out_tokens": int(usage.get("completion_tokens") or 0),
                    "tok_per_s": round(float(timings.get("predicted_per_second") or 0.0), 1),
                }
            except Exception as e:  # Netzwerk, JSON, Schema
                last_err = e
                if attempt == 0:
                    messages[1]["content"][0]["text"] += "\n(Wichtig: Antworte NUR mit gültigem JSON genau nach Schema.)"
        raise BrainError(f"LLM-Antwort unbrauchbar nach 2 Versuchen: {last_err}")
