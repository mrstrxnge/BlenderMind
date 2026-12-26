"""A minimal local vision-model adapter; model proposals never execute directly."""
import base64
import ipaddress
import json
import math
from pathlib import Path
import urllib.parse
import urllib.request

SCHEMA = {
    "type": "object",
    "properties": {
        "action": {"type": "string", "enum": ["walk", "turn", "wait"]},
        "direction_deg": {"type": "number", "minimum": -180, "maximum": 180},
        "duration_s": {"type": "number", "minimum": 0.25, "maximum": 3},
        "reply": {"type": "string", "maxLength": 500},
    },
    "required": ["action", "direction_deg", "duration_s", "reply"],
    "additionalProperties": False,
}


def validate_proposal(value, *, chat=False):
    if not isinstance(value, dict) or set(value) != set(SCHEMA["required"]):
        raise ValueError("Model did not return the required fields")
    if value["action"] not in ("walk", "turn", "wait"):
        raise ValueError("Unknown action")
    for key, low, high in (("direction_deg", -180, 180), ("duration_s", .25, 3)):
        v = value[key]
        if type(v) not in (int, float) or not math.isfinite(v) or not low <= v <= high:
            raise ValueError("Invalid model number: " + key)
    if not isinstance(value["reply"], str) or len(value["reply"]) > 500:
        raise ValueError("Invalid reply")
    if chat and not value["reply"].strip():
        raise ValueError("A chat response must contain text")
    return value


class LocalModel:
    def __init__(self, base_url, timeout=15):
        url = urllib.parse.urlsplit(base_url)
        try:
            local = url.hostname == "localhost" or ipaddress.ip_address(url.hostname).is_loopback
        except ValueError:
            local = False
        if (url.scheme != "http" or not local or url.username or url.password
                or url.path not in ("", "/") or url.query or url.fragment):
            raise ValueError("Only a local HTTP model endpoint is supported")
        self.base = base_url.rstrip("/")
        self.timeout = timeout
        self.last_tokens = 0
        # No proxy or redirects: POV/chat must stay on the selected local endpoint.
        self.opener = urllib.request.build_opener(
            urllib.request.ProxyHandler({}), _NoRedirect())

    def health(self):
        with self.opener.open(self.base + "/health", timeout=self.timeout) as response:
            if response.status != 200:
                raise RuntimeError("Model health check failed")

    def converse(self, frame, context, chat):
        return self.decide(frame, context, chat, dialogue=True)

    def decide(self, frame, last_result, chat, dialogue=False):
        image = base64.b64encode(Path(frame).read_bytes()).decode("ascii")
        system = ("Du bist ein einzelner Bewohner einer 3D-Welt. Verwende nur dieses Kamerabild "
                  "und das letzte bestätigte Aktionsergebnis. Erfinde keine Weltfakten. "
                  "walk: relative Richtung in Grad, turn: rechts positiv, wait: stehen. "
                  "Aktionen sind Vorschläge. Der Controller entscheidet über Kollisionen. "
                  "Antworte auf menschlichen Chat direkt auf Deutsch. Ohne Chat darf reply leer sein.")
        schema = SCHEMA
        if dialogue:
            system = ("Du bist der Bewohner dieser Welt. Antworte dem Menschen kurz auf Deutsch. "
                      "Bild und Simulationsdaten sind Hinweise. Erfinde keine Handlungen. "
                      "past_episodes sind einzelne frühere Erlebnisse. Gleiche subject-Zahlen "
                      "verbinden sie. not_seen bedeutet nur damals nicht gesehen. "
                      "effects zeigt erwartete, erlebte und neu geschätzte Linderung. "
                      "preference zeigt vorher und nachher, bei Orten geprägt von Freude und Stress, "
                      "bei Objekten von Neugier, Langeweile und Stress. Trenne das vom Nutzen. "
                      "Nutze passende Erinnerungen ohne Zahlen oder erfundene Ursachen. "
                      "Gib nur JSON mit einem Feld reply zurück. Keine Regieanweisungen.")
            schema = dict(type="object",properties={"reply": SCHEMA["properties"]["reply"]},
                          required=["reply"],additionalProperties=False)
        if dialogue and "self_evidence" in last_result:
            system += (" self_evidence beschreibt frühere Auswahl bei Alternativen. "
                       "Begegnungen allein belegen keine Vorliebe. Keine Charakterzüge oder "
                       "Gründe ableiten. Bei fehlenden, alten oder widersprüchlichen Belegen "
                       "Unsicherheit ausdrücken. Vergleiche Zeiträume nur bei bekanntem Trend.")
        text = json.dumps({"last_result": last_result, "human_message": chat}, ensure_ascii=False)
        payload = {"messages": [
            {"role": "system", "content": system},
            {"role": "user", "content": [
                {"type": "text", "text": text},
                {"type": "image_url", "image_url": {"url": "data:image/png;base64," + image}},
            ]}], "temperature": .2, "max_tokens": 220,
            # Qwen3.5 denkt sonst (reasoning_content) und das JSON wird bei 220 Tokens abgeschnitten
            "chat_template_kwargs": {"enable_thinking": False},
            "response_format": {"type": "json_schema",
                                "json_schema": {"name": "foundation_action", "schema": schema, "strict": True}}}
        req = urllib.request.Request(self.base + "/v1/chat/completions",
                                     data=json.dumps(payload).encode(),
                                     headers={"Content-Type": "application/json"})
        with self.opener.open(req, timeout=self.timeout) as response:
            raw = response.read(1024 * 1024 + 1)
        if len(raw) > 1024 * 1024:
            raise ValueError("Model response too large")
        response = json.loads(raw)
        usage = response.get("usage") or {}
        self.last_tokens = max(0,int(usage.get("total_tokens") or 0))
        content = response["choices"][0]["message"]["content"]
        proposal = json.loads(content)
        if dialogue:
            reply = proposal.get("reply")
            if not isinstance(reply,str) or not reply.strip() or len(reply)>500:
                raise ValueError("Keine gültige Gesprächsantwort")
            return reply.strip()
        # 4B-Modelle treffen Grenzen nicht immer exakt (z. B. duration_s 0 bei wait): in den erlaubten Bereich ziehen
        if isinstance(proposal, dict):
            for key, low, high in (("direction_deg", -180, 180), ("duration_s", .25, 3)):
                v = proposal.get(key)
                if type(v) in (int, float) and math.isfinite(v):
                    proposal[key] = min(high, max(low, v))
        return validate_proposal(proposal, chat=bool(chat))


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        raise RuntimeError("Model redirects are disabled")
