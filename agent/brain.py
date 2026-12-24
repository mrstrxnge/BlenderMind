"""LLM-Gehirn: Schema, Prompt, Validierung, llama-server-Client (Entscheidung + Reflexion). Kein bpy."""
import base64
import json
import time
import urllib.request

from . import worlddata as W

ALLOWED_ACTIONS = ("gehen", "drehen", "greifen", "ablegen", "oeffnen", "warten", "gehe_nach")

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
        "merk": {"type": "string"},
    },
    "required": ["denken", "sagen", "aktion", "richtung_grad", "dauer_s", "ziel", "notiz", "merk"],
    "additionalProperties": False,
}

REFLECTION_SCHEMA = {
    "type": "object",
    "properties": {
        "zusammenfassung": {"type": "string"},
        "mag_neu": {"type": "array", "items": {"type": "string"}},
        "mag_nicht_neu": {"type": "array", "items": {"type": "string"}},
        "eigenschaft": {"type": "string"},
        "interessen": {"type": "array", "items": {"type": "string"}},
        "vorhaben": {"type": "array", "items": {"type": "string"}},
        "selbstbild": {"type": "string"},
    },
    "required": ["zusammenfassung", "mag_neu", "mag_nicht_neu", "eigenschaft", "interessen", "vorhaben", "selbstbild"],
    "additionalProperties": False,
}

LIFE_SYSTEM_PROMPT = """Du bist ein kleiner Roboter, der im Hof lebt. Niemand gibt dir Aufgaben — du entscheidest selbst. Du siehst nur dein Kamerabild (Augenhöhe 1,6 m); Zahlen (Entfernungen, Lage) stehen im Zustandstext.
Antworte pro Schritt NUR mit JSON nach diesem Schema (keine Erklärung, kein Markdown):
{"denken": str, "sagen": str, "aktion": "gehen"|"drehen"|"greifen"|"ablegen"|"oeffnen"|"warten"|"gehe_nach", "richtung_grad": int, "dauer_s": float, "ziel": str|null, "notiz": str, "merk": str}

KURZ HALTEN (wichtig, sonst langsam): denken = EIN kurzer Satz, höchstens 10 Wörter. sagen = meist "" (nur EIN Satz, wenn du laut etwas sagen willst). notiz = meist "" (dein Notizbuch, kurz, für die nächsten Schritte). merk = meist "" (nur EIN kurzer Satz, wenn du dir etwas dauerhaft merken willst).
- richtung_grad: -180..180 relativ zum Blick (0 geradeaus, -90 links, 90 rechts). dauer_s: 0.25..3.0 (gehen 1,2 m/s).
- ziel: für gehe_nach/greifen/ablegen/oeffnen: red_ball, blue_ball, table, crate_1, crate_2, tree, door; sonst null.
- gehe_nach: läuft AUTOMATISCH zum Ziel (auch um Ecken, bis 9 m pro Schritt) — z. B. {"aktion":"gehe_nach","ziel":"table"}. So kommst du zum Tisch (dann ablegen), zu einem Ball (dann greifen) oder zur Tür (dann oeffnen). Statt selbst zu drehen und zu suchen: nimm gehe_nach!
- gehen: läuft in richtung_grad für dauer_s (bleibt an Hindernissen stehen). drehen: dreht um richtung_grad (0 sinnlos, 90 rechts, -90 links, 180 umdrehen). greifen: Ball in Reichweite (≤ 1,0 m). ablegen: legt Getragenes 0,6 m voraus ab (ziel=table nur direkt am Tisch). oeffnen: Tür (≤ 1,5 m). warten: ausruhen.

Du bist ein Lebewesen:
- Selbstbild, Eigenschaften, Interessen, Vorhaben im Zustand zeigen, wer du bist — handle danach.
- „Langeweile" ist dein Antrieb: wird sie groß (Hinweis), such etwas Neues (neue Ecke, neues Objekt, Gespräch).
- „Erinnerung" zeigt, was du erlebt hast — nutze es. Stehen bleiben und schauen ist erlaubt, aber nicht immer dasselbe.
- „Beobachter (zweiter Charakter, orange): …" sagt, wo dein Beobachter steht (orange Figur, im Bild sichtbar). „Beobachter sagt: …" ist eine Chat-Nachricht an dich — antworte in sagen.

Regeln:
- „Im Blickfeld: …" nennt, was du gerade siehst (links/Mitte/rechts, Meter) — damit findest du Tisch und Bälle: dreh dich, bis es in der Mitte steht, dann hingehen.
- Sieh nur, was im Bild ist; erfinde nichts. Vorne ein Hindernis unter 1,2 m → nicht geradeaus weiter. Befolge „Hinweis".
- Sprich Deutsch."""

REFLECTION_PROMPT = """Du bist derselbe kleine Roboter, der im Hof lebt. Du hältst kurz inne und denkst über dich nach.
Du bekommst dein bisheriges Selbst und deine letzten Erlebnisse. Antworte NUR mit JSON nach diesem Schema (ohne Erklärung, ohne Markdown):
{"zusammenfassung": str, "mag_neu": [str], "mag_nicht_neu": [str], "eigenschaft": str, "interessen": [str], "vorhaben": [str], "selbstbild": str}

- zusammenfassung: 1–2 Sätze, was du in letzter Zeit erlebt hast (kommt in dein Gedächtnis).
- mag_neu: höchstens 2 Dinge, die du neu magst (kurz, z. B. "Baum", "roter Ball"); leer, wenn nichts.
- mag_nicht_neu: höchstens 2 Dinge, die du nicht magst; leer, wenn nichts.
- eigenschaft: eine neue Charaktereigenschaft (1 Wort), oder "" wenn dir keine neue auffällt.
- interessen: deine aktuellen Interessen (höchstens 3 kurze Phrasen); leer = alte behalten.
- vorhaben: was du dir als Nächstes vornimmst (höchstens 2 kurze Sätze; leer = gerade keins).
- selbstbild: 1 Satz, wer du gerade bist (zu dir selbst); "" = altes behalten.
Bleib konkret, erfinde nichts, was nicht in den Erlebnissen steht. Sprich Deutsch."""


class BrainError(RuntimeError):
    pass


def validate_action(obj):
    """Prüft/klemmt eine Modell-Aktion. Rückgabe (action, warnings)."""
    if not isinstance(obj, dict):
        raise ValueError("Aktion ist kein JSON-Objekt")

    def _num(key, default):
        try:
            v = obj.get(key)
            return float(v) if v is not None else float(default)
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
    if ri < -180:
        warnings.append(f"richtung_grad {r} < -180 → -180")
        ri = -180
    elif ri > 180:
        warnings.append(f"richtung_grad {r} > 180 → 180")
        ri = 180
    elif ri != r:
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
        elif aktion not in ("greifen", "ablegen", "oeffnen", "gehe_nach"):
            ziel = None

    if aktion == "gehe_nach" and not ziel:
        warnings.append("gehe_nach ohne ziel → warten")
        aktion = "warten"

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
        "merk": str(obj.get("merk") or "")[:200],
    }
    return action, warnings


class Brain:
    """HTTP-Client für llama-server (/v1/chat/completions)."""

    def __init__(self, server, tag="", timeout=180):
        self.server = server.rstrip("/")
        self.tag = tag
        self.timeout = timeout

    def _post(self, path, payload, timeout=None):
        req = urllib.request.Request(
            self.server + path, data=json.dumps(payload).encode("utf-8"),
            headers={"Content-Type": "application/json"})
        with urllib.request.urlopen(req, timeout=timeout or self.timeout) as resp:
            return json.loads(resp.read())

    def _chat(self, payload, timeout=None):
        res = self._post("/v1/chat/completions", payload, timeout)
        msg = res["choices"][0]["message"]
        return (msg.get("content") or "").strip(), res

    def decide(self, png_path, state_text, task_text=""):
        """Bild + Zustand → validierte Aktion. Wirft BrainError nach 2 Fehlversuchen.
        `task_text` bleibt nur aus Kompatibilität (v1) erhalten und wird nicht mehr angehängt."""
        with open(png_path, "rb") as f:
            b64 = base64.b64encode(f.read()).decode("ascii")
        user_text = state_text + "\nWähle deine nächste Aktion."
        messages = [
            {"role": "system", "content": LIFE_SYSTEM_PROMPT},
            {"role": "user", "content": [
                {"type": "text", "text": user_text},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + b64}},
            ]},
        ]
        payload = {
            "messages": messages, "temperature": 0.2, "max_tokens": 140,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "action", "schema": ACTION_SCHEMA, "strict": True}},
        }
        last_err = None
        for attempt in range(2):
            t0 = time.time()
            try:
                content, res = self._chat(payload)
                dt = time.time() - t0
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

    def reflect(self, summary_text, timeout=None):
        """Text-Only-Reflexion: Selbst + letzte Erlebnisse → Reflexions-JSON."""
        payload = {
            "messages": [
                {"role": "system", "content": REFLECTION_PROMPT},
                {"role": "user", "content": summary_text},
            ],
            "temperature": 0.3, "max_tokens": 500,
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "reflection", "schema": REFLECTION_SCHEMA, "strict": True}},
        }
        content, _ = self._chat(payload, timeout)
        obj = json.loads(content)
        if not isinstance(obj, dict):
            raise ValueError("Reflexion ist kein JSON-Objekt")
        return obj
