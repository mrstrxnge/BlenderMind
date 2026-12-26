"""Tests für Aktionen ohne Zielobjekte/Hobbys: gehen/drehen/warten + Validierung (kein gehe_nach)."""
import os
import sys
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent import act as A        # noqa: E402
from agent import brain as B      # noqa: E402
from agent import livecore as LC  # noqa: E402
from agent import worlddata as W  # noqa: E402


class ActionSetTests(unittest.TestCase):
    def test_allowed_actions(self):
        self.assertEqual(set(B.ALLOWED_ACTIONS), {"gehen", "drehen", "warten", "zu_beobachter"})
        self.assertNotIn("gehe_nach", B.ALLOWED_ACTIONS)
        enum = B.ACTION_SCHEMA["properties"]["aktion"]["enum"]
        self.assertEqual(set(enum), set(B.ALLOWED_ACTIONS))

    def test_gehe_nach_is_rejected(self):
        a, w = B.validate_action({"aktion": "gehe_nach", "ziel": "huette"})
        self.assertEqual(a["aktion"], "warten")
        self.assertTrue(any("unbekannte Aktion" in x for x in w))
        self.assertNotIn("ziel", a)                     # keine Ziel-Felder mehr in der Aktion

    def test_no_ziel_in_schema(self):
        self.assertNotIn("ziel", B.ACTION_SCHEMA["properties"])
        self.assertNotIn("ziel", B.ACTION_SCHEMA["required"])
        self.assertNotIn("ziel", B.MOVE_SCHEMA["properties"])
        for k in ("denken", "sagen", "aktion", "richtung_grad", "dauer_s", "motiv", "plan", "notiz", "merk"):
            self.assertIn(k, B.ACTION_SCHEMA["required"])

    def test_prompt_has_no_object_targets(self):
        p = B.LIFE_SYSTEM_PROMPT
        for gone in ("gehe_nach", "huette", "brunnen", "red_ball", "blue_ball", "ziel:"):
            self.assertNotIn(gone, p)
        for must in ("gehen", "drehen", "warten", "zu_beobachter", "plan", "Kamerabild", "keine Objektliste"):
            self.assertIn(must, p)
        for gone in ("malen", "Bedürfnisse", "Angebot", "stärkster Drang", "Creek Village", "Langeweile"):
            self.assertNotIn(gone, p)

    def test_malen_is_rejected(self):
        a, w = B.validate_action({"aktion": "malen", "motiv": "Katze", "dauer_s": 1.5})
        self.assertEqual(a["aktion"], "warten")
        self.assertTrue(any("unbekannte Aktion" in x for x in w))

    def test_drehen_beliebiger_winkel_360(self):
        for grad in (37, -113, 152, -180, 180, 1):
            a, w = B.validate_action({"aktion": "drehen", "richtung_grad": grad})
            self.assertEqual(a["aktion"], "drehen")
            self.assertEqual(a["richtung_grad"], grad)
            self.assertEqual(w, [])
        a, w = B.validate_action({"aktion": "warten", "plan": ["drehen 137 0.5"]})
        self.assertEqual(a["plan"][0]["richtung_grad"], 137)
        self.assertEqual(w, [])

    def test_plan_strings(self):
        a, w = B.validate_action({"aktion": "warten", "plan": ["gehen 0 2", "drehen 90 0.5", "warten 3"]})
        self.assertEqual(len(a["plan"]), 2)             # max 2 Folgezüge
        self.assertEqual(a["plan"][0]["aktion"], "gehen")
        self.assertEqual(a["plan"][0]["dauer_s"], 2.0)
        self.assertEqual(a["plan"][0]["richtung_grad"], 0)
        self.assertEqual(a["plan"][1]["aktion"], "drehen")
        self.assertEqual(a["plan"][1]["richtung_grad"], 90)
        self.assertEqual(a["plan"][1]["dauer_s"], 0.5)
        self.assertEqual(w, [])
        abad, wbad = B.validate_action({"aktion": "warten", "plan": ["quatsch", "drehen 90 0.5"]})
        self.assertEqual(len(abad["plan"]), 1)
        self.assertTrue(any("übersprungen" in x for x in wbad))
        a2, w2 = B.validate_action({"aktion": "warten", "plan": ["malen Katze", "warten 3"]})
        self.assertEqual(len(a2["plan"]), 1)             # malen gibt es nicht mehr
        self.assertTrue(any("übersprungen" in x for x in w2))
        self.assertEqual(a2["plan"][0]["aktion"], "warten")
        self.assertEqual(a2["plan"][0]["dauer_s"], 3.0)

    def test_plan_dict_items_still_work(self):
        a, _ = B.validate_action({"aktion": "warten",
                                  "plan": [{"aktion": "drehen", "richtung_grad": 0, "dauer_s": 0.5, "motiv": ""}]})
        self.assertEqual(a["plan"][0]["richtung_grad"], 180)   # drehen 0 → 180
        a2, _ = B.validate_action({"aktion": "warten", "plan": [{"aktion": "fliegen"}]})
        self.assertEqual(a2["plan"], [])

    def test_playback_gehen(self):
        w = W.World()
        s = A.CharState()
        pb = LC.Playback(s, w)
        r = pb.start({"aktion": "gehen", "richtung_grad": 0, "dauer_s": 2.0}, 100.0)
        self.assertIn("gehen", r["message"])
        self.assertTrue(pb.busy)
        self.assertGreater(pb.duration, 1.0)
        mid = pb.display(100.0 + pb.duration * 0.5)
        self.assertGreater(abs(mid[1] - W.SPAWN[1]) + abs(mid[0] - W.SPAWN[0]), 0.0)
        end = pb.display(100.0 + pb.duration + 1.0)
        self.assertAlmostEqual(end[0], s.x, places=3)
        self.assertAlmostEqual(end[1], s.y, places=3)
        self.assertTrue(pb.done(100.0 + pb.duration + 0.1))


if __name__ == "__main__":
    unittest.main(verbosity=2)
