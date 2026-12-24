"""Tests für Aktionsvalidierung und Schema (ohne Netzwerk)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent import brain as B      # noqa: E402
from agent import worlddata as W  # noqa: E402


class ValidateTests(unittest.TestCase):
    def test_validate_clamps_ranges(self):
        a, w = B.validate_action({"aktion": "gehen", "richtung_grad": 250, "dauer_s": 9})
        self.assertEqual(a["richtung_grad"], 180)
        self.assertEqual(a["dauer_s"], 3.0)
        self.assertTrue(w)
        a, w = B.validate_action({"aktion": "gehen", "richtung_grad": -999, "dauer_s": 0.01})
        self.assertEqual(a["richtung_grad"], -180)
        self.assertEqual(a["dauer_s"], 0.25)

    def test_validate_bad_ziel_becomes_none(self):
        a, w = B.validate_action({"aktion": "gehe_nach", "ziel": "schatz", "notiz": "x"})
        self.assertIsNone(a["ziel"])
        self.assertTrue(any("ziel" in x.lower() for x in w))
        a, w = B.validate_action({"aktion": "gehe_nach", "ziel": "red_ball"})
        self.assertEqual(a["ziel"], "red_ball")
        self.assertEqual(w, [])

    def test_validate_unknown_action_becomes_wait(self):
        a, w = B.validate_action({"aktion": "fliegen"})
        self.assertEqual(a["aktion"], "warten")
        self.assertTrue(w)

    def test_validate_missing_fields_get_defaults(self):
        a, w = B.validate_action({})
        self.assertEqual(a["aktion"], "warten")
        self.assertEqual(a["richtung_grad"], 0)
        self.assertEqual(a["dauer_s"], 1.0)
        self.assertIsNone(a["ziel"])
        self.assertEqual(a["notiz"], "")
        self.assertEqual(a["denken"], "")
        self.assertTrue(w)

    def test_validate_truncates_notiz(self):
        a, _ = B.validate_action({"aktion": "warten", "notiz": "x" * 400, "denken": "y" * 900, "sagen": "z" * 900})
        self.assertEqual(len(a["notiz"]), 300)
        self.assertLessEqual(len(a["denken"]), 600)
        self.assertLessEqual(len(a["sagen"]), 300)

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
        a, _ = B.validate_action({"aktion": "warten", "merk": "x" * 400})
        self.assertEqual(len(a["merk"]), 200)
        a, _ = B.validate_action({"aktion": "warten", "merk": "Der Baum ist schön."})
        self.assertEqual(a["merk"], "Der Baum ist schön.")

    def test_validate_non_dict_raises(self):
        with self.assertRaises(ValueError):
            B.validate_action("nur text")

    def test_validate_ziel_ignored_for_non_target_actions(self):
        a, _ = B.validate_action({"aktion": "gehen", "ziel": "table"})
        self.assertIsNone(a["ziel"])


class SchemaTests(unittest.TestCase):
    def test_schema_lists_all_actions(self):
        enum = B.ACTION_SCHEMA["properties"]["aktion"]["enum"]
        self.assertEqual(set(enum), set(B.ALLOWED_ACTIONS))
        self.assertEqual(len(enum), 5)
        for k in ("denken", "sagen", "aktion", "richtung_grad", "dauer_s", "ziel", "motiv", "plan", "notiz", "merk"):
            self.assertIn(k, B.ACTION_SCHEMA["required"])
        self.assertEqual(B.ACTION_SCHEMA["properties"]["merk"]["type"], "string")

    def test_life_prompt_mentions_role_objects_chat(self):
        for name in W.OBJECT_NAMES:
            self.assertIn(name, B.LIFE_SYSTEM_PROMPT)
        for word in ("JSON", "Notizbuch", "Beobachter", "Langeweile", "merk", "keine Aufgaben"):
            pass
        self.assertIn("JSON", B.LIFE_SYSTEM_PROMPT)
        self.assertIn("Notizbuch", B.LIFE_SYSTEM_PROMPT)
        self.assertIn("Beobachter", B.LIFE_SYSTEM_PROMPT)
        self.assertIn("Langeweile", B.LIFE_SYSTEM_PROMPT)
        self.assertIn("merk", B.LIFE_SYSTEM_PROMPT)
        self.assertNotIn("Arbeite an der Aufgabe", B.LIFE_SYSTEM_PROMPT)

    def test_reflection_schema_keys(self):
        for k in ("zusammenfassung", "mag_neu", "mag_nicht_neu", "eigenschaft", "interessen", "vorhaben", "selbstbild"):
            self.assertIn(k, B.REFLECTION_SCHEMA["required"])
        self.assertIn("mag", B.REFLECTION_PROMPT)
        self.assertIn("JSON", B.REFLECTION_PROMPT)

if __name__ == "__main__":
    unittest.main(verbosity=2)
