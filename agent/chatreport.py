"""Read-only chat investigation for both current and pre-trace Live runs."""
import hashlib
import json
import re
from collections import Counter
from pathlib import Path

from .chatdebug import links


def _rows(path, bad):
    if not path.is_file():
        return
    with path.open("rb") as f:
        for line in f:
            if not line.strip():
                continue
            try:
                obj = json.loads(line)
                if isinstance(obj, dict):
                    yield obj
                    continue
            except (ValueError, UnicodeError):
                pass
            bad[path.name] += 1


def _fingerprint(text):
    return hashlib.sha256(text.encode()).digest()


def _phrases(text):
    words = re.findall(r"\w+", text.casefold())
    return {tuple(words[i:i+4]) for i in range(len(words)-3)}


def _channel(line):
    for label, prefixes in (
        ("question", ("Beobachter sagt:", "Wahrgenommene Worte:")), ("history", ("Chatverlauf",)),
        ("self", ("Eigenschaften:", "Selbstbild:", "Du bist:", "magst", "Interessen:", "Vorhaben:")),
        ("memory", ("Erinnerung:", "Unverlierbar:")), ("handoff", ("Dein Stand",)),
        ("episodes", ("Ereigniserinnerungen",)), ("body", ("Körperzustand:",)),
        ("notes", ("Notizbuch:",))):
        if line.startswith(prefixes):
            return label
    return "other_context"


def _watch(state, action, phrase):
    hits = {_channel(line) for line in state.splitlines() if phrase in line.casefold()}
    for name in ("sagen", "merk", "denken"):
        if phrase in str(action.get(name, "")).casefold():
            hits.add(name)
    return sorted(hits)


def analyze(directory, *, show_text=False, tick=None, find=None):
    root = Path(directory)
    bad, counts, starts, samples = Counter(), Counter(), Counter(), {}
    messages, attempts, phases, signals = {}, [], [], []
    source, speech, first, last, last_phrase = Counter(), Counter(), {}, {}, {}
    flags = Counter()
    watch, watch_counts = [], Counter()
    model_stats = {}
    seen = set()
    requests, published, replies = {}, Counter(), Counter()
    per_message = Counter()
    tools, usage, controls = Counter(), Counter(), Counter()
    for e in _rows(root / "diagnostics.jsonl", bad):
        kind, mid = e.get("event"), e.get("message_id")
        if kind in ("start", "stop", "profile", "stopping", "model_change", "health_fail"):
            phases.append(e)
        rid = e.get("request_id")
        if kind == "request" and rid and e.get("operation") in ("chat", "action"):
            requests[rid] = (mid, e.get("tick"), e["operation"])
        if kind == "published":
            per_message[mid] += 1
            published[(mid, rid, e.get("tick"))] += 1
        if kind in ("expired", "superseded"):
            counts[kind] += 1
        if kind == "tool":
            tools[e.get("tool") or "unknown"] += 1
            usage[(rid, "tool")] += 1
            counts["tools"] += 1
            signals.append(e)
        if kind == "attempt":
            counts["attempts"] += 1
            if e.get("operation") in ("chat", "action"):
                usage[(rid, "attempt")] += 1
            if e.get("error_class"):
                counts["attempt_errors"] += 1
            if e.get("error_class") or e.get("operation") == "handoff" or e.get("tick") == tick:
                attempts.append(e)
        if kind == "received":
            route = e.get("route")
            messages[mid] = dict(id=mid, received_tick=e.get("tick"), received_ms=e["ms"],
                                 route=route, status="pending" if route == "chat" else "command",
                                 requests=[], history=[])
        if mid in messages:
            m = messages[mid]
            m["history"].append(kind)
            if kind == "request":
                m["requests"].append(e["request_id"])
                m.update(current_last=e.get("current_last"), memory_ids=e.get("memory_ids", []),
                         channel_chars=e.get("channel_chars", {}))
            if kind in ("published", "silent", "empty", "model_error", "failed", "expired", "superseded"):
                m.update(tick=e.get("tick"), status=kind, latency_ms=e["ms"]-m["received_ms"],
                         model=e.get("model"), other_matches=e.get("other_matches", {}))
    for e in _rows(root / "live_log.jsonl", bad):
        if e.get("evt") in ("pause", "resume", "stop"):
            controls[e["evt"]] += 1
        if e.get("evt") == "chat_in":
            counts["inbound_including_commands"] += int(e.get("n") or 0)
        if e.get("evt") in ("handoff_fehler","reflexion_fehler","runsummary_fehler","health_fail","handoff"):
            counts[e["evt"]] += 1
            signals.append({k: e[k] for k in ("evt","tick","t","art","finish_reason","final") if k in e})
    gates = {e.get("tick"): e for e in _rows(root / "chat_gate.jsonl", bad)}
    for row in _rows(root / "log.jsonl", bad):
        n = row.get("tick")
        counts["ticks"] += 1
        source[row.get("quelle") or "unknown"] += 1
        if row.get("llm_fehler"):
            counts["fallbacks"] += 1
        action = row.get("action") or {}
        a = str(action.get("sagen") or "").strip()
        chat = bool(row.get("chat_antwort"))
        state = row.get("state_text") or ""
        if find:
            hits = _watch(state, action, find.casefold())
            watch_counts.update(hits)
            if hits and (tick is None or tick == n):
                watch.append(dict(tick=n, fields=hits, fatigue=(row.get("beduerfnisse") or {}).get("muedigkeit")))
        diag = row.get("llm_diag") or {}
        model = row.get("model") or diag.get("model") or "unknown"
        if row.get("quelle") == "modell":
            bucket = model_stats.setdefault(model, dict(turns=0, response_label=0, errors=0))
            bucket["turns"] += 1
            bucket["response_label"] += int(diag.get("model_source") == "response")
            bucket["errors"] += int(bool(row.get("llm_fehler")))
        mind = row.get("mind") or {}
        if (mind.get("mental") or 0) >= .9:
            counts["mental_ge_90"] += 1
        if mind.get("sleep"):
            counts["sleep_ticks"] += 1
        mid = row.get("message_id")
        if chat and (mid or row.get("request_id")):
            replies[(mid, row.get("request_id"), n)] += 1
        gate = gates.get(n, {})
        if chat or mid or gate:
            questions = re.findall(r"^(?:Beobachter sagt|Wahrgenommene Worte): „(.*?)“$", state, re.M)
            prompt = gate.get("pending_prompt") or ""
            marker = "Wahrgenommene Worte: „" if "Wahrgenommene Worte: „" in state else "Beobachter sagt: „"
            if mid and marker in state:
                prompt = state.rsplit(marker, 1)[1].removesuffix("“")
            elif len(questions) == 1:
                prompt = questions[0]
            key = mid or f"legacy-{n}"
            m = messages.setdefault(key, dict(id=key, route="chat", status="published" if chat else "unknown"))
            if chat:
                m["status"] = "published"
            m.update(tick=n, model=model, visible_messages=len(questions))
            if not mid and not chat:
                m["status"] = gate.get("action", "unknown")
            if not mid and chat:
                channels = {"self": [], "history": [], "memory": [], "handoff": [], "episodes": []}
                for line in state.splitlines():
                    label = _channel(line)
                    if label in channels:
                        channels[label].append(line)
                m["other_matches"] = links(prompt, a, channels)["other_matches"]
            if show_text:
                m.update(question=prompt, answer=a)
                if not mid:
                    m["visible_questions"] = questions
            if chat:
                hits = links(prompt, a, {})
                m.update(question_terms=hits["question_terms"], shared_terms=hits["shared_terms"])
                notes = []
                if len(questions) > 1:
                    notes.append("multiple_messages")
                if hits["question_terms"] and not hits["shared_terms"]:
                    notes.append("no_shared_terms")
                if a and _fingerprint(a) in last:
                    notes.append("exact_repeat")
                    m["repeat_tick"] = last[_fingerprint(a)]
                matches = Counter(last_phrase[p] for p in _phrases(a) if p in last_phrase)
                if matches:
                    m["phrase_tick"], m["shared_phrases"] = matches.most_common(1)[0]
                    if m["shared_phrases"] >= 3:
                        notes.append("reused_phrases")
                if prompt and prompt not in state:
                    notes.append("prompt_unverified")
                m["review"] = notes
                flags.update(notes)
            seen.add(key)
        if a:
            counts["chat_speech" if chat else "free_speech"] += 1
            fp = _fingerprint(a)
            speech[fp] += 1
            first.setdefault(fp, n)
            last[fp] = n
            for phrase in _phrases(a):
                last_phrase[phrase] = n
            start = re.search(r"\w+", a.casefold())
            if start:
                word = start[0]
                starts[word] += 1
                samples.setdefault(word, n)
    # Cross-check the trace against executed rows, without copying question or answer text.
    for mid, rid, n in published.keys() | replies.keys():
        key = (mid, rid, n)
        valid = (mid and messages.get(mid, {}).get("route") == "chat"
                 and requests.get(rid) == (mid, n, "chat")
                 and per_message[mid] == published[key] == replies[key] == 1)
        counts["paired" if valid else "pairing_errors"] += 1
    counts["budget_errors"] = sum(n > (1 if kind == "tool" else 2)
                                  for (_, kind), n in usage.items())
    counts["orphan_calls"] = sum(n for (rid, _), n in usage.items() if rid not in requests)
    for m in messages.values():
        if m["status"] == "published" and m["id"] not in seen:
            m["review"] = ["missing_tick"]
            flags["missing_tick"] += 1
    try:
        summary = json.loads((root / "run_summary.json").read_text(encoding="utf-8"))
        phase = summary.get("phase", "legacy")
    except (OSError, ValueError, AttributeError):
        phase = "missing_or_unreadable"
    return dict(schema=1, phase=phase, counts=counts, tools=tools, controls=controls, source=source, models=model_stats, malformed=bad,
                status=Counter(m["status"] for m in messages.values()), review=flags,
                distinct_speech=len(speech), repeats=[dict(count=v, first=first[k], last=last[k])
                                                       for k,v in speech.most_common(8) if v > 1],
                starts=[dict(count=v, first=samples[k], **({"word": k} if show_text else {}))
                        for k,v in starts.most_common(5)],
                messages=[m for m in messages.values() if tick is None or tick in (m.get("tick"), m.get("received_tick"))],
                attempts=[e for e in attempts if tick is None or e.get("tick")==tick],
                phases=phases, signals=signals, watch_counts=watch_counts, watch=watch)
