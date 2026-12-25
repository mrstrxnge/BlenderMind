"""Deterministische lexikalische Ähnlichkeit + Bedeutungs-Guards (pur; kein bpy, kein Modell, kein Netz).

Phase 1: nur Analyse/Telemetrie. Es wird nichts zusammengeführt oder verworfen.
"""
import re

# Content-Stopwörter (deutsch). Absichtlich konservativ: kurze Funktionswörter fliegen raus,
# bedeutungstragende Wörter (auch Verneinungen/Zeitwörter) bleiben für die Guards separat erhalten.
STOPWORDS = {
    "dass", "dieser", "diese", "dieses", "diesem", "diesen", "einen", "einem", "einer", "eines", "nicht", "auch",
    "aber", "oder", "und", "mit", "von", "auf", "aus", "bei", "nach", "über", "unter", "vor", "für", "gegen", "durch",
    "ohne", "um", "als", "wie", "ich", "mich", "mir", "du", "dich", "dir", "er", "sie", "es", "wir", "ihr", "der", "die",
    "das", "den", "dem", "des", "ein", "eine", "ist", "sind", "war", "waren", "hat", "haben", "hatte", "hatten", "wird",
    "werden", "kann", "können", "muss", "müssen", "soll", "sollen", "will", "wollen", "wieder", "noch", "schon", "sehr",
    "mehr", "dann", "wenn", "weil", "dort", "hier", "jetzt", "immer", "nichts", "etwas", "man", "sich", "nur", "gerade",
    "heute", "gestern", "etwa", "ungefähr", "vielleicht", "eigentlich", "ganz", "mal", "doch", "denn", "mein", "meine",
    "meinen", "meinem", "meiner", "dein", "deine", "deinen", "deinem", "deiner", "sein", "seine", "seinen", "seinem",
    "seiner", "ihre", "ihren", "ihrem", "ihrer", "dich", "uns", "euch", "mich", "dies", "jede", "jeder", "jedes",
    "alle", "allen", "allem", "aller", "beim", "zum", "zur", "vom", "im", "am", "an", "in", "zu", "so", "da", "wo", "wer",
    "was", "warum", "wieso", "weshalb", "welche", "welcher", "welches", "dieser", "dieses", "diese", "diesem", "diesen",
}

# --- Bedeutungs-Guards ------------------------------------------------------
NEGATIONS = {"nicht", "kein", "keine", "keinen", "keinem", "keiner", "keines", "nie", "niemals", "nirgends",
             "nirgendwo", "ohne", "nichts", "weder", "keinerlei"}
PAST_CUES = {"war", "waren", "hatte", "hatten", "wurde", "wurden", "frueher", "damals", "gestern", "einmal",
             "besucht", "besuchte", "gesehen", "entdeckt", "gefunden", "gegangen", "gelaufen", "angekommen",
             "erlebt", "lag", "stand", "ging", "lief", "sah", "kam", "blieb", "schlief", "ass", "trank", "sprach"}
PRESENT_CUES = {"bin", "bist", "ist", "sind", "gerade", "jetzt", "aktuell", "momentan", "heute", "hier"}
INTENT_CUES = {"moechte", "will", "willst", "wollen", "werde", "wirst", "werden", "plane", "planst", "plant",
               "gedenke", "soll", "sollst", "sollen", "vorhaben"}
EXPERIENCE_CUES = {"war", "waren", "hatte", "hatten", "habe", "hast", "hat", "haben", "wurde", "wurden", "besucht",
                   "gesehen", "entdeckt", "gefunden", "gegangen", "gelaufen", "erlebt", "angekommen"}
ENTITY_IGNORE = {"ich", "du", "er", "sie", "es", "wir", "ihr", "der", "die", "das", "den", "dem", "des", "ein", "eine",
                 "einen", "einem", "einer", "mein", "meine", "meinen", "meinem", "meiner", "dein", "deine", "deinen",
                 "aber", "und", "oder", "doch", "nicht", "kein", "keine", "was", "wer", "wie", "wo", "warum", "wenn",
                 "dann", "als", "so", "ja", "nein", "hallo", "hi", "hey"}


def fold(text):
    """Kleinschreibung, Umlaute ausgeschrieben, Satzzeichen → Leerzeichen, Leerraum normalisiert."""
    s = str(text or "").lower()
    s = (s.replace("ä", "ae").replace("ö", "oe").replace("ü", "ue").replace("ß", "ss"))
    s = re.sub(r"[^a-z0-9]+", " ", s)
    return " ".join(s.split())


def all_tokens(text):
    return fold(text).split()


def content_tokens(text):
    return [w for w in all_tokens(text) if len(w) >= 4 and w not in STOPWORDS]


def _sets(a, b):
    ta = set(a) if not isinstance(a, str) else set(content_tokens(a))
    tb = set(b) if not isinstance(b, str) else set(content_tokens(b))
    return ta, tb


def jaccard_tokens(ta, tb):
    a, b = set(ta), set(tb)
    if not a or not b:
        return 0.0
    return len(a & b) / len(a | b)


def jaccard(a, b):
    ta, tb = _sets(a, b)
    return jaccard_tokens(ta, tb)


def _trigram_set(text):
    s = fold(text)
    if len(s) < 3:
        return {s} if s else set()
    return {s[i:i + 3] for i in range(len(s) - 2)}


def trigram_cosine(a, b):
    ga, gb = _trigram_set(a), _trigram_set(b)
    if not ga or not gb:
        return 0.0
    return len(ga & gb) / ((len(ga) * len(gb)) ** 0.5)


def opener(text, n=3):
    """Erste n Content-Tokens (für Satzanfangs-Wiederholungen)."""
    return " ".join(content_tokens(text)[:max(0, int(n))])


def numbers(text):
    """Zahlenwerte (inkl. Dezimal, Komma/Punkt) canonical als Strings."""
    out = set()
    for raw in re.findall(r"\d+(?:[.,]\d+)?", str(text or "")):
        try:
            v = float(raw.replace(",", "."))
            out.add(f"{v:g}")
        except ValueError:
            out.add(raw)
    return out


def entities(text):
    """Großgeschriebene Wörter (deutsche Substantive/Eigennamen) als grobe Entitätsmenge."""
    words = re.findall(r"[A-Za-zÄÖÜäöüß][A-Za-zÄÖÜäöüß0-9\-]*", str(text or ""))
    out = set()
    for w in words:
        if not w[:1].isupper():
            continue
        f = fold(w)
        if len(f) >= 3 and f not in ENTITY_IGNORE:
            out.add(f)
    return out


def _has_negation(tokens):
    return any(t in NEGATIONS for t in tokens)


def _intent(tokens, raw):
    s = " " + fold(raw) + " "
    if any(t in INTENT_CUES for t in tokens):
        return True
    return " habe vor " in s or " hab vor " in s or " nehme mir vor " in s


def _experience(tokens, raw):
    return any(t in EXPERIENCE_CUES for t in tokens)


def compare_claims(a, b, *, jaccard_min=0.70, trigram_min=0.80, similar_min_jaccard=0.50):
    """Vergleicht zwei Aussagen konservativ. Rückgabe: dict mit Scores, Guards, same_claim.

    same_claim ist nur True, wenn die Texte hinreichend ähnlich sind UND kein Bedeutungs-Guard
    anschlägt (Verneinung, Zeitbezug, Absicht vs. Erlebnis, Zahlen, Entitäten). Im Zweifel: False.
    """
    raw_a, raw_b = str(a or ""), str(b or "")
    ta, tb = all_tokens(raw_a), all_tokens(raw_b)
    j = jaccard_tokens(set(content_tokens(raw_a)), set(content_tokens(raw_b)))
    t = trigram_cosine(raw_a, raw_b)
    similar = (j >= jaccard_min) or (t >= trigram_min and j >= similar_min_jaccard)
    reasons = []

    if _has_negation(ta) != _has_negation(tb):
        reasons.append("negation")

    past_a, past_b = any(x in PAST_CUES for x in ta), any(x in PAST_CUES for x in tb)
    pres_a, pres_b = any(x in PRESENT_CUES for x in ta), any(x in PRESENT_CUES for x in tb)
    int_a, int_b = _intent(ta, raw_a), _intent(tb, raw_b)
    exp_a, exp_b = _experience(ta, raw_a), _experience(tb, raw_b)

    if (past_a or exp_a) != (past_b or exp_b) and (pres_a or pres_b or int_a or int_b):
        reasons.append("time_reference")
    if (int_a and not int_b and (exp_b or past_b)) or (int_b and not int_a and (exp_a or past_a)):
        reasons.append("intent_vs_experience")

    if numbers(raw_a) != numbers(raw_b):
        reasons.append("numbers")
    if entities(raw_a) != entities(raw_b):
        reasons.append("entities")

    conflict = bool(reasons)
    return {"jaccard": round(j, 3), "trigram": round(t, 3), "similar": bool(similar),
            "meaning_conflict": conflict, "reasons": reasons, "same_claim": bool(similar and not conflict)}


def echo_similarity(a, b, *, jaccard_min=0.65, trigram_min=0.80):
    """Stilistische/antwortliche Wiederholung (für Loop-Monitor; ohne Bedeutungs-Guards)."""
    j = jaccard(a, b)
    t = trigram_cosine(a, b)
    return {"jaccard": round(j, 3), "trigram": round(t, 3), "echo": bool(j >= jaccard_min or t >= trigram_min)}


def prompt_similarity(a, b):
    """Ähnlichkeit zweier Gesprächsanlässe (Beobachter-Nachrichten)."""
    return round(max(jaccard(a, b), trigram_cosine(a, b)), 3)
