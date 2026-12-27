"""Deterministische Chat-Kommandos an das Wesen (pur, kein LLM).

parse_command(text) → Kommando-Dict oder None (dann ist es freier Chat → LLM).
  stop · wo · folgen · kommen · warten(dauer_s) · gehen_zu(name)
resolve_object(name, x, y) → passendes Kartenobjekt aus objekte.json (nächstes zur Figur).
"""
import re

STOP_RE = re.compile(r"\b(stop|stopp|halt|hör auf|hoer auf|aufhören|bleib stehen|steh still)\b")
WO_RE = re.compile(r"\b(wo bist du|wo stehst du|wo genau|wo befindest du dich)\b")
FOLGE_RE = re.compile(r"\b(folg|folge|folgen|folgst|hinterher|lauf mir nach)\b")
KOMM_RE = re.compile(r"\b(komm|komme|kommst|herkommen|hierher|zu mir|besuch mich|besuche mich)\b")
WARTE_RE = re.compile(r"\b(warte|warten|bleib|bleiben)\b")
GEH_RE = re.compile(
    r"\b(?:geh|gehe|gehst|lauf|laufe|hin)\b[^.]*?\b(?:zu|zum|zur|nach|an|auf|bei|beim|vor)\b\s+(.{2,50})$")
GEH_SIMPLE_RE = re.compile(
    r"\b(?:geh|gehe|lauf|laufe)\s+(?:mal\s+|bitte\s+)?(?:zu\s+|nach\s+)?"
    r"(?:dem\s+|der\s+|die\s+|das\s+|den\s+|einem\s+|einer\s+|einen\s+)?([a-zäöüß][a-zäöüß\s-]{2,40})$")
POLITE_GEH_RE = re.compile(
    r"^(?:kannst|könntest|koenntest|würdest|wuerdest|magst|willst)\s+du\s+"
    r"(?:(?:bitte|mal|doch)\s+)*"
    r"(.+?)\s+(?:gehen|laufen|hin(?:gehen)?)\s*[?.!]*$")
_PREP_RE = re.compile(r"\b(?:zu|zum|zur|nach|an|auf|bei|beim|vor)\b")

_ALIASES = {
    "buch": "book", "buche": "book", "bücher": "book", "buecher": "book",
    "büchern": "book", "buechern": "book", "büche": "book", "bueche": "book",
    "hütte": "house", "huette": "house", "hütten": "house", "huetten": "house",
    "haus": "house", "hauses": "house", "häuser": "house", "haeuser": "house", "häusern": "house",
    "windmühle": "windmill", "windmuehle": "windmill", "mühle": "windmill", "muehle": "windmill",
    "zelt": "tent", "zelte": "tent", "zelten": "tent", "campingzelt": "tent",
    "baum": "tree", "bäume": "tree", "baeume": "tree", "bäumen": "tree",
    "tisch": "table", "tische": "table", "tischen": "table",
    "apfel": "apple", "äpfel": "apple", "aepfel": "apple", "äpfeln": "apple",
    "kuchen": "cake", "torte": "cake",
    "pferd": "horse", "pferde": "horse", "pferden": "horse",
    "huhn": "chicken", "hühner": "chicken", "huehner": "chicken", "hühnern": "chicken",
    "fisch": "fish", "fische": "fish", "fischen": "fish",
    "katze": "cat", "katzen": "cat",
}

_ART = ("dem", "der", "die", "das", "den", "einem", "einer", "einen", "ein", "eine", "beim", "am", "im", "zum", "zur")


def _clean_name(s):
    t = re.sub(r"[!?.,;:]+", " ", str(s or "").lower())
    words = [w for w in t.split() if w and w not in ("mal", "bitte", "doch", "jetzt", "schnell", "gleich")]
    while words and words[0] in _ART:
        words.pop(0)
    return " ".join(words).strip()


def parse_wait_seconds(text):
    t = str(text or "").lower()
    m = re.search(r"(\d+)\s*(s\b|sek|sekunden|min|minuten)", t)
    if m:
        n = int(m.group(1))
        return n * 60.0 if m.group(2).startswith("min") else float(n)
    if "kurz" in t or "bisschen" in t:
        return 10.0
    if "lang" in t:
        return 30.0
    return 15.0


def parse_command(text):
    """Chat-Nachricht → Kommando oder None (freier Chat)."""
    t = " ".join(str(text or "").lower().split())
    if not t:
        return None
    if STOP_RE.search(t):
        return {"typ": "stop"}
    if t.rstrip(" ?!.") == "wo warst du":
        return {"typ": "wo_warst"}
    if WO_RE.search(t):
        return {"typ": "wo"}
    # A question about a movement is not itself a movement request.
    if re.match(r"^(?:warum|wieso|weshalb|weswegen|was|wann|woher|wohin|wie|wer|welch\w*)\b", t):
        return None
    if FOLGE_RE.search(t):
        return {"typ": "folgen"}
    if KOMM_RE.search(t):
        return {"typ": "kommen"}
    if WARTE_RE.search(t):
        return {"typ": "warten", "dauer_s": parse_wait_seconds(t)}
    # Höfliche Bitte ("Kannst du zu den Büchern gehen?") in Imperativ umschreiben.
    mp = POLITE_GEH_RE.match(t)
    if mp and _PREP_RE.search(mp.group(1)):
        t = "geh " + mp.group(1).strip()
    m = GEH_RE.search(t) or GEH_SIMPLE_RE.search(t)
    if m:
        name = _clean_name(m.group(1))
        if name:
            return {"typ": "gehen_zu", "name": name}
    return None


def resolve_object(query, x=None, y=None, objects=None):
    """Objekt aus objekte.json zum Namen finden (Teilstring, kürzester/naher Treffer zuerst) oder None."""
    from . import worlddata as W
    q = _clean_name(query)
    if not q:
        return None
    src = W.OBJECTS if objects is None else objects
    tokens = [w for w in q.split() if len(w) >= 3] or [q]
    # Deutsche Alltagsnamen auf englische Assetnamen erweitern ("Bücher" → book), ohne
    # den Original-Token zu verlieren (deutsche Objektnamen wie "Alter Baum" bleiben gültig).
    expanded = list(tokens)
    for tok in tokens:
        alias = _ALIASES.get(tok)
        if alias and alias not in expanded:
            expanded.append(alias)
    tokens = expanded
    best = None
    for o in src or []:
        nm = str(o.get("name", "")).lower()
        if not nm:
            continue
        hit = sum(1 for tok in tokens if tok in nm)
        if hit == 0:
            continue
        score = -hit * 10.0 + len(nm) * 0.01
        if x is not None and y is not None:
            score += ((o.get("x", 0.0) - x) ** 2 + (o.get("y", 0.0) - y) ** 2) ** 0.5
        if best is None or score < best[0]:
            best = (score, o)
    return best[1] if best else None
