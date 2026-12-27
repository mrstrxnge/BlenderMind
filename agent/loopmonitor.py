"""Passiver Loop-Monitor (pur; kein bpy, kein Modell). Phase 1: nur beobachten, klassifizieren, protokollieren.

Unterscheidet:
- opening_loop   : gleicher Satzanfang (erste N Content-Tokens) ≥ opener_loop_min Mal in Folge,
                   obwohl die Gesprächsanlässe unterschiedlich waren (Chat) bzw. ohne Anlass (Selbstaussage)
- echo_loop      : Antwort nahezu identisch zu einer der letzten echo_window Antworten, aber anderer Anlass
- theme_fixation : dasselbe Thema (Content-Token) kommt in ≥ theme_min_count der letzten theme_window
                   eigenen Aussagen vor
- legit_repeat   : sinnvolle Wiederholung — gleiche/ähnliche Antwort auf gleichen/ähnlichen Anlass
                   (z. B. mehrfach nach dem Namen gefragt) oder gleicher Satzanfang bei gleichem Anlass
- normal          : keine Auffälligkeit

Lilys Offenheit bleibt unangetastet: es gibt keine Wortverbote, keine Blacklists, keine Eingriffe.
"""
from . import similarity as SIM
import re

LOOP_TYPES = ("opening_loop", "echo_loop", "theme_fixation")
OTHER_TYPES = ("theme_focus", "legit_repeat", "normal")


def _cfg_sim(policy):
    s = (policy or {}).get("similarity") or {}
    return {
        "echo_j": float(s.get("echo_jaccard", 0.65)), "echo_t": float(s.get("echo_trigram", 0.80)),
        "opener_n": int(s.get("opener_tokens", 3)), "opener_min": int(s.get("opener_loop_min", 3)),
        "prompt_same": float(s.get("prompt_jaccard_same", 0.50)),
        "echo_window": int(s.get("echo_window", 3)),
        "theme_window": int(s.get("theme_window", 5)), "theme_min": int(s.get("theme_min_count", 3)),
    }


def _sentence_folds(text):
    """Substantielle Sätze (≥5 Content-Tokens) normalisiert für Cross-Stream-Echo."""
    out = []
    for part in re.split(r"[.!?;]+", str(text or "")):
        if len(SIM.content_tokens(part)) >= 5:
            folded = SIM.fold(part)
            if folded:
                out.append(folded)
    return out


class LoopMonitor:
    def __init__(self, policy=None, seed_chat=None):
        self.policy = policy or {}
        self.enabled = bool(((policy or {}).get("loop_monitor") or {}).get("enabled", True))
        self.streams = tuple(((policy or {}).get("loop_monitor") or {}).get("streams", ["chat", "self_statement", "free_speech"]))
        self.cfg = _cfg_sim(policy)
        self.answers = []      # [{"tick","stream","text","tokens","opener","prompt"}]
        self.prompts = []      # [{"tick","stream","text"}] nur Chat-Anlässe
        self.records = []
        self.stats = {"observed": 0, "chat": 0, "self_statement": 0,
                      "opening_loop": 0, "echo_loop": 0, "theme_fixation": 0,
                      "theme_focus": 0, "legit_repeat": 0, "normal": 0}
        if seed_chat:
            self._seed_from_chat(seed_chat)

    # ------------------------------------------------------------------ History
    def _seed_from_chat(self, chat):
        last_obs = None
        for c in chat or []:
            if not isinstance(c, dict):
                continue
            von, text = c.get("von"), str(c.get("text", "")).strip()
            if not text:
                continue
            if von == "beobachter":
                last_obs = text
            elif von == "wesen":
                self._remember(0, "chat", text, prompt=last_obs)
                last_obs = None

    def _remember(self, tick, stream, text, prompt=None):
        toks = SIM.content_tokens(text)
        self.answers.append({"tick": int(tick), "stream": stream, "text": text, "tokens": toks,
                             "opener": " ".join(toks[:self.cfg["opener_n"]]), "prompt": prompt})
        if prompt is not None:
            self.prompts.append({"tick": int(tick), "stream": stream, "text": prompt})

    def _stream_answers(self, stream):
        return [a for a in self.answers if a["stream"] == stream]

    # ------------------------------------------------------------------ Beobachtung
    def on_chat(self, tick, prompt, answer):
        return self._observe(tick, "chat", answer, prompt=prompt, source="chat")

    def on_free_speech(self, tick, text):
        return self._observe(tick, "free_speech", text, source="sagen")

    def on_self_statement(self, tick, text, source="self"):
        return self._observe(tick, "self_statement", text, prompt=None, source=source)

    def _observe(self, tick, stream, text, prompt=None, source=""):
        if not self.enabled or stream not in self.streams:
            return []
        text = " ".join(str(text or "").split())
        toks = SIM.content_tokens(text)
        if not text or (len(toks) < 2 and stream != "free_speech"):
            return []
        cfg = self.cfg
        prior = self._stream_answers(stream)

        # --- Echo-Kandidaten: Chat bleibt unter sich (Anlass-Paare); Selbstaussagen und freie
        # Rede vergleichen zusätzlich mit den letzten Antworten der anderen Streams, damit ein
        # Satz, der aus dem Chat in die freie Rede wandert, nicht unsichtbar bleibt.
        if stream == "chat":
            candidates = prior[-max(1, cfg["echo_window"]):]
        else:
            candidates = []
            for sname in sorted({a["stream"] for a in self.answers}):
                same = self._stream_answers(sname)
                candidates.extend(same[-max(1, cfg["echo_window"]):])

        # --- Echo: Ähnlichkeit zu früheren Antworten (plus wiederholter vollständiger Satz)
        best = {"jaccard": 0.0, "trigram": 0.0, "echo": False}
        for a in candidates:
            s = SIM.echo_similarity(text, a["text"], jaccard_min=cfg["echo_j"], trigram_min=cfg["echo_t"])
            if (s["echo"], s["jaccard"] + s["trigram"]) > (best["echo"], best["jaccard"] + best["trigram"]):
                best = s
        sentence_echo = False
        cur_sentences = _sentence_folds(text)
        if cur_sentences:
            for a in candidates:
                other_folded = SIM.fold(a["text"])
                if any(sent in other_folded for sent in cur_sentences):
                    sentence_echo = True
                    break

        # --- Anlass-Ähnlichkeit (nur Chat)
        prompt_j = None
        prompt_similar = None
        if stream == "chat" and prompt is not None:
            prev_prompts = [p for p in self.prompts if p["stream"] == "chat"][-2:]
            if prev_prompts:
                prompt_j = max(SIM.prompt_similarity(prompt, p["text"]) for p in prev_prompts)
                prompt_similar = bool(prompt_j >= cfg["prompt_same"])

        types = []
        # echo_loop nur bei anderem Anlass; gleicher Anlass → legit_repeat
        if best["echo"] or sentence_echo:
            if stream == "chat" and prompt_similar:
                types.append("legit_repeat")
            else:
                types.append("echo_loop")

        # --- Opening: gleicher Satzanfang wie die letzten opener_min-1 Antworten
        opener = " ".join(toks[:cfg["opener_n"]])
        n_prev = max(1, cfg["opener_min"] - 1)
        same_open = [a for a in prior[-n_prev:] if a["opener"] == opener and opener]
        if len(same_open) == n_prev:
            if stream == "chat" and prompt_similar:
                types.append("legit_repeat")      # gleicher Anlass (z. B. Name erneut gefragt)
            else:
                types.append("opening_loop")

        # --- Themenfixierung: Token in ≥ theme_min der letzten theme_window Aussagen
        tw = prior[-(max(1, cfg["theme_window"]) - 1):]
        theme_tokens = []
        if len(tw) >= cfg["theme_min"] - 1 and toks:
            counts = {}
            for a in tw + [{"tokens": toks}]:
                for tok in set(a["tokens"]):
                    counts[tok] = counts.get(tok, 0) + 1
            theme_tokens = sorted([t for t, c in counts.items() if c >= cfg["theme_min"] and t in set(toks)],
                                  key=lambda t: (-counts[t], t))
            if theme_tokens:
                # Kalibrierung (Phase 2B): wiederkehrendes Thema allein ist erst 'theme_focus' (anhaltendes
                # Interesse, KEIN Loop). Erst wenn zusätzlich eine stilistische Wiederholung vorliegt
                # (gleicher Satzanfang oder Echo), wird daraus 'theme_fixation'.
                if any(t in ("echo_loop", "opening_loop") for t in types):
                    types.append("theme_fixation")
                else:
                    types.append("theme_focus")

        # Reihenfolge stabilisieren, Duplikate raus
        seen = set()
        types = [t for t in types if not (t in seen or seen.add(t))]
        if any(t in LOOP_TYPES for t in types):
            # feste Priorität (Opening vor Echo vor Thema), unabhängig von der Erkennungsreihenfolge
            classification = next(t for t in LOOP_TYPES if t in types)
        elif "legit_repeat" in types:
            classification = "legit_repeat"
        elif "theme_focus" in types:
            classification = "theme_focus"
        else:
            classification = "normal"

        rec = {"tick": int(tick), "stream": stream, "source": source, "text_head": text[:160],
               "length": len(text), "opener": opener, "types": types, "classification": classification,
               "is_loop": classification in LOOP_TYPES,
               "scores": {"echo_jaccard": best["jaccard"], "echo_trigram": best["trigram"],
                          "sentence_echo": sentence_echo, "prompt_jaccard": prompt_j},
               "theme_tokens": theme_tokens[:5], "has_prompt": prompt is not None}
        self.records.append(rec)
        if len(self.records) > 1000:
            self.records = self.records[-1000:]
        self.stats["observed"] += 1
        self.stats[stream] = self.stats.get(stream, 0) + 1
        self.stats[classification] = self.stats.get(classification, 0) + 1
        self._remember(tick, stream, text, prompt=prompt if stream == "chat" else None)
        return [rec]

    # ------------------------------------------------------------------ Ausgabe
    def drain_records(self):
        out = list(self.records)
        self.records = []
        return out

    def summary(self):
        top_openers = {}
        for a in self.answers:
            if a["opener"]:
                top_openers[a["opener"]] = top_openers.get(a["opener"], 0) + 1
        top = sorted(top_openers.items(), key=lambda kv: (-kv[1], kv[0]))[:5]
        return {"stats": dict(self.stats), "top_openers": [{"opener": k, "n": v} for k, v in top]}


def summarize_records(records):
    """Aggregat aus gespeicherten loop_events.jsonl-Zeilen (classification + types)."""
    stats = {"observed": 0, "opening_loop": 0, "echo_loop": 0, "theme_fixation": 0,
             "theme_focus": 0, "legit_repeat": 0, "normal": 0, "chat": 0, "self_statement": 0}
    by_type = {}
    openers, themes = {}, {}
    for r in records or []:
        if not isinstance(r, dict):
            continue
        stats["observed"] += 1
        c = r.get("classification", "normal")
        stats[c] = stats.get(c, 0) + 1
        s = r.get("stream", "chat")
        stats[s] = stats.get(s, 0) + 1
        for t in r.get("types") or []:
            by_type[t] = by_type.get(t, 0) + 1
        op = r.get("opener")
        if op:
            openers[op] = openers.get(op, 0) + 1
        for t in r.get("theme_tokens") or []:
            themes[t] = themes.get(t, 0) + 1
    return {"counts": stats, "by_type": by_type,
            "top_openers": [{"opener": k, "n": v} for k, v in sorted(openers.items(), key=lambda kv: (-kv[1], kv[0]))[:8]],
            "top_theme_tokens": [{"token": k, "n": v} for k, v in sorted(themes.items(), key=lambda kv: (-kv[1], kv[0]))[:8]]}
