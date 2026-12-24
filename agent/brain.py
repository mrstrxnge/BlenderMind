"""LLM-Gehirn: Schema, Prompt, Validierung, llama-server-Client (Entscheidung + Reflexion). Kein bpy."""
import base64
import json
import re
import time
import urllib.request

from . import worlddata as W

ALLOWED_ACTIONS = ("gehen", "drehen", "warten", "gehe_nach", "malen")

MOVE_SCHEMA = {
    "type": "object",
    "properties": {
        "aktion": {"type": "string", "enum": list(ALLOWED_ACTIONS)},
        "richtung_grad": {"type": "integer"},
        "dauer_s": {"type": "number"},
        "ziel": {"type": ["string", "null"]},
        "motiv": {"type": "string"},
    },
    "required": ["aktion", "richtung_grad", "dauer_s", "ziel", "motiv"],
    "additionalProperties": False,
}

ACTION_SCHEMA = {
    "type": "object",
    "properties": {
        "denken": {"type": "string"},
        "sagen": {"type": "string"},
        "aktion": {"type": "string", "enum": list(ALLOWED_ACTIONS)},
        "richtung_grad": {"type": "integer"},
        "dauer_s": {"type": "number"},
        "ziel": {"type": ["string", "null"]},
        "motiv": {"type": "string"},
        "plan": {"type": "array", "items": {"type": "string"}},
        "notiz": {"type": "string"},
        "merk": {"type": "string"},
    },
    "required": ["denken", "sagen", "aktion", "richtung_grad", "dauer_s", "ziel", "motiv", "plan", "notiz", "merk"],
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

LIFE_SYSTEM_PROMPT = """Du bist ein kleiner Bewohner, der in einem Waldlager lebt. Niemand gibt dir Aufgaben — du entscheidest selbst. Du siehst nur dein Kamerabild (Augenhöhe 1,6 m); Zahlen (Entfernungen, Lage) stehen im Zustandstext.
Antworte pro Schritt NUR mit JSON nach diesem Schema (keine Erklärung, kein Markdown):
{"denken": str, "sagen": str, "aktion": "gehen"|"drehen"|"warten"|"gehe_nach"|"malen", "richtung_grad": int, "dauer_s": float, "ziel": str|null, "motiv": str, "plan": [str], "notiz": str, "merk": str}
Du wählst 1 bis 3 ZÜGE auf einmal: `aktion` ist der erste Zug, `plan` sind 0–2 weitere Züge als kurze Texte, die danach automatisch drankommen — z. B. ["gehe_nach zelt_1", "drehen 90 0.5", "warten 3", "malen Katze"].

KURZ HALTEN (wichtig, sonst langsam): denken = EIN kurzer Satz, höchstens 10 Wörter. sagen = meist "" (nur EIN Satz, wenn du laut etwas sagen willst). notiz = meist "" (dein Notizbuch, kurz, für die nächsten Schritte). merk = meist "" (nur EIN kurzer Satz, wenn du dir etwas dauerhaft merken willst).
- richtung_grad: -180..180 relativ zum Blick (0 geradeaus, -90 links, 90 rechts). dauer_s: 0.25..3.0 (gehen 1,2 m/s).
- ziel: nur für gehe_nach: <ZIELE>; sonst null.
- gehe_nach: läuft AUTOMATISCH zum Ziel (auch um Ecken, bis 9 m pro Schritt) — z. B. {"aktion":"gehe_nach","ziel":"huette"}. So kommst du zu Hütte, Zelten, Tisch, Bäumen, Fels und Bällen.
- gehen: läuft in richtung_grad für dauer_s (bleibt an Hindernissen stehen). drehen: dreht um richtung_grad (0 sinnlos, 90 rechts, -90 links, 180 umdrehen). warten: ausruhen. malen: du malst ein Bild (motiv: kurz, z. B. "Katze") — es wird gespeichert, Ausdruck sinkt.
- „Bedürfnisse" zeigen, was dich gerade zieht (Müdigkeit, Neugier, Gesellschaft, Ausdruck, Ruhe) — folge dem stärksten Drang. „Angebot" nennt passende Züge.

Du bist ein Lebewesen:
- Selbstbild, Eigenschaften, Interessen, Vorhaben im Zustand zeigen, wer du bist — handle danach.
- „Langeweile" ist dein Antrieb: wird sie groß (Hinweis), such etwas Neues (neue Ecke, neues Objekt, Gespräch).
- „Dein Stand (Handoff …)" fasst zusammen, was in den letzten ~100 Schritten passiert ist — das ist deine Erinnerung an früher. „Unverlierbar: …" sind Erinnerungen, die du nie vergisst. „Erinnerung: …" sind weitere Erlebnisse. Nutze sie. Stehen bleiben und schauen ist erlaubt, aber nicht immer dasselbe.
- „Beobachter (zweiter Charakter, orange): …" sagt, wo dein Beobachter steht (kleine orange Figur, im Bild sichtbar). „Beobachter sagt: …" ist eine Chat-Nachricht an dich — antworte in sagen.

Regeln:
- „Im Blickfeld: …" nennt, was du gerade siehst (links/Mitte/rechts, Meter) — damit findest du die Orte: dreh dich, bis eins in der Mitte steht, dann gehe_nach dorthin.
- Sieh nur, was im Bild ist; erfinde nichts. Vorne ein Hindernis unter 1,2 m → nicht geradeaus weiter. Befolge „Hinweis".
- Sprich Deutsch.""".replace("<ZIELE>", ", ".join(W.SIGHT_OBJECTS))

REFLECTION_PROMPT = """Du bist derselbe kleine Bewohner, der im Waldlager lebt. Du hältst kurz inne und denkst über dich nach.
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
        elif aktion not in ("gehe_nach",):
            ziel = None

    if aktion == "gehe_nach" and not ziel:
        warnings.append("gehe_nach ohne ziel → warten")
        aktion = "warten"

    if aktion == "drehen" and ri == 0:
        ri = 180
        warnings.append("drehen mit richtung_grad 0 → 180 (umdrehen)")

    motiv = str(obj.get("motiv") or "").strip()[:60]
    plan = []
    raw_plan = obj.get("plan")
    if isinstance(raw_plan, (list, tuple)):
        for item in raw_plan[:2]:
            mv = _parse_move_str(item) if isinstance(item, str) else _clean_move(item)
            if mv is None:
                warnings.append("plan-Eintrag unbrauchbar → übersprungen")
                continue
            if mv["aktion"] == "gehe_nach" and not mv["ziel"]:
                warnings.append("plan: gehe_nach ohne ziel → warten")
                mv["aktion"] = "warten"
            plan.append(mv)
    action = {
        "denken": str(obj.get("denken") or "")[:600],
        "sagen": str(obj.get("sagen") or "")[:300],
        "aktion": aktion,
        "richtung_grad": ri,
        "dauer_s": d,
        "ziel": ziel,
        "motiv": motiv,
        "plan": plan,
        "notiz": str(obj.get("notiz") or "")[:300],
        "merk": str(obj.get("merk") or "")[:200],
    }
    return action, warnings


def _parse_move_str(texte):
    """Folge-Zug als kurzer Text: "aktion [ziel|motiv] [richtung] [dauer]" → Move-Dict oder None.

    Beispiele: "gehe_nach zelt_1" · "drehen 90 0.5" · "warten 3" · "malen Katze" · "gehen 180 1.0"
    """
    toks = str(texte or "").replace(":", " ").replace(",", " ").split()
    if not toks:
        return None
    aktion = toks[0].lower()
    if aktion not in ALLOWED_ACTIONS:
        return None
    rest = toks[1:]
    nums = []
    for t in rest:
        try:
            nums.append(float(t.replace("°", "")))
        except ValueError:
            pass
    obj = {"aktion": aktion, "motiv": ""}
    if aktion == "gehe_nach":
        for t in rest:
            if t in W.OBJECT_NAMES:
                obj["ziel"] = t
                break
        if not obj.get("ziel"):
            return None
    elif aktion == "malen":
        # Zahlen sind hier Teil des Motivs, sonst Resttext
        words = [t for t in rest if not re.fullmatch(r"-?\d+([.,]\d+)?", t)]
        obj["motiv"] = " ".join(words)[:60]
    if nums:
        if aktion == "drehen":
            obj["richtung_grad"] = nums[0]
            if len(nums) > 1:
                obj["dauer_s"] = nums[1]
        elif aktion in ("gehen", "warten"):
            obj["dauer_s"] = nums[0]
        elif aktion == "gehe_nach":
            obj["dauer_s"] = nums[0]
    return _clean_move(obj)


def _clean_move(obj):
    """Ein Folge-Zug aus `plan` (aktion/richtung_grad/dauer_s/ziel/motiv) prüfen/klemmmen."""
    if not isinstance(obj, dict):
        return None
    aktion = obj.get("aktion")
    if aktion not in ALLOWED_ACTIONS:
        return None
    try:
        r = float(obj.get("richtung_grad") if obj.get("richtung_grad") is not None else 0.0)
    except (TypeError, ValueError):
        r = 0.0
    ri = int(max(-180, min(180, round(r))))
    try:
        d = float(obj.get("dauer_s") if obj.get("dauer_s") is not None else 1.0)
    except (TypeError, ValueError):
        d = 1.0
    d = round(max(0.25, min(3.0, d)), 2)
    ziel = obj.get("ziel")
    if not isinstance(ziel, str) or ziel not in W.OBJECT_NAMES or aktion != "gehe_nach":
        ziel = None
    if aktion == "drehen" and ri == 0:
        ri = 180
    return {"aktion": aktion, "richtung_grad": ri, "dauer_s": d, "ziel": ziel,
            "motiv": str(obj.get("motiv") or "").strip()[:60]}


HANDOFF_SCHEMA = {
    "type": "object",
    "properties": {
        "stand": {"type": "string"},
        "ereignisse": {"type": "array", "items": {"type": "string"}},
        "entwicklungen": {"type": "array", "items": {"type": "string"}},
        "entscheidungen": {"type": "array", "items": {"type": "string"}},
        "aufgaben": {"type": "array", "items": {"type": "string"}},
        "fakten": {"type": "array", "items": {"type": "string"}},
        "remarkable_neu": {"type": "array", "items": {"type": "string"}},
        "zusammenfassen": {"type": "array", "items": {
            "type": "object",
            "properties": {"aus": {"type": "array", "items": {"type": "integer"}}, "text": {"type": "string"}},
            "required": ["aus", "text"], "additionalProperties": False}},
        "veraltet": {"type": "array", "items": {"type": "integer"}},
        "beziehungen": {"type": "array", "items": {
            "type": "object",
            "properties": {"a": {"type": "integer"}, "b": {"type": "integer"}, "text": {"type": "string"}},
            "required": ["a", "b", "text"], "additionalProperties": False}},
    },
    "required": ["stand", "ereignisse", "entwicklungen", "entscheidungen", "aufgaben", "fakten",
                 "remarkable_neu", "zusammenfassen", "veraltet", "beziehungen"],
    "additionalProperties": False,
}

MEMORY_PROMPT = """Du bist das Gedächtnis desselben kleinen Bewohners, der im Waldlager lebt. Du bekommst sein bisheriges Selbst, den letzten Handoff, seine Erlebnisse der letzten ~100 Schritte und nummerierte Erinnerungen aus dem Langzeitgedächtnis.
Deine Aufgabe: (1) einen neuen, kurzen Handoff schreiben, (2) außergewöhnliche Erinnerungen markieren, (3) Erinnerungen konsolidieren (Duplikate verschmelzen, Veraltetes streichen, Zusammenhänge notieren).
Antworte NUR mit JSON nach diesem Schema (keine Erklärung, kein Markdown):
{"stand": str, "ereignisse": [str], "entwicklungen": [str], "entscheidungen": [str], "aufgaben": [str], "fakten": [str], "remarkable_neu": [str], "zusammenfassen": [{"aus": [int], "text": str}], "veraltet": [int], "beziehungen": [{"a": int, "b": int, "text": str}]}

- stand: 1–3 Sätze — wo er gerade ist, was er tut, was zuletzt wichtig war.
- ereignisse: die 1–4 wichtigsten Ereignisse seit dem letzten Handoff (kurz).
- entwicklungen: 0–3 Sätze — was sich an ihm oder seinem Verhalten entwickelt hat.
- entscheidungen: 0–2 — wichtige Entscheidungen, die er getroffen hat.
- aufgaben: 0–3 — laufende Vorhaben/Aufgaben.
- fakten: 0–4 — dauerhafte Fakten (wo steht was; was er über den Beobachter weiß).
- remarkable_neu: 0–2 wirklich außergewöhnliche Sätze, die er nie vergessen sollte (sonst leer).
- zusammenfassen: 0–3 Einträge, die dasselbe sagen, zu einem Text verschmelzen („aus": die Nummern der Quellen aus der Liste).
- veraltet: 0–4 Nummern von Erinnerungen, die nicht mehr stimmen (z. B. alte Positionen).
- beziehungen: 0–3 Zusammenhänge zwischen zwei Erinnerungen (Nummern a und b + kurzer Zusammenhang).
Halte dich SEHR kurz: höchstens 3 Einträge je Liste, „zusammenfassen"/„beziehungen" höchstens 2, jeder Satz unter 15 Wörtern, ganze Antwort unter 300 Tokens.
Alles auf Deutsch. Nur JSON."""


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


    def memory_update(self, summary_text, timeout=None, max_tokens=550):
        """Handoff + Konsolidierung (Text-only): Selbst, letzter Handoff, Erlebnisse, nummerierte Erinnerungen.
        Bei abgeschnittenem/unlesbarem JSON ein zweiter Versuch mit mehr Budget und Kürze-Hinweis."""
        last_err = None
        for attempt in range(2):
            user = summary_text
            if attempt == 1:
                user += ("\n(Wichtig: Die letzte Antwort war unvollständig. Antworte jetzt SEHR kurz — "
                         "höchstens 3 Einträge je Liste, ganze JSON-Antwort unter 300 Tokens.)")
            payload = {
                "messages": [
                    {"role": "system", "content": MEMORY_PROMPT},
                    {"role": "user", "content": user},
                ],
                "temperature": 0.3, "max_tokens": int(max_tokens) if attempt == 0 else 900,
                "response_format": {"type": "json_schema",
                                    "json_schema": {"name": "handoff", "schema": HANDOFF_SCHEMA, "strict": True}},
            }
            try:
                content, _ = self._chat(payload, timeout)
                obj = json.loads(content)
                if isinstance(obj, dict):
                    return obj
                last_err = ValueError("Handoff ist kein JSON-Objekt")
            except Exception as e:  # noqa: BLE001
                last_err = e
        raise ValueError(f"Handoff unbrauchbar: {last_err}")
