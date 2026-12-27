"""Kontext- & Gedächtnismanagement (v3): Handoff, Remarkable-Memory, Konsolidierung, Kontextauswahl. Kein bpy.

- Context Handoff: alle HANDOFF_EVERY Ticks schreibt das Modell einen kompakten Stand
  (stand/ereignisse/entwicklungen/entscheidungen/aufgaben/fakten) → `handoff.json` + `handoffs/`.
- Remarkable Memory: außergewöhnliche Erinnerungen (`remarkable.jsonl`), unabhängig von Handoffs,
  werden passend zum aktuellen Kontext in den Zustandstext geladen.
- Memory Consolidation: deterministisch (Duplikate verschmelzen, alte Erinnerungen archivieren)
  + LLM-Vorschläge (zusammenfassen / veraltet / beziehungen) aus demselben Aufruf wie der Handoff.
"""
import json
import os
import re

from .decisionaudit import experience_label

HANDOFF_EVERY = 100
CONSOLIDATE_TICKS = 50           # deterministische Konsolidierung zwischendurch
MAX_REMARKABLE = 12
ARCHIVE_AFTER_TICKS = 450        # so alte einfache Erinnerungen wandern ins Archiv
MIN_TEXT_LEN = 2

STOPWORDS = {
    "dass", "dieser", "diese", "dieses", "einen", "einem", "einer", "nicht", "auch", "aber", "oder", "und", "mit",
    "von", "auf", "aus", "bei", "nach", "über", "unter", "vor", "für", "gegen", "durch", "ohne", "um", "als", "wie",
    "ich", "mich", "mir", "du", "dich", "dir", "er", "sie", "es", "wir", "ihr", "der", "die", "das", "den", "dem",
    "des", "ein", "eine", "ist", "sind", "war", "waren", "hat", "haben", "hatte", "wird", "werden", "kann", "können",
    "muss", "müssen", "soll", "sollen", "will", "wollen", "wieder", "noch", "schon", "sehr", "mehr", "dann", "wenn",
    "weil", "dort", "hier", "jetzt", "immer", "nichts", "etwas", "man", "sich", "nur", "schon", "sehr", "gerade",
    "heute", "gestern", "wieder", "etwa", "ungefähr", "vielleicht", "eigentlich", "ganz", "mal", "doch", "denn",
}


def _tokens(text):
    return [w for w in re.findall(r"[a-zäöüß]+", (text or "").lower()) if len(w) >= 3]


def keywords(text):
    return [w for w in _tokens(text) if len(w) >= 4 and w not in STOPWORDS]


def _norm(text):
    return " ".join(_tokens(text))


def _read_jsonl(path):
    out = []
    if not os.path.exists(path):
        return out
    with open(path, encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(obj, dict):
                out.append(obj)
    return out


def _atomic_write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


def _clean_list(items, max_len=4, max_chars=160):
    out, seen = [], set()
    if isinstance(items, str):
        items = [items]
    if not isinstance(items, (list, tuple)):
        return out
    for x in items:
        if not isinstance(x, str):
            continue
        t = " ".join(x.split())[:max_chars]
        if not t or t.lower() in seen:
            continue
        seen.add(t.lower())
        out.append(t)
        if len(out) >= max_len:
            break
    return out


class ContextMemory:
    """Verwaltet Handoff, Remarkable-Memories und Konsolidierung über dem MindStore."""

    def __init__(self, mind):
        self.mind = mind
        d = mind.dir
        self.handoff_path = os.path.join(d, "handoff.json")
        self.handoffs_dir = os.path.join(d, "handoffs")
        self.remarkable_path = os.path.join(d, "remarkable.jsonl")
        self.archive_path = os.path.join(d, "memory_archiv.jsonl")
        self.handoff = None
        self.remarkable = []
        self.load()

    # ------------------------------------------------------------- Laden
    def load(self):
        self.handoff = None
        if os.path.exists(self.handoff_path):
            try:
                with open(self.handoff_path, encoding="utf-8") as f:
                    h = json.load(f)
                if isinstance(h, dict) and "stand" in h:
                    self.handoff = h
            except Exception:  # noqa: BLE001
                self.handoff = None
        self.remarkable = [e for e in _read_jsonl(self.remarkable_path) if isinstance(e.get("text"), str)]

    # ------------------------------------------------------------- Handoff
    def add_handoff(self, res, tick):
        """Handoff-Ergebnis des Modells übernehmen (inkl. remarkable_neu). Rückgabe: gespeicherter Handoff."""
        if not isinstance(res, dict):
            return None
        h = {
            "tick": int(tick),
            "stand": " ".join(str(res.get("stand") or "").split())[:400],
            "ereignisse": _clean_list(res.get("ereignisse"), 4),
            "entwicklungen": _clean_list(res.get("entwicklungen"), 3),
            "entscheidungen": _clean_list(res.get("entscheidungen"), 3),
            "aufgaben": _clean_list(res.get("aufgaben"), 3),
            "fakten": _clean_list(res.get("fakten"), 4),
        }
        self.handoff = h
        _atomic_write(self.handoff_path, json.dumps(h, ensure_ascii=False, indent=1))
        os.makedirs(self.handoffs_dir, exist_ok=True)
        _atomic_write(os.path.join(self.handoffs_dir, f"handoff_{int(tick):05d}.json"),
                      json.dumps(h, ensure_ascii=False, indent=1))
        for t in _clean_list(res.get("remarkable_neu"), 2, 240):
            self.add_remarkable(t, tick, "handoff")
        return h

    def fallback_handoff(self, since_handoff, tick, pos=None):
        """Deterministischer Not-Handoff, wenn das Modell nichts Brauchbares liefert (oder beim Beenden vorab)."""
        items = list(since_handoff or [])
        ereignisse = []
        for t in items[-30:]:
            line = f"Tick {t.get('tick')} ({experience_label(t)}): {t.get('aktion')} — {str(t.get('message', ''))[:80]}"
            if line not in ereignisse:
                ereignisse.append(line)
        old = self.handoff or {}
        h = {
            "tick": int(tick),
            "stand": f"Automatischer Stand: Tick {tick}" + (f", Position (x={float(pos[0]):.1f}, y={float(pos[1]):.1f})" if pos else "") + ".",
            "ereignisse": ereignisse[-4:], "entwicklungen": [], "entscheidungen": [],
            "aufgaben": list(old.get("aufgaben") or []), "fakten": list(old.get("fakten") or []),
        }
        self.handoff = h
        _atomic_write(self.handoff_path, json.dumps(h, ensure_ascii=False, indent=1))
        os.makedirs(self.handoffs_dir, exist_ok=True)
        _atomic_write(os.path.join(self.handoffs_dir, f"handoff_{int(tick):05d}.json"),
                      json.dumps(h, ensure_ascii=False, indent=1))
        return h

    def handoff_lines(self):
        h = self.handoff
        if not h:
            return []
        lines = []
        if h.get("stand"):
            lines.append(f"Dein Stand (Handoff von Tick {h.get('tick', 0)}): {h['stand']}")
        if h.get("ereignisse"):
            lines.append("Wichtige Ereignisse: " + " · ".join(h["ereignisse"][:4]))
        if h.get("entwicklungen"):
            lines.append("Entwicklungen: " + " · ".join(h["entwicklungen"][:3]))
        if h.get("entscheidungen"):
            lines.append("Entscheidungen: " + " · ".join(h["entscheidungen"][:2]))
        if h.get("aufgaben"):
            lines.append("Laufende Aufgaben: " + " · ".join(h["aufgaben"][:3]))
        if h.get("fakten"):
            lines.append("Fakten: " + " · ".join(h["fakten"][:4]))
        return lines

    # ------------------------------------------------------------- Remarkable
    def add_remarkable(self, text, tick, grund=""):
        text = " ".join(str(text or "").split())[:240]
        if len(text) < 4:
            return None
        norm = _norm(text)
        for e in self.remarkable:
            if _norm(e.get("text", "")) == norm:
                # Wiederholung zählt nur als Erwähnung — KEINE Aufwertung/kein Bestandsschutz durch n
                e["n"] = int(e.get("n", 1)) + 1
                e["mention_count"] = int(e.get("mention_count", 1)) + 1
                e["zuletzt"] = int(tick)
                return e
        e = {"tick": int(tick), "text": text, "grund": str(grund)[:60], "n": 1, "mention_count": 1}
        self.remarkable.append(e)
        popped = False
        if len(self.remarkable) > MAX_REMARKABLE:
            # Eviction nach Alter (nie die neuesten) — Wiederholungszahl n spielt keine Rolle mehr
            idx = min(range(len(self.remarkable) - 2), key=lambda i: self.remarkable[i]["tick"])
            self.remarkable.pop(idx)
            popped = True
        if popped:
            # Datei konsistent halten (sonst würden evictete Einträge beim nächsten Laden wieder auftauchen)
            _atomic_write(self.remarkable_path,
                          "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in self.remarkable))
        else:
            with open(self.remarkable_path, "a", encoding="utf-8") as f:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
                f.flush()
        return e

    def remarkable_lines(self, kw=None, limit=4):
        """Passende + neueste unverlierbare Erinnerungen (bei Bedarf in den aktiven Kontext)."""
        if not self.remarkable:
            return []
        wanted = set(kw or [])
        scored = []
        last_idx = len(self.remarkable) - 1
        for i, e in enumerate(self.remarkable):
            overlap = len(set(keywords(e.get("text", ""))) & wanted) * 2
            neu = 1 if i >= last_idx - 1 else 0
            scored.append((-(overlap * 3 + neu), -i, e))
        scored.sort(key=lambda t: (t[0], t[1]))
        picked = [e for _, _, e in scored[:limit]]
        picked.sort(key=lambda e: e.get("tick", 0))
        return ["Unverlierbar: " + e.get("text", "") for e in picked]

    # ------------------------------------------------------------- Chatverlauf
    def chat_history_lines(self, n=4, exclude=(), chars=120):
        if n <= 0:
            return []
        chat = []
        for c in reversed(self.mind.chat):
            if id(c) not in exclude and c.get("von") in ("beobachter", "wesen"):
                chat.append(c)
                if len(chat) == n:
                    break
        chat.reverse()
        # Restore question/reply adjacency after overlapping arrivals, without touching the archive.
        replies = {c["reply_to"]: c for c in chat if c.get("reply_to")}
        if replies:
            ids = {c.get("message_id") for c in chat if c.get("message_id")}
            ordered = []
            for c in chat:
                if c.get("reply_to") in ids:
                    continue
                ordered.append(c)
                if c.get("message_id") in replies:
                    ordered.append(replies[c["message_id"]])
            chat = ordered
        if not chat:
            return []
        parts = [("Empfangen" if c["von"] == "beobachter" else "Ich") + ": " + str(c.get("text", ""))[:chars]
                 for c in chat]
        return ["Chatverlauf (zuletzt): " + " · ".join(parts)]

    # ------------------------------------------------------------- Konsolidierung (deterministisch)
    def consolidate(self, tick, archive_after=ARCHIVE_AFTER_TICKS):
        """Exakte Duplikate als Erwähnung zählen (OHNE Aufwertung), alte unbestätigte Einträge archivieren.
        Bestätigte Ereignisse (confirmed + evidence_refs), Exploration, wichtige und superseded Einträge
        werden weder zusammengeführt noch archiviert."""
        mem = self.mind.memory
        vorher = len(mem)
        merged = {}
        out = []
        dupes = 0
        for m in mem:
            key = _norm(m.get("text", ""))
            confirmed = m.get("epistemic_status") == "confirmed" and bool(m.get("evidence_refs"))
            if (not key or m.get("art") == "exploration" or confirmed):
                out.append(m)
                continue
            if m.get("superseded_by"):
                # logisch ersetzt: nicht als Merge-Ziel/Kandidat verwenden, bleibt aber (bis ggf. Archiv) erhalten
                out.append(m)
                continue
            if key in merged:
                tgt = merged[key]
                # Wiederholung ist neutral: nur Erwähnungs-Zähler/Zeitstempel, kein n-Turbo, kein Bestandsschutz
                tgt["mention_count"] = int(tgt.get("mention_count", 1)) + 1
                tgt["last_mentioned"] = max(int(tgt.get("last_mentioned", tgt.get("tick", 0))), int(m.get("tick", 0)))
                tgt["zuletzt"] = max(int(tgt.get("zuletzt", tgt.get("tick", 0))), int(m.get("tick", 0)))
                dupes += 1
                continue
            e = dict(m)
            merged[key] = e
            out.append(e)

        fresh, arch = [], []
        for e in out:
            t = int(e.get("tick", tick))
            age = int(tick) - t
            last = int(e.get("zuletzt", e.get("last_mentioned", t)))
            confirmed = e.get("epistemic_status") == "confirmed" and bool(e.get("evidence_refs"))
            if e.get("superseded_by"):
                # Superseded Originale dürfen nach einer Schonfrist physisch ins Archiv (IDs/Texte/Verweise bleiben),
                # damit die Hauptdatei nicht unbegrenzt wächst.
                base_t = e.get("superseded_at") if isinstance(e.get("superseded_at"), int) else t
                if (tick - base_t > max(1, archive_after // 2) and e.get("art") in ("erlebnis", "erkenntnis", "reflexion")
                        and not e.get("wichtig") and not confirmed):
                    arch.append(e)
                else:
                    fresh.append(e)
            elif (age > archive_after and e.get("art") in ("erlebnis", "erkenntnis", "reflexion")
                    and not e.get("wichtig") and not confirmed and tick - last > archive_after // 2):
                arch.append(e)
            else:
                fresh.append(e)
        if arch:
            with open(self.archive_path, "a", encoding="utf-8") as f:
                for e in arch:
                    f.write(json.dumps(e, ensure_ascii=False) + "\n")
        if len(fresh) != len(mem) or dupes:
            self.mind.memory = fresh
            self.mind.save_memory()
        return {"vorher": vorher, "nachher": len(fresh), "duplikate": dupes, "archiviert": len(arch)}

    # ------------------------------------------------------------- Konsolidierung (LLM-Vorschläge)
    def apply_llm_consolidation(self, res, tick, id_map):
        """res: zusammenfassen/veraltet/beziehungen mit Nummern aus dem Prompt; id_map: Nummer→memory-id.

        Verlustfrei: Quellen bleiben als Originale in memory.jsonl erhalten und werden nur logisch
        superseded (superseded_by = neue ID / "stale"). Bestätigte Ereignisse (confirmed + Belege)
        werden NIE durch LLM-Zusammenfassungen ersetzt. Zusammenfassungen sind origin=summary/unconfirmed
        und zählen nie als Bestätigung. Keine Zyklen (werden validiert)."""
        if not isinstance(res, dict):
            return {"merged": 0, "stale": 0, "relations": 0}
        mind = self.mind

        def ids_of(nums):
            out = []
            for n in nums if isinstance(nums, (list, tuple)) else []:
                if type(n) is not int or not 1 <= n <= len(id_map):
                    return []
                key = id_map[n - 1]
                if key is None or key in out:
                    return []
                out.append(key)
            return out

        def is_confirmed(e):
            return e.get("epistemic_status") == "confirmed" and bool(e.get("evidence_refs"))

        by_id = {e.get("id"): e for e in mind.memory
                 if e.get("id") is not None and e.get("art") != "exploration"}
        superseded_ids = set()
        merged = 0
        stale = 0
        relations = 0

        def entries(key):
            value = res.get(key)
            return value if isinstance(value, list) else []

        for item in entries("zusammenfassen"):
            if not isinstance(item, dict):
                continue
            txt = " ".join(str(item.get("text") or "").split())[:240]
            requested = ids_of(item.get("aus"))
            src = [i for i in requested
                   if i in by_id and not by_id[i].get("superseded_by") and not is_confirmed(by_id[i])
                   and i not in superseded_ids]
            if len(txt) < 4 or not src:
                continue
            src_texts = [str(by_id[i].get("text", ""))[:80] for i in src[:3]]
            e = mind.add_memory("konsolidiert", txt, tick, wichtig=True, origin="summary",
                                epistemic_status="unconfirmed", evidence_refs=[])
            e["aus_id"] = src
            e["quellen"] = src_texts
            for i in src:
                by_id[i]["superseded_by"] = e["id"]
                by_id[i]["superseded_at"] = int(tick)
                by_id[i]["superseded_reason"] = "konsolidiert"
                superseded_ids.add(i)
            merged += 1

        for n in entries("veraltet"):
            for i in ids_of([n]):
                e = by_id.get(i)
                if e is not None and not e.get("superseded_by") and not is_confirmed(e) and i not in superseded_ids:
                    e["superseded_by"] = "stale"
                    e["superseded_at"] = int(tick)
                    e["superseded_reason"] = "veraltet_llm"
                    superseded_ids.add(i)
                    stale += 1

        for rel in entries("beziehungen"):
            if not isinstance(rel, dict):
                continue
            txt = " ".join(str(rel.get("text") or "").split())[:200]
            ab = [i for i in ids_of([rel.get("a"), rel.get("b")]) if i in by_id]
            if len(txt) < 4 or len(ab) < 2:
                continue
            ta = str(by_id[ab[0]].get("text", ""))[:60]
            tb = str(by_id[ab[1]].get("text", ""))[:60]
            mind.add_memory("beziehung", f"{txt} (»{ta}« ↔ »{tb}«)", tick)
            relations += 1

        if superseded_ids:
            # Zyklen-Schutz: repariert/entfernt ungültige Verweise (Originale bleiben erhalten)
            try:
                from . import memorypolicy as _MP
                _MP.repair_supersession(mind.memory)
            except Exception:  # noqa: BLE001
                pass
            mind.save_memory()
        return {"merged": merged, "stale": stale, "relations": relations}


class DeferredEvents:
    """Session-only FIFO. Bound reads and rotate oversized records without extra model calls."""
    def __init__(self):
        import sqlite3
        self.db = sqlite3.connect("")  # private temporary database, deleted on close
        self.db.execute("CREATE TABLE pending (body TEXT)")

        self._selected = []

    def _store(self, events):
        self.db.executemany("INSERT INTO pending VALUES (?)", ((json.dumps(e),) for e in events))

    def spill(self, events, frozen):
        """Keep the dispatched prefix and newest 64 records in RAM."""
        with self.db:
            self._store(events[frozen:-64])
        del events[frozen:-64]

    def batch(self, fresh):
        older = self.db.execute("SELECT rowid, body FROM pending ORDER BY rowid LIMIT 32").fetchall()
        self._selected = [(key,) for key, _ in older]
        return [json.loads(body) for _, body in older] + fresh

    def finish(self, batch, accepted_ticks):
        with self.db:
            # New rows can arrive while a worker is pending. Only acknowledge the snapshot.
            self.db.executemany("DELETE FROM pending WHERE rowid = ?", self._selected)
            self._store(e for e in batch if e["tick"] not in accepted_ticks)
        self._selected = []

    def close(self):
        self.db.close()


class HandoffText(str):
    """Keep the exact evidence selection with the request, never on a shared client."""
    def __new__(cls, text, ids, ticks):
        obj = super().__new__(cls, text)
        obj.ids = ids
        obj.ticks = ticks
        obj.accepted = obj
        return obj


def build_memory_input(mind, cm, tick, since_handoff, boredom, max_items=25, pos=None):
    from .brain import HANDOFF_SLOT, HANDOFF_RESERVE, MEMORY_PROMPT

    pos_txt = f", Position (x={float(pos[0]):.1f}, y={float(pos[1]):.1f})" if pos else ""
    now = f"Jetzt: Tick {tick}{pos_txt}."
    remaining = HANDOFF_SLOT - HANDOFF_RESERVE - 1200 - len((MEMORY_PROMPT + now).encode())
    rows = []

    def take(line, *, event=None, memory=None):
        nonlocal remaining
        # One logical record per line, including embedded line breaks.
        line = " ".join(line.splitlines())
        cost = len(line.encode()) + 1
        if cost <= remaining:
            rows.append((line, event, memory))
            remaining -= cost
            return True
        return False

    def event_line(t):
        line = f"- Tick {t['tick']} ({experience_label(t)}): {t['aktion']} → {t['message']}"
        for key, label in (("received", "empfangen"), ("sagen", "gesagt"), ("merk", "gemerkt")):
            if t.get(key):
                line += f" | {label}: {t[key]}"
        return line

    events = list(since_handoff or [])
    if events:
        take(event_line(events[-1]), event=events[-1]["tick"])
    if cm.handoff:
        take(f"Letzter Handoff (Tick {cm.handoff.get('tick')}): {cm.handoff.get('stand', '')}")
    # Alternate older pending events and recent memories. IDs remain stable on retry.
    items = [e for e in mind.memory if not e.get("superseded_by") and e.get("id") is not None]
    items = items[-max_items:] if max_items > 0 else []
    number = 1
    for i in range(max(len(events) - 1, len(items))):
        if i < len(events) - 1:
            take(event_line(events[i]), event=events[i]["tick"])
        if i < len(items):
            e = items[i]
            if take(f"{number}. [{e.get('art', '?')} · Tick {e.get('tick', '?')}] {e.get('text', '')}",
                    memory=e["id"]):
                number += 1
    for line in mind.format_self_lines():
        take(line)
    if cm.handoff and cm.handoff.get("aufgaben"):
        take("Damals laufende Aufgaben: " + " · ".join(cm.handoff["aufgaben"][:3]))
    for e in reversed(cm.remarkable[-8:]):
        take(f"Unverlierbare Erinnerung: {e.get('text', '')}")

    def render(records):
        return HandoffText("\n".join([r[0] for r in records] + [now]),
                           [r[2] for r in records if r[2] is not None],
                           {r[1] for r in records if r[1] is not None})

    text = render(rows)
    text.retry = render(rows[:(len(rows) + 1) // 2])
    return text, text.ids
