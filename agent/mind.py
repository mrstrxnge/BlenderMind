"""Mind-Store: Selbst, Gedächtnis, Weltzustand, Chat, Langeweile. Kein bpy."""
import json
import os
import re
import time

from . import memorypolicy as MP
from . import provenance as PV
from . import similarity as SIM

SEED_SAAT = ["neugierig", "vorsichtig", "gesellig"]
SEED_SELBSTBILD = "Ich bin ein neugieriger kleiner Bewohner, der gern neue Ecken erkundet."
LIMITS = {"mag": 6, "mag_nicht": 6, "interessen": 3, "vorhaben": 2, "eigenschaften": 5}
BOREDOM_START = 20.0


def _seed(legacy=False):
    traits = SEED_SAAT if legacy else []
    return {
        "eigenschaften": list(traits), "mag": [], "mag_nicht": [], "interessen": [],
        "vorhaben": [], "selbstbild": SEED_SELBSTBILD if legacy else "", "saat": list(traits),
        "beduerfnisse": {}, "faehigkeiten": {},
    }


# --- Langeweile (rein deterministisch) ------------------------------------

def update_boredom(b, waited=False, new_objects=0, new_cell=False, interacted=False, chat=0):
    b = float(b) + 2.0 + (1.0 if waited else 0.0)
    if new_cell:
        b -= 12.0
    b -= 15.0 * max(0, int(new_objects))
    if interacted:
        b -= 20.0
    b -= 25.0 * max(0, int(chat))
    return round(max(0.0, min(100.0, b)), 1)


def boredom_text(b):
    v = int(round(b))
    if v >= 90:
        return f"Langeweile: {v}/100 — du langweilst dich sehr. Such dir etwas Neues."
    if v >= 70:
        return f"Langeweile: {v}/100 — es wird Zeit für etwas Neues."
    if v >= 40:
        return f"Langeweile: {v}/100 — es wird ruhig."
    return f"Langeweile: {v}/100 — es ist angenehm."


def boredom_hint(b):
    if b >= 90:
        return ("Hinweis: Du langweilst dich sehr. Geh in eine Ecke, die du noch nicht kennst, "
                "oder probiere etwas aus, das du noch nicht getan hast.")
    return None


def keywords(text):
    return [w for w in re.findall(r"[a-zäöüß]+", (text or "").lower()) if len(w) >= 4]


def _now_iso():
    return time.strftime("%Y-%m-%dT%H:%M:%S")


def _norm_list(items, max_len=None):
    """Strings säubern, trimmen, case-insensitiv deduplizieren, kappen."""
    out, seen = [], set()
    if isinstance(items, str):
        items = [items]
    if not isinstance(items, (list, tuple)):
        return out
    for x in items:
        if not isinstance(x, str):
            continue
        t = x.strip()[:80]
        if not t or t.lower() in seen:
            continue
        seen.add(t.lower())
        out.append(t)
        if max_len is not None and len(out) >= max_len:
            break
    return out


def _extend_capped(old, new, cap, add_max):
    new = _norm_list(new, add_max)
    if not new:
        return list(old)
    lowered = [o.lower() for o in old]
    combined = list(old)
    for t in new:
        if t.lower() not in lowered:
            combined.append(t)
            lowered.append(t.lower())
    while len(combined) > cap:
        combined.pop(0)   # älteste fallen raus
    return combined


def _atomic_write(path, text):
    tmp = path + ".tmp"
    with open(tmp, "w", encoding="utf-8") as f:
        f.write(text)
        f.flush()
        os.fsync(f.fileno())
    os.replace(tmp, path)


class MindStore:
    """Persistenter Selbst-/Gedächtniszustand im mind_dir."""

    keywords = staticmethod(keywords)

    def __init__(self, mind_dir, policy=None, *, legacy_seed=False):
        self.legacy_seed = legacy_seed
        self.dir = os.path.abspath(mind_dir)
        self.policy = policy or {}
        os.makedirs(self.dir, exist_ok=True)
        self.self_path = os.path.join(self.dir, "self.json")
        self.memory_path = os.path.join(self.dir, "memory.jsonl")
        self.world_path = os.path.join(self.dir, "world.json")
        self.chat_path = os.path.join(self.dir, "chat.jsonl")
        self.chat_in_path = os.path.join(self.dir, "chat_in.jsonl")
        self.chat_in_offset_path = os.path.join(self.dir, "chat_in.offset")
        self.self_data = _seed(self.legacy_seed)
        self.memory = []
        self.chat = []
        self.world = None
        self.boredom = BOREDOM_START
        self._chat_in_offset = 0
        self.load()

    # --- Laden / Speichern ---
    def load(self):
        if os.path.exists(self.self_path):
            # Never replace an unreadable profile with a fresh identity on the next save.
            with open(self.self_path, encoding="utf-8") as f:
                loaded = json.load(f)
            if not isinstance(loaded, dict):
                raise ValueError(f"Ungültiges Profil: {self.self_path}")
            d = _seed()
            for k, value in loaded.items():
                if k in d or k == "exploration":
                    if not isinstance(value, type(d.get(k, {}))):
                        raise ValueError(f"Ungültiges Feld {k} in {self.self_path}")
                d[k] = _norm_list(value) if isinstance(d.get(k), list) else value
            if "saat" not in loaded:
                # Only protect historical traits actually present in older files.
                d["saat"] = [t for t in SEED_SAAT if t in d["eigenschaften"]]
            self.self_data = d
        else:
            self.save_self()

        self.mentions_path = os.path.join(self.dir, "memory_mentions.jsonl")
        self._runtime_ctx = {}
        self._ingest_events = []
        self.memory = []
        if os.path.exists(self.memory_path):
            with open(self.memory_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:  # noqa: BLE001
                        continue
                    if isinstance(obj, dict) and isinstance(obj.get("text"), str):
                        self.memory.append(obj)

        self._next_id = 1
        for e in self.memory:
            if not isinstance(e.get("id"), int):
                e["id"] = self._next_id
            self._next_id = max(self._next_id, int(e["id"]) + 1)

        # Herkunftsmetadaten (Phase 1): alte Einträge rückwärtskompatibel ergänzen (idempotent).
        # Texte, `art`, `id` und Retrieval bleiben unverändert; nur fehlende Metadaten kommen dazu.
        migrated = 0
        for e in self.memory:
            try:
                ch = PV.ensure_metadata(e)
                if MP.enrich_counters(e):
                    ch = True
                if ch:
                    migrated += 1
            except Exception:  # noqa: BLE001
                pass
        # Crash-Konsistenz: superseded_by aus aus_id wiederherstellen / Zyklen entfernen (idempotent)
        try:
            if MP.repair_supersession(self.memory):
                migrated += 1
        except Exception:  # noqa: BLE001
            pass
        if migrated:
            self.save_memory()

        self.chat = []
        if os.path.exists(self.chat_path):
            with open(self.chat_path, encoding="utf-8") as f:
                for line in f:
                    line = line.strip()
                    if not line:
                        continue
                    try:
                        obj = json.loads(line)
                    except Exception:  # noqa: BLE001
                        continue
                    if isinstance(obj, dict) and isinstance(obj.get("text"), str):
                        self.chat.append(obj)

        self.world = None
        if os.path.exists(self.world_path):
            try:
                with open(self.world_path, encoding="utf-8") as f:
                    w = json.load(f)
                if isinstance(w, dict) and isinstance(w.get("tick"), (int, float)) and "x" in w and "y" in w:
                    self.world = w
                    self.boredom = float(w.get("boredom", BOREDOM_START))
            except Exception:  # noqa: BLE001
                self.world = None

        self._chat_in_offset = 0
        if os.path.exists(self.chat_in_offset_path):
            try:
                with open(self.chat_in_offset_path, encoding="utf-8") as f:
                    self._chat_in_offset = max(0, int(f.read().strip() or "0"))
            except Exception:  # noqa: BLE001
                self._chat_in_offset = 0

    # --- Pino-Prinzip: Bedürfnisse / Fähigkeiten / Kunst -------------------

    def needs_data(self):
        return dict(self.self_data.get("beduerfnisse") or {})

    def save_needs(self, v):
        self.self_data["beduerfnisse"] = {k: round(float(x), 3) for k, x in v.items()}
        self.save_self()

    def skills_data(self):
        return dict(self.self_data.get("faehigkeiten") or {})

    def save_skills(self, s):
        self.self_data["faehigkeiten"] = {k: round(float(x), 3) for k, x in s.items()}
        self.save_self()

    def save_self(self):
        _atomic_write(self.self_path, json.dumps(self.self_data, ensure_ascii=False, indent=2))

    def save_world(self, d):
        self.world = dict(d)
        if "boredom" in d:
            self.boredom = float(d["boredom"])
        _atomic_write(self.world_path, json.dumps(d, ensure_ascii=False))

    def save_memory(self):
        _atomic_write(self.memory_path, "".join(json.dumps(e, ensure_ascii=False) + "\n" for e in self.memory))

    # --- Schreiben ---
    def set_runtime_context(self, *, model=None, policy=None, policy_version=None, world_id=None,
                            world_revision=None):
        """Modell-/Policy-/Welt-Kontext für Herkunftsnachvollziehbarkeit (keine Bewertung nach Modell)."""
        if policy is not None:
            self._runtime_ctx["policy"] = policy
        for k, v in (("model", model), ("policy_version", policy_version), ("world_id", world_id),
                     ("world_revision", world_revision)):
            if v is not None:
                self._runtime_ctx[k] = v
        if policy is not None:
            self.policy = policy

    def drain_ingest_events(self):
        out = list(self._ingest_events)
        self._ingest_events = []
        return out

    def _dedupe_enabled(self):
        pol = self._runtime_ctx.get("policy") or getattr(self, "policy", None) or {}
        return bool(((pol.get("dedupe") or {}).get("enabled", False)))

    def _record_ingest(self, rec):
        self._ingest_events.append(rec)
        if len(self._ingest_events) > 200:
            self._ingest_events = self._ingest_events[-200:]

    def add_memory(self, art, text, tick, ort=None, wichtig=False, *, tags=None, source_tick=None,
                   origin=None, epistemic_status=None, evidence_refs=None, spatial=None):
        text = str(text).strip()
        if not text:
            return None
        if origin is None:
            origin, auto_ep = PV.origin_for_new(art, text)
            if epistemic_status is None:
                epistemic_status = auto_ep
        meta = PV.metadata(origin, epistemic_status, evidence_refs or [])
        entry = {"id": self._next_id, "t": _now_iso(), "tick": int(tick), "art": art, "text": text,
                 "ort": ort, "wichtig": bool(wichtig)}
        entry.update(meta)
        confirmed = meta["epistemic_status"] == "confirmed" and bool(meta["evidence_refs"])
        entry.update(MP.counters_default(tick, origin, confirmed=confirmed, evidence_refs=meta["evidence_refs"]))
        if tags is not None:
            entry["tags"] = list(tags)
        if source_tick is not None:
            entry["source_tick"] = int(source_tick)
        ctx = self._runtime_ctx
        if ctx.get("model") is not None:
            entry["created_by_model"] = str(ctx["model"])[:80]
        if ctx.get("policy_version") is not None:
            entry["policy_version"] = ctx["policy_version"]
        if ctx.get("world_id") is not None:
            entry["world_id"] = ctx["world_id"]
        if ctx.get("world_revision") is not None:
            entry["world_revision"] = ctx["world_revision"]
        # Optional vorbereitete räumliche Referenzen (Phase 2: nur speichern, keine künstliche Erzeugung für Altes)
        for k in ("world_id", "world_revision", "place_id", "observation_id", "object_refs", "action_result_id"):
            if isinstance(spatial, dict) and spatial.get(k) is not None:
                entry[k] = spatial[k]

        # --- Write-Time Memory Policy (konservativ; nur wenn Policy 'dedupe' aktiviert) ---
        if self._dedupe_enabled():
            pol = ctx.get("policy") or {}
            dec = MP.decide(entry, self.memory, policy=pol)
            rec = {"t": _now_iso(), "tick": int(tick), "art": art, "origin": origin, "action": dec["action"],
                   "reason": dec["reason"], "target_id": (dec["target"] or {}).get("id"),
                   "text_head": text[:100], "compared": dec["compared"], "ms": dec["ms"],
                   "scores": dec.get("rep")}
            if dec["action"] == "mention":
                tgt = dec["target"]
                tgt["mention_count"] = int(tgt.get("mention_count", 1)) + 1
                tgt["last_mentioned"] = int(tick)
                # Originaltext der Wiederholung verlustfrei ins Mention-Archiv (keine wachsenden Arrays im Eintrag)
                with open(self.mentions_path, "a", encoding="utf-8") as f:
                    f.write(json.dumps({"t": rec["t"], "tick": int(tick), "target_id": tgt.get("id"),
                                        "art": art, "origin": origin, "epistemic_status": meta["epistemic_status"],
                                        "text": text, "reason": dec["reason"]}, ensure_ascii=False) + "\n")
                    f.flush()
                self.save_memory()
                self._record_ingest(rec)
                return tgt
            if dec["action"] == "separate" and dec.get("cluster_id"):
                entry["cluster_id"] = dec["cluster_id"]
            self._record_ingest(rec)

        self._next_id += 1
        self.memory.append(entry)
        with open(self.memory_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
        return entry

    def record_exploration(self, status, tick, x, y):
        """Only terminal outcomes from the controller count as location evidence."""
        if status not in ("arrived", "aborted"):
            return
        arrived = status == "arrived"
        label = "Angekommen" if arrived else "Ziel aufgegeben"
        place_id = "xy:%d:%d" % (round(float(x)), round(float(y)))
        prior_visits = sum(1 for e in self.memory if e.get("art") == "exploration"
                           and e.get("place_id") == place_id)
        e = self.add_memory("exploration", f"{label} bei x={x:.2f}, y={y:.2f}.", tick,
                            ort=[x, y], tags=["ort", "ankunft" if arrived else "blockade"],
                            source_tick=tick, origin="action_result", epistemic_status="confirmed",
                            evidence_refs=[{"kind": "exploration_" + status, "tick": int(tick),
                                            "xy": [round(float(x), 2), round(float(y), 2)]}],
                            spatial={"place_id": place_id,
                                     "action_result_id": f"exploration_{status}:{int(tick)}",
                                     "world_id": self._runtime_ctx.get("world_id")})
        if isinstance(e, dict):
            e["visit_count"] = prior_visits + 1
            self.save_memory()
        return e

    def confirmed_exploration(self):
        for e in self.memory:
            if (e.get("art") == "exploration" and e.get("source_tick") == e.get("tick")
                    and isinstance(e.get("source_tick"), int)
                    and e.get("tags") in (["ort", "ankunft"], ["ort", "blockade"])):
                yield e

    def whereabouts(self):
        arrivals = [e for e in self.confirmed_exploration() if "ankunft" in e["tags"]]
        arrivals.sort(key=lambda e: e["id"], reverse=True)
        return " ".join(e["text"] for e in arrivals[:2]) or "Keine bestätigte Ankunft gespeichert."

    @property
    def explore_bonus(self):
        return self.self_data.get("exploration", {}).get("bonus", 0.0)

    def _learn(self):
        last = self.self_data.get("exploration", {}).get("last_id", 0)
        new = [e for e in self.confirmed_exploration() if e["id"] > last]
        if not new:
            return None
        points = round(self.explore_bonus * 100)
        for e in sorted(new, key=lambda e: e["id"]):
            points = max(-10, min(10, points + (1 if "ankunft" in e["tags"] else -1)))
            last = e["id"]
        self.self_data["exploration"] = {"bonus": points / 100, "last_id": last}
        return self.explore_bonus

    def add_chat(self, von, text, *, message_id=None, reply_to=None):
        text = str(text).strip()
        if not text:
            return None
        entry = {"t": _now_iso(), "von": von, "text": text}
        if message_id:
            entry["message_id"] = message_id
        if reply_to:
            entry["reply_to"] = reply_to
        ctx = self._runtime_ctx
        if ctx.get("model") is not None:
            entry["created_by_model"] = str(ctx["model"])[:80]
        self.chat.append(entry)
        with open(self.chat_path, "a", encoding="utf-8") as f:
            f.write(json.dumps(entry, ensure_ascii=False) + "\n")
            f.flush()
        return entry

    def read_chat_in(self):
        """Neue, vollständige Zeilen aus chat_in.jsonl (Offset persistiert)."""
        if not os.path.exists(self.chat_in_path):
            return []
        with open(self.chat_in_path, "rb") as f:
            f.seek(self._chat_in_offset)
            data = f.read()
        if not data:
            return []
        last_nl = data.rfind(b"\n")
        if last_nl == -1:
            return []
        chunk = data[:last_nl + 1]
        self._chat_in_offset += len(chunk)
        _atomic_write(self.chat_in_offset_path, str(self._chat_in_offset))
        out = []
        for line in chunk.decode("utf-8", "replace").splitlines():
            line = line.strip()
            if not line:
                continue
            try:
                obj = json.loads(line)
            except Exception:  # noqa: BLE001
                continue
            if isinstance(obj, dict) and isinstance(obj.get("text"), str) and obj["text"].strip():
                out.append(obj["text"].strip()[:1500])
        return out

    def recent_memory(self, n=3):
        mem = [m for m in self.memory if m.get("art") != "gespraech"]
        return mem[-n:] if n else []

    def memory_entries(self, kw=None, k=2):
        """Wie retrieve(): Einträge (nicht formatierte Zeilen) für Kontext & Audit.

        Die Auswahl enthält keine nahen Textduplikate (gleiche Aussage mit anderer Zahl/Formulierung);
        das reduziert das Memory-Memory-Rauschen im Kontext, ohne Einträge zu löschen."""
        # nur aktive Repräsentationen (superseded Quellen bleiben im Archiv/Bestand, aber nicht im Kontext)
        mem = [m for m in self.memory if m.get("art") != "gespraech" and not m.get("superseded_by")]
        selected, selected_texts, selected_ids = [], [], set()

        def take(m):
            text = str(m.get("text", ""))
            # exact and near duplicates (similarity thresholds like ContextAudit)
            for old in selected_texts:
                if (" ".join(text.lower().split()) == " ".join(old.lower().split())):
                    return False
                rep = SIM.compare_prepared(SIM.Claim(text), SIM.Claim(old), jaccard_min=0.65,
                                           trigram_min=0.8, similar_min_jaccard=0.5, similar_only=True)
                if rep is not None:
                    return False
            selected.append(m)
            selected_texts.append(text)
            selected_ids.add(id(m))
            return True

        # jüngste 3 eindeutige (maximal die letzten 12 Kandidaten prüfen, begrenzte Arbeit)
        recent_count = 0
        for m in reversed(mem[-12:]):
            if recent_count >= 3:
                break
            if take(m):
                recent_count += 1
        if kw and k > 0:
            wanted = set(kw)
            older = mem[:-3]
            scored = []
            for idx, m in enumerate(older):
                if id(m) in selected_ids:
                    continue
                toks = set(keywords(m.get("text", "")))
                score = len(toks & wanted)
                if score > 0:
                    scored.append((-score, -idx, m))   # höhere Überlappung, bei Gleichstand neuer zuerst
            scored.sort(key=lambda t: (t[0], t[1]))
            added = 0
            for _, _, m in scored:
                if added >= k:
                    break
                if take(m):
                    added += 1
        order = {id(m): i for i, m in enumerate(mem)}
        selected.sort(key=lambda m: order.get(id(m), 0))
        return selected

    def retrieve(self, kw=None, k=2):
        """Letzte 3 Gedächtnis-Einträge + bis zu k ältere mit Stichwort-Treffer (chronologisch)."""
        return self.memory_entries(kw, k)

    def format_memory_line(self, entry, tick):
        txt = str(entry.get("text", ""))[:220]
        try:
            age = int(tick) - int(entry.get("tick", tick))
        except Exception:  # noqa: BLE001
            age = 0
        if age <= 0:
            return f"[jetzt] {txt}"
        if age == 1:
            return f"[vor 1 Tick] {txt}"
        if age < 200:
            return f"[vor {age} Ticks] {txt}"
        return f"[{str(entry.get('t', ''))[:16].replace('T', ' ')}] {txt}"

    def memory_lines(self, tick, kw=None, k=2):
        return [self.format_memory_line(e, tick) for e in self.retrieve(kw, k)]

    # --- Selbsttext ---
    def format_self_lines(self):
        d = self.self_data
        lines = []
        if d.get("selbstbild"):
            lines.append("Selbstbild: " + d["selbstbild"][:600])
        for key, label, limit in (("eigenschaften", "Eigenschaften", LIMITS["eigenschaften"]),
                                  ("mag", "magst", 4), ("mag_nicht", "magst nicht", 4),
                                  ("interessen", "Interessen", 2), ("vorhaben", "Vorhaben", 1)):
            if d[key]:
                lines.append(f"{label}: " + ", ".join(d[key][:limit]))
        return lines

    # --- Reflexion mergen ---
    def merge_reflection(self, res, tick):
        """Deterministisches Mergen der Reflexions-Antwort in self.json. Rückgabe: Änderungen."""
        changes = {}
        if not isinstance(res, dict):
            return changes
        d = self.self_data

        for key, neu_key in (("mag", "mag_neu"), ("mag_nicht", "mag_nicht_neu")):
            new = _extend_capped(d[key], res.get(neu_key), LIMITS[key], 2)
            if new != d[key]:
                d[key] = new
                changes[key] = new

        if isinstance(res.get("interessen"), list):
            inter = _norm_list(res["interessen"], LIMITS["interessen"])
            if inter and inter != d["interessen"]:
                d["interessen"] = inter
                changes["interessen"] = inter
        if isinstance(res.get("vorhaben"), list):
            vor = _norm_list(res["vorhaben"], LIMITS["vorhaben"])
            if (vor or res.get("vorhaben_beendet") is True) and vor != d["vorhaben"]:
                d["vorhaben"] = vor
                changes["vorhaben"] = vor

        eig = res.get("eigenschaft")
        if isinstance(eig, str) and eig.strip():
            t = eig.strip()[:40]
            if t.lower() not in [e.lower() for e in d["eigenschaften"]]:
                d["eigenschaften"].append(t)
                saat = [s.lower() for s in d["saat"]]
                while len(d["eigenschaften"]) > LIMITS["eigenschaften"]:
                    idx = next((i for i, e in enumerate(d["eigenschaften"]) if e.lower() not in saat), None)
                    if idx is None:
                        break
                    d["eigenschaften"].pop(idx)
                changes["eigenschaften"] = list(d["eigenschaften"])

        sb = res.get("selbstbild")
        if isinstance(sb, str) and sb.strip():
            sb = sb.strip()[:600]
            if sb != d["selbstbild"]:
                d["selbstbild"] = sb
                changes["selbstbild"] = sb

        zus = res.get("zusammenfassung")
        if isinstance(zus, str) and zus.strip():
            zus = zus.strip()[:1200]
            self.add_memory("reflexion", zus, tick, wichtig=True)
            changes["zusammenfassung"] = zus

        learned = self._learn()
        if learned is not None:
            changes["explore_bonus"] = learned
        if changes:
            self.save_self()
        return changes

    # --- Neu beginnen ---
    def archive_and_reset(self):
        """mind_dir → mind_alt_<zeitstempel>, danach frisches Saat-Profil."""
        alt = None
        if os.path.isdir(self.dir) and any(
                os.path.exists(os.path.join(self.dir, f))
                for f in ("self.json", "memory.jsonl", "world.json", "chat.jsonl")):
            alt = f"{self.dir.rstrip('/')}_alt_{time.strftime('%Y%m%d-%H%M%S')}"
            n = 1
            while os.path.exists(alt):
                n += 1
                alt = f"{self.dir.rstrip('/')}_alt_{time.strftime('%Y%m%d-%H%M%S')}_{n}"
            os.replace(self.dir, alt)
        os.makedirs(self.dir, exist_ok=True)
        self.self_data = _seed(self.legacy_seed)
        self.memory = []
        self._next_id = 1
        self.chat = []
        self.world = None
        self.boredom = BOREDOM_START
        self._chat_in_offset = 0
        for f in ("chat_in.offset",):
            p = os.path.join(self.dir, f)
            if os.path.exists(p):
                os.remove(p)
        self.save_self()
        return alt
