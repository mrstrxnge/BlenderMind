"""Tests für Aktionsvalidierung und Schema (ohne Netzwerk)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent import brain as B      # noqa: E402
from agent import worlddata as W  # noqa: E402


class ValidateTests(unittest.TestCase):
    def test_validate_clamps_ranges(self):
        a, w = B.validate_action({"aktion": "gehen", "richtung_grad": 250, "dauer_s": 12})
        self.assertEqual(a["richtung_grad"], 180)
        self.assertEqual(a["dauer_s"], 10.0)
        self.assertTrue(w)
        a8, _ = B.validate_action({"aktion": "gehen", "richtung_grad": 0, "dauer_s": 8})
        self.assertEqual(a8["dauer_s"], 8.0)
        a, w = B.validate_action({"aktion": "gehen", "richtung_grad": -999, "dauer_s": 0.01})
        self.assertEqual(a["richtung_grad"], -180)
        self.assertEqual(a["dauer_s"], 0.25)

    def test_validate_unknown_action_becomes_wait(self):
        a, w = B.validate_action({"aktion": "fliegen"})
        self.assertEqual(a["aktion"], "warten")
        self.assertTrue(w)

    def test_validate_missing_fields_get_defaults(self):
        a, w = B.validate_action({})
        self.assertEqual(a["aktion"], "warten")
        self.assertEqual(a["richtung_grad"], 0)
        self.assertEqual(a["dauer_s"], 1.0)
        self.assertNotIn("ziel", a)
        self.assertEqual(a["notiz"], "")
        self.assertEqual(a["denken"], "")
        self.assertTrue(w)

    def test_validate_truncates_notiz(self):
        a, _ = B.validate_action({"aktion": "warten", "notiz": "x" * 4000, "denken": "y" * 4000, "sagen": "z" * 4000})
        self.assertEqual(len(a["notiz"]), 1500)
        self.assertEqual(len(a["denken"]), 2000)
        self.assertEqual(len(a["sagen"]), 2500)

    def test_frei_denken_lange_texte_bleiben_ganz(self):
        """Lange Gedanken und Chat-Antworten werden NICHT abgeschnitten; keine Wortvorgaben im Prompt."""
        denken = " ".join(["Ich sehe das Wasserrad im Bach und fühle mich ruhig und neugierig."] * 18)  # ~234 Wörter
        sagen = " ".join(["Das Haus dort drüben gefällt mir sehr, die Sonne wärmt die Wand."] * 16)     # ~192 Wörter
        a, _ = B.validate_action({"aktion": "warten", "denken": denken, "sagen": sagen})
        self.assertEqual(a["denken"], denken)
        self.assertEqual(a["sagen"], sagen)
        self.assertGreater(len(a["denken"].split()), 200)
        self.assertNotIn("200 Wörter", B.LIFE_SYSTEM_PROMPT)
        self.assertNotIn("200 Wörter", B.REFLECTION_PROMPT)
        self.assertNotIn("gern 50", B.LIFE_SYSTEM_PROMPT)
        self.assertNotIn("gern ausführlich", B.LIFE_SYSTEM_PROMPT)
        self.assertNotIn("gern ausführlich", B.REFLECTION_PROMPT)

    def test_validate_drehen_zero_becomes_180(self):
        a, w = B.validate_action({"aktion": "drehen", "richtung_grad": 0})
        self.assertEqual(a["richtung_grad"], 180)
        self.assertTrue(any("180" in x for x in w))
        a, w = B.validate_action({"aktion": "drehen", "richtung_grad": -90})
        self.assertEqual(a["richtung_grad"], -90)
        self.assertEqual(w, [])
        a, _ = B.validate_action({"aktion": "gehen", "richtung_grad": 0})
        self.assertEqual(a["richtung_grad"], 0)

    def test_validate_merk_default_and_truncation(self):
        a, _ = B.validate_action({"aktion": "warten"})
        self.assertEqual(a["merk"], "")
        a, _ = B.validate_action({"aktion": "warten", "merk": "x" * 4000})
        self.assertEqual(len(a["merk"]), 1000)
        a, _ = B.validate_action({"aktion": "warten", "merk": "Der Baum ist schön."})
        self.assertEqual(a["merk"], "Der Baum ist schön.")

    def test_validate_non_dict_raises(self):
        with self.assertRaises(ValueError):
            B.validate_action("nur text")

    def test_validate_ignores_extra_fields(self):
        a, _ = B.validate_action({"aktion": "gehen", "ziel": "table", "foo": 1})
        self.assertNotIn("ziel", a)
        self.assertNotIn("foo", a)

    def test_validate_gehe_nach_rejected(self):
        a, w = B.validate_action({"aktion": "gehe_nach", "ziel": "huette"})
        self.assertEqual(a["aktion"], "warten")
        self.assertTrue(any("unbekannte Aktion" in x for x in w))


class SchemaTests(unittest.TestCase):
    def test_schema_lists_all_actions(self):
        enum = B.ACTION_SCHEMA["properties"]["aktion"]["enum"]
        self.assertEqual(set(enum), set(B.ALLOWED_ACTIONS))
        self.assertEqual(len(enum), 3)
        self.assertEqual(set(enum), {"gehen", "drehen", "warten"})
        for k in ("denken", "sagen", "aktion", "richtung_grad", "dauer_s", "motiv", "plan", "notiz", "merk"):
            self.assertIn(k, B.ACTION_SCHEMA["required"])
        self.assertEqual(B.ACTION_SCHEMA["properties"]["merk"]["type"], "string")

    def test_life_prompt_mentions_role_objects_chat(self):
        p = B.LIFE_SYSTEM_PROMPT
        for word in ("JSON", "Notizbuch", "merk", "keine Objektliste",
                     "Kamerabild", "plan", "gehen", "drehen", "warten"):
            self.assertIn(word, p)
        for gone in ("neugieriger", "stärkster Drang", "Angebot", "Bedürfnisse", "Langeweile",
                     "200 Wörter", "AUFGABE JETZT", "MUSS", "Standardfloskeln", "handle danach",
                     "gern ausführlich", "Creek Village", "gehe_nach", "Arbeite an der Aufgabe"):
            self.assertNotIn(gone, p)

    def test_prompts_ground_speaker_and_profile_roles(self):
        self.assertIn("nicht deine eigenen", B.LIFE_SYSTEM_PROMPT)
        self.assertIn("eigene Worte", B.MEMORY_PROMPT)
        self.assertIn("keine eigenen Vorlieben", B.REFLECTION_PROMPT)

    def test_prompt_allows_longer_walks(self):
        self.assertIn("0.25..10.0", B.LIFE_SYSTEM_PROMPT)
        self.assertIn("12 m", B.LIFE_SYSTEM_PROMPT)
        a, _ = B.validate_action({"aktion": "warten", "plan": ["gehen 0 12"]})
        self.assertEqual(a["plan"][0]["dauer_s"], 10.0)

    def test_reflection_schema_keys(self):
        for k in ("zusammenfassung", "mag_neu", "mag_nicht_neu", "eigenschaft", "interessen", "vorhaben", "selbstbild"):
            self.assertIn(k, B.REFLECTION_SCHEMA["required"])
        self.assertIn("mag", B.REFLECTION_PROMPT)
        self.assertIn("JSON", B.REFLECTION_PROMPT)

if __name__ == "__main__":
    unittest.main(verbosity=2)
