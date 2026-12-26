"""Tests für v5/v6 „Pino-Prinzip": Bedürfnisse, Angebot (ohne Objektnamen), Autopilot, Fähigkeiten,
Herzschlag, Repetitions-Wächter, plan-Strings — ohne Objektlisten/Bälle/hardcodierte Hobbys."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent import brain as B      # noqa: E402
from agent import mind as M       # noqa: E402
from agent import observe as O    # noqa: E402
from agent import pino as PN      # noqa: E402
from agent import act as A        # noqa: E402
from agent import worlddata as W  # noqa: E402


class NeedsTests(unittest.TestCase):
    def test_start_and_clamp(self):
        n = PN.Needs()
        self.assertEqual(set(n.v.keys()), set(PN.NEEDS))
        self.assertEqual(PN.NEEDS, ("muedigkeit", "neugier", "gesellschaft", "ruhe"))
        for v in n.v.values():
            self.assertTrue(0.0 <= v <= 1.0)
        n.step(10000.0)
        for v in n.v.values():
            self.assertTrue(0.0 <= v <= 1.0)
        self.assertEqual(PN.Needs.from_dict({"muedigkeit": 0.2}).v["muedigkeit"], 0.2)

    def test_rest_lowers_energy_pressure_walking_raises(self):
        a = PN.Needs({"muedigkeit": 0.5, "ruhe": 0.5, "neugier": 0, "gesellschaft": 0})
        b = PN.Needs({"muedigkeit": 0.5, "ruhe": 0.5, "neugier": 0, "gesellschaft": 0})
        a.step(10.0, akt="warten")
        b.step(10.0, akt="gehen")
        self.assertLess(a.v["muedigkeit"], b.v["muedigkeit"])
        self.assertLess(a.v["ruhe"], b.v["ruhe"])

    def test_events_reduce_pressure(self):
        n = PN.Needs({"neugier": 0.5, "gesellschaft": 0.5, "muedigkeit": 0, "ruhe": 0})
        n.step(0.0, new_cell=True, new_objects=2, chat=1)
        self.assertLess(n.v["neugier"], 0.5)
        self.assertLess(n.v["gesellschaft"], 0.5)

    def test_strongest_and_text(self):
        n = PN.Needs({"gesellschaft": 0.9, "muedigkeit": 0.1, "neugier": 0.1, "ruhe": 0.1})
        k, v = n.strongest()
        self.assertEqual(k, "gesellschaft")
        self.assertAlmostEqual(v, 0.9)
        t = PN.needs_text(n)
        self.assertIn("Bedürfnisse: ", t)
        self.assertIn("Gesellschaft 0.90", t)
        self.assertIn("stärkster Drang: Gesellschaft", t)

    def test_needs_signal_line_only_strong_and_neutral(self):
        n = PN.Needs({"muedigkeit": .25, "neugier": .55, "gesellschaft": .40, "ruhe": .35})
        self.assertEqual(PN.needs_signal_line(n), "")            # nichts stark → keine Zeile
        n = PN.Needs({"muedigkeit": .95, "neugier": .71, "gesellschaft": .40, "ruhe": .35})
        t = PN.needs_signal_line(n)
        self.assertEqual(t, "Körperzustand: Müdigkeit 0.95 · Neugier 0.71")
        for gone in ("Drang", "Angebot", "Bedürfnisse", "folge", "soll"):
            self.assertNotIn(gone, t)

    def test_offers_have_no_object_names(self):
        n = PN.Needs({"gesellschaft": 0.9, "muedigkeit": 0.1, "neugier": 0.1, "ruhe": 0.1})
        o = PN.offers(n)
        self.assertTrue(any("sagen" in x for x in o), o)
        n2 = PN.Needs({"muedigkeit": 0.9, "neugier": 0.1, "gesellschaft": 0.1, "ruhe": 0.1})
        self.assertTrue(any("ausruhen" in x for x in PN.offers(n2)))
        self.assertFalse(any("malen" in x for x in PN.offers(n2)))
        n3 = PN.Needs({"neugier": 0.9, "muedigkeit": 0.1, "gesellschaft": 0.1, "ruhe": 0.1})
        self.assertTrue(any("geh weiter" in x for x in PN.offers(n3)))
        self.assertTrue(PN.offers_line(n).startswith("Angebot: "))
        for line in PN.offers(n3) + PN.offers(n):
            for gone in ("huette", "haus", "baum", "wiese", "ufer", "dach", "ball"):
                self.assertNotIn(gone, line)


class AutopilotTests(unittest.TestCase):
    def test_rule(self):
        ok = PN.autopilot_ok
        self.assertTrue(ok("warten", 0, False, False, 10.0))
        self.assertFalse(ok("warten", 0, False, True, 10.0))       # Chat offen
        self.assertFalse(ok("warten", 2, False, False, 10.0))      # neue Objekte
        self.assertFalse(ok("warten", 0, True, False, 10.0))       # neue Zelle
        self.assertFalse(ok("warten", 0, False, False, 70.0))      # Langeweile
        self.assertFalse(ok("gehen", 0, False, False, 10.0))       # läuft noch
        self.assertFalse(ok("warten", 0, False, False, 10.0, still=25))

    def test_practice_and_text(self):
        s = PN.practice({}, new_cell=False)
        self.assertEqual(s, {})
        s = PN.practice(s, new_cell=True, chat=True)
        self.assertIn("erkunden", s)
        self.assertIn("reden", s)
        self.assertNotIn("navigation", s)
        self.assertIn("Fähigkeiten: ", PN.skills_line(s))
        self.assertEqual(PN.skills_line({}), "")


class AdaptExploreTests(unittest.TestCase):
    def test_heartbeat_factor(self):
        self.assertEqual(PN.heartbeat_factor(PN.Needs({"muedigkeit": 0.2, "neugier": 0.3})), 1.0)
        self.assertEqual(PN.heartbeat_factor(PN.Needs({"muedigkeit": 0.8, "neugier": 0.3})), 1.5)
        self.assertEqual(PN.heartbeat_factor(PN.Needs({"muedigkeit": 0.2, "neugier": 0.9})), 0.7)

    def test_rut_score(self):
        self.assertFalse(PN.rut_score([("gehen", 0)], [(0, 0), (0, 1)])["rut"])
        r = PN.rut_score([("drehen", 90), ("drehen", 90), ("drehen", 90), ("drehen", 90)], [(0, 0)])
        self.assertTrue(r["rut"])
        self.assertIn("Kreis", r["text"])
        r = PN.rut_score([("gehen", 0), ("gehen", 0), ("gehen", 0), ("gehen", 0)], [(0, 0), (0, 1), (0, 2)])
        self.assertTrue(r["rut"])
        r = PN.rut_score([("gehen", 0), ("drehen", 90), ("gehen", 90)],
                         [(0, 0), (0.1, 0), (0.2, 0.1), (0.1, 0.1), (0.2, 0.0), (0.1, 0.2)])
        self.assertTrue(r["rut"])
        self.assertIn("nicht von der Stelle", r["text"])


class SchemaTests(unittest.TestCase):
    def test_aktionen_ohne_hobby_im_schema_und_prompt(self):
        self.assertEqual(set(B.ALLOWED_ACTIONS), {"gehen", "drehen", "warten", "zu_beobachter"})
        self.assertEqual(len(B.ACTION_SCHEMA["properties"]["aktion"]["enum"]), 4)
        for k in ("motiv", "plan"):
            self.assertIn(k, B.ACTION_SCHEMA["properties"])
            self.assertIn(k, B.ACTION_SCHEMA["required"])
        for word in ("plan", "Bewohner", "Kamerabild"):
            self.assertIn(word, B.LIFE_SYSTEM_PROMPT)
        for gone in ("malen", "Bedürfnisse", "Angebot", "stärkster Drang", "Creek Village"):
            self.assertNotIn(gone, B.LIFE_SYSTEM_PROMPT)
        self.assertIn("zu_beobachter", B.LIFE_SYSTEM_PROMPT)

    def test_validate_plan(self):
        a, w = B.validate_action({"aktion": "warten", "dauer_s": 1.5,
                                  "plan": [{"aktion": "drehen", "richtung_grad": 90, "dauer_s": 0.5, "motiv": ""},
                                           {"aktion": "gehen", "dauer_s": 1.0},
                                           {"aktion": "warten", "dauer_s": 1.0}]})
        self.assertEqual(a["aktion"], "warten")
        self.assertEqual(len(a["plan"]), 2)
        self.assertEqual(a["plan"][0]["aktion"], "drehen")
        self.assertEqual(a["plan"][0]["richtung_grad"], 90)
        self.assertEqual(a["plan"][1]["aktion"], "gehen")
        self.assertEqual(w, [])
        bad, _ = B.validate_action({"aktion": "warten", "plan": ["malen Katze", "warten 3"]})
        self.assertEqual(len(bad["plan"]), 1)             # malen gibt es nicht mehr → übersprungen
        self.assertEqual(bad["plan"][0]["aktion"], "warten")

    def test_validate_plan_als_texte(self):
        a, w = B.validate_action({"aktion": "warten", "plan": [
            "drehen 90 0.6", "malen Katze"]})
        self.assertEqual(len(a["plan"]), 1)
        self.assertEqual(a["plan"][0]["aktion"], "drehen")
        self.assertEqual(a["plan"][0]["richtung_grad"], 90)
        self.assertEqual(a["plan"][0]["dauer_s"], 0.6)
        self.assertTrue(any("übersprungen" in x for x in w))   # "malen" ist weg
        a2, _ = B.validate_action({"aktion": "warten", "plan": ["gehen 0 2", "warten 3"]})
        self.assertEqual(a2["plan"][0]["aktion"], "gehen")
        self.assertEqual(a2["plan"][0]["dauer_s"], 2.0)
        self.assertEqual(a2["plan"][1]["dauer_s"], 3.0)
        self.assertEqual(B.ACTION_SCHEMA["properties"]["plan"]["items"]["type"], "string")

    def test_validate_plan_fehler(self):
        a, w = B.validate_action({"aktion": "warten",
                                  "plan": [{"aktion": "fliegen"}, {"aktion": "gehe_nach", "ziel": "huette"}]})
        self.assertEqual(a["plan"], [])
        self.assertTrue(any("übersprungen" in x for x in w))
        a2, _ = B.validate_action({"aktion": "warten", "plan": "kaputt"})
        self.assertEqual(a2["plan"], [])
        self.assertEqual(a2["motiv"], "")


class MindPersistenceTests(unittest.TestCase):
    def test_needs_skills(self):
        with tempfile.TemporaryDirectory() as d:
            m = M.MindStore(d)
            self.assertEqual(m.needs_data(), {})
            m.save_needs({"muedigkeit": 0.4, "neugier": 0.5, "gesellschaft": 0.5, "ruhe": 0.5})
            m.save_skills({"reden": 0.1})
            again = M.MindStore(d)
            self.assertEqual(again.needs_data()["muedigkeit"], 0.4)
            self.assertEqual(again.skills_data()["reden"], 0.1)
            self.assertNotIn("kunst", again.self_data)


class StateTextTests(unittest.TestCase):
    def test_pino_zeilen_im_zustand(self):
        w = W.World()
        s = A.CharState()
        n = PN.Needs({"gesellschaft": 0.8, "muedigkeit": 0.2, "neugier": 0.2, "ruhe": 0.2})
        txt = O.build_life_state_text(s, w, 1, ["Selbstbild: x"], "Langeweile: 20/100 — es ist angenehm.",
                                      [], [], {"message": "noch keine"}, [], "",
                                      needs_line=PN.needs_text(n), offers_line=PN.offers_line(n, w),
                                      skills_line=PN.skills_line({"reden": 0.2}),
                                      delta_line="(Kontext unverändert.)")
        self.assertIn("Bedürfnisse: ", txt)
        self.assertIn("stärkster Drang: Gesellschaft", txt)
        self.assertIn("Angebot: ", txt)
        self.assertNotIn("malen", txt)
        self.assertIn("Fähigkeiten: reden 0.20", txt)
        self.assertIn("(Kontext unverändert.)", txt)
        self.assertLess(txt.index("Langeweile:"), txt.index("Bedürfnisse:"))
        self.assertLess(txt.index("Bedürfnisse:"), txt.index("Angebot:"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
