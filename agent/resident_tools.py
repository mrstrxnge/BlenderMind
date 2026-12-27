"""Small, read-only commands over a snapshot of one Live resident's experience."""
import json
import re
from dataclasses import dataclass
from math import isfinite
from .paths import route

SCHEMA = {"type": "object", "properties": {"werkzeug": {"type": "string"}},
          "required": ["werkzeug"], "additionalProperties": False}

HELP = """
Optional kannst du vor der Aktion einmal nur {"werkzeug": "Befehl"} ausgeben.
Befehle: position (eigener Standort), koerper (eigene Messwerte), erinnere Suchwort (eigene Erinnerungen).
orte [Seite] (bekannte Wegpunkte), route N (historischer Weg zur Nummer aus orte, heute eventuell blockiert).
Nichtleere notiz-Angaben werden bis zur Archivgrenze als eigene Fassungen gespeichert.
notizen [Suchwort] (aktuell), notizen archiv [Suchwort] oder notizen @Tick (letzte 32 Fassungen).
erfahrungen [Suchwort] oder erfahrungen #ID #ID (belegte Erlebnisse vergleichen).
untersuche (Sichtliste), untersuche N (aktueller Rang) oder untersuche Tick:N (nur diese Sicht).
Das Ergebnis ist eine Datenquelle. Erinnerungen können irren."""


def _event(m, row, world, now):
    """Only evidence types actually emitted by Live, never inferred legacy metadata."""
    ident, tick, status, text = row
    if (type(ident) is not int or ident <= 0 or type(tick) is not int or tick < 0
            or (now is not None and tick >= now) or not isinstance(m.get("text"), str) or not text.strip()
            or status != "confirmed" or m.get("legacy_inferred")
            or (world and m.get("world_id") != world) or not isinstance(m.get("evidence_refs"), list)):
        return
    for ref in m["evidence_refs"]:
        if not isinstance(ref, dict) or type(ref.get("tick")) is not int or ref["tick"] != tick:
            continue
        kind = ref.get("kind")
        source = (m.get("art"), m.get("origin"))
        if ((source == ("erlebnis", "world") and kind == "cell_entered")
                or (source == ("exploration", "action_result")
                    and kind in ("exploration_arrived", "exploration_aborted"))):
            return (*row, source[1], kind)


def _compare(events, term, ids):
    if ids:
        matches = [[e for e in events if e[0] == n] for n in ids]
        if ids[0] == ids[1] or any(len(group) != 1 for group in matches):
            return {"fehler": "Zwei verschiedene eindeutig belegte IDs erforderlich"}
        selected = [group[0] for group in matches]
    else:
        selected = [e for e in events if term in e[3].casefold()][:2]
    hits = [dict(id=i, tick=t, status=status, text=text, quelle=origin, beleg=kind)
            for i, t, status, text, origin, kind in selected]
    result = {"erlebnisse": hits, "hinweis": "Aktionsprotokolle belegen weder den heutigen Zustand "
                                            "noch eine vollständig ausgeführte Bewegung."}
    if len(hits) == 2:
        result.update(abstand_ticks=abs(hits[0]["tick"] - hits[1]["tick"]),
                      gleiche_belegart=hits[0]["beleg"] == hits[1]["beleg"])
    return result


@dataclass(frozen=True)
class Snapshot:
    pose: tuple
    needs: tuple
    memories: tuple

    trail: tuple = ()
    objects: tuple = ()
    notes: tuple = ()
    events: tuple = ()
    edges: tuple = ()
    start: int = 0
    tick: int = None
    history: tuple = ()
    archive_full: bool = False

    @classmethod
    def capture(cls, state, needs, memory, *, trail=None, seen=None, notebook="", world=None,
                tick=None, history=(), archive_full=False):
        rows, events = [], []
        for m in reversed(memory or ()):
            if not isinstance(m, dict) or (world and m.get("world_id") not in (None, world)):
                continue
            if m.get("superseded_by") or m.get("art") == "gespraech":
                continue
            rows.append((m.get("id"), m.get("tick"), m.get("epistemic_status", "unknown"),
                         str(m.get("text", ""))[:240]))
            event = _event(m, rows[-1], world, tick)
            if event:
                events.append(event)
            if len(rows) == 128:
                break
        # A duplicated memory ID cannot identify one experience reliably.
        ids = [row[0] for row in rows if type(row[0]) is int]
        events = [event for event in events if ids.count(event[0]) == 1]
        objects = tuple((str(o["name"])[:48], o["distance"], o["bearing"], o["confidence"])
                        for o in (seen or {}).values()
                        if isinstance(o, dict) and o.get("source") == "geometry" and not o.get("missing")
                        and isinstance(o.get("name"), str)
                        and all(type(o.get(k)) in (float, int) and isfinite(o[k])
                                for k in ("distance", "bearing", "confidence"))
                        and 0 < o["distance"] <= 12 and 0 <= o["confidence"] <= 1
                        and (tick is None or o.get("tick", tick) == tick))[:8]
        notes = tuple((i, line.strip()[:240]) for i, line in
                      enumerate((notebook or "")[:1500].splitlines(), 1) if line.strip())
        archive = []
        for item in (history or ())[:32]:
            if not isinstance(item, (list, tuple)) or len(item) != 2:
                continue
            t, value = item
            if (type(t) is int and t > 0 and (tick is None or t < tick)
                    and isinstance(value, str) and value.strip() and len(value) <= 1500):
                archive.append((t, value))
        points = trail.points if trail else ()
        start = next((n for n, x, y in points if (x, y) == (state.x, state.y)), 0)
        return cls(tuple(round(v, 2) for v in (state.x, state.y, state.yaw)),
                   tuple(needs.to_dict().items()), tuple(rows), points, objects, notes, tuple(events),
                   tuple(trail.edges) if trail else (), start, tick, tuple(archive), archive_full)

    def query(self, command):
        if not isinstance(command, str) or len(command) > 80 or not command.isprintable():
            return "invalid", {"fehler": "Ungültiger Befehl"}
        cmd = command.strip().casefold()
        if cmd == "position":
            return cmd, dict(zip(("x", "y", "blick_grad"), self.pose))
        if cmd == "koerper":
            return cmd, dict(self.needs)
        match = re.fullmatch(r"orte(?: ([1-9][0-9]?))?", cmd)
        if match:
            offset = (int(match[1] or 1) - 1) * 12
            points = [dict(n=n, x=round(x, 3), y=round(y, 3))
                      for n, x, y in self.trail[::-1][offset:offset + 12]]
            return "orte", {"wegpunkte": points, "hier": self.start or None,
                            "weitere": offset + 12 < len(self.trail)}
        match = re.fullmatch(r"route ([1-9][0-9]{0,17})", cmd)
        if match:
            return "route", route(self.trail, self.edges, self.start, int(match[1]))
        match = re.fullmatch(r"untersuche(?: (?:([0-9]{1,16}):)?([1-9][0-9]?))?", cmd)
        if match:
            if not match[2]:
                return "untersuche", {"tick": self.tick, "sicht": [
                    dict(rang=i, name=o[0], entfernung_m=o[1]) for i, o in enumerate(self.objects, 1)]}
            if match[1] and int(match[1]) != self.tick:
                return "untersuche", {"fehler": "Andere Sichtaufnahme"}
            index = int(match[2]) - 1
            if index >= len(self.objects):
                return "untersuche", {"fehler": "Nicht im Sichtfeld"}
            name, distance, bearing, confidence = self.objects[index]
            return "untersuche", dict(tick=self.tick, rang=index + 1, name=name, entfernung_m=distance,
                                      peilung_grad=bearing, rechts_grad=round((bearing-self.pose[2]+180)%360-180, 2),
                                      konfidenz=confidence, quelle="aktueller geometrischer Sichttest")
        match = re.fullmatch(r"notizen (?:archiv(?: ([\w -]{1,50}))?|@([1-9][0-9]{0,15}))", cmd)
        if match:
            if match[2]:
                for t, value in self.history:
                    if t == int(match[2]):
                        return "notizen", dict(tick=t, notiz=value)
                return "notizen", {"fehler": "Fassung nicht im Abruffenster"}
            term = match[1] or ""
            versions = [dict(tick=t, vorschau=value[:160]) for t, value in self.history
                        if term in value.casefold()]
            return "notizen", {"fassungen": versions[:5], "weitere": len(versions) > 5}
        match = re.fullmatch(r"notizen(?: ([\w -]{1,60}))?", cmd)
        if match:
            term = match[1] or ""
            lines = [dict(zeile=i, text=t) for i, t in self.notes if term in t.casefold()]
            return "notizen", {"zeilen": lines[:5], "weitere": len(lines) > 5}
        match = re.fullmatch(r"erfahrungen(?: #([1-9][0-9]{0,15}) #([1-9][0-9]{0,15})| ([\w -]{1,60}))?", cmd)
        if match:
            ids = (int(match[1]), int(match[2])) if match[1] else None
            return "erfahrungen", _compare(self.events, match[3] or "", ids)
        match = re.fullmatch(r"erinnere ([\w -]{2,60})", cmd)
        if match:
            term = match[1]
            hits = [dict(id=i, tick=t, status=status, text=text)
                    for i,t,status,text in self.memories if term in text.casefold()]
            return "erinnere", {"treffer": hits[:3]}
        return "invalid", {"fehler": "Unbekannter Befehl"}

    def result(self, command):
        name, data = self.query(command)
        if name == "notizen" and self.archive_full:
            data["hinweis"] = "Archiv voll. Neue Notizen bleiben nur im aktuellen Notizbuch."
        # JSON escapes ASCII controls, also escape Unicode line separators in model data.
        result = json.dumps(data, ensure_ascii=False)
        return name, re.sub(r"[\x85\u2028\u2029]", lambda m: "\\u%04x" % ord(m[0]), result)
