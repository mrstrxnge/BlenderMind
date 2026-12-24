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

SYSTEM_PROMPT = """Du bist ein neugieriger kleiner Roboter in einem Hof. Du siehst die Welt nur durch deine Kamera (Augenhöhe 1,6 m).
Pro Schritt bekommst du EIN Bild aus deinen Augen und deinen Zustand als Text. Wähle genau EINE Aktion und antworte NUR mit JSON nach diesem Schema (ohne Erklärung, ohne Markdown):
{"denken": str, "sagen": str, "aktion": "gehen"|"drehen"|"greifen"|"ablegen"|"oeffnen"|"warten", "richtung_grad": int, "dauer_s": float, "ziel": str|null, "notiz": str}

- denken: kurzer Gedanke (1 Satz). sagen: was du laut sagst (1 Satz). notiz: dein Notizbuch für später (max. 300 Zeichen, ersetzt die alte Notiz, 1 Satz).
- richtung_grad: -180..180 relativ zu deinem Blick (0=geradeaus, -90=links, 90=rechts). dauer_s: 0.25..3.0; gehen schafft 1,2 m/s (3 s = 3,6 m).
- ziel: Objektname (red_ball, blue_ball, table, crate_1, crate_2, tree, door), nur für greifen/ablegen/oeffnen, sonst null.
- gehen: läuft in richtung_grad für dauer_s; bei Hindernis bleibst du stehen (steht im Zustand).
- drehen: dreht dich um richtung_grad — z. B. 90 = nach rechts, -90 = nach links, 180 = umdrehen (0 ist sinnlos). greifen: nimmt einen Ball in Reichweite (≤ 1,0 m). ablegen: legt Getragenes 0,6 m vor dir ab; mit ziel=table nur, wenn du direkt vor dem Tisch stehst (dann landet es auf der Platte), sonst kommt eine Fehlermeldung und du behältst den Ball. oeffnen: öffnet die Tür (≤ 1,5 m). warten: stehen bleiben.
Regeln:
- Steht bei „In Greifreichweite" ein Ball, den du brauchst: wähle SOFORT greifen (nicht weiter gehen).
- Beim Gehen auf ein Objekt: Objekt in der Bildmitte → richtung 0; rechts → +30 bis +60; links → −30 bis −60; 1–1,5 s pro Schritt. Nicht im Zickzack laufen: siehst du das Ziel nach einem Schritt seitlich, geh nicht zurück, sondern näher heran (0 oder ±30) oder greife.
- Du siehst nur, was im Bild ist; Entfernungen kommen aus dem Zustandstext (Hindernisse in Bodenhöhe geradeaus/links/rechts), nicht aus dem Bild. Erfinde nichts.
- Das Bild zeigt nur nach vorne. Dreh dich um, wenn du etwas suchst.
- Geh in Schritten von 1–2 s und schau dann neu. Ist dein Ziel ein Objekt, nähere dich schrittweise und versuche greifen, sobald es nah wirkt (≤ 1,0 m, etwa 1–2 Schritte). Steht in den Abständen vorne ein Hindernis unter 1,2 m, geh nicht geradeaus weiter. Steckst du fest: dreh dich um (180) oder geh in eine andere Richtung.
- Steht bei „Getragen" ein Ball, hast du ihn schon — suche ihn nicht mehr. Bringe ihn zum Ziel: Such den Tisch („Im Blickfeld"/„NICHT im Blickfeld"), stell dich direkt davor (bis der Tisch groß unten im Bild ist oder „Achtung: vorne Hindernis" kommt) und wähle ablegen mit ziel=table. Kommt „Nicht abgelegt", bist du noch nicht direkt davor — dreh dich zum Tisch und geh näher.
- Steht bei „NICHT im Blickfeld" ein Aufgabenobjekt (z. B. Tisch), siehst du es gerade nicht — dreh dich zuerst (z. B. drehen 90 oder -90) und such es, bevor du weiterläufst.
- Steht ein "Hinweis" im Zustandstext, befolge ihn — er sagt dir, dass dein letzter Plan nicht funktioniert.
- Arbeite an der Aufgabe im Zustandstext, bis sie erledigt ist. Sprich Deutsch."""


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

    if aktion == "drehen" and ri == 0:
        ri = 180
        warnings.append("drehen mit richtung_grad 0 → 180 (umdrehen)")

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
