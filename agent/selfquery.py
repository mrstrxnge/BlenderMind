"""Small German intent filter for read-only access to personal evidence."""
import re


def intent(question):
    words = set(re.findall(r"\w+", question.casefold()))
    if not words.intersection({"du", "dich", "dir", "deine", "dein", "deiner", "deinen"}):
        return None
    if words & {"siehst", "hörst", "riechst", "schmeckst"}:
        return None
    if words & {"verändert", "verändertest", "früher", "inzwischen", "neuerdings", "geändert"}:
        return "change"
    if words & {"immer", "ständig", "häufig", "oft", "wieder", "gewohnheiten", "meistens"}:
        return "habit"
    if words & {"magst", "gerne", "gern", "lieber", "bevorzugst", "vorlieben", "lieblingsort",
                "lieblingsplatz", "lieblingsorte", "meidest", "vorliebe"}:
        return "choice"
    if "selbst" in words and words & {"beschreiben", "beschreibst", "weißt", "denkst", "gelernt"}:
        return "self"
    if words & {"bist", "wärst"} and words & {"ängstlich", "mutig", "faul", "neugierig", "vorsichtig"}:
        return "unsupported_trait"
    return None
