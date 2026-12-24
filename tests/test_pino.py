"""Tests für v5/v6 „Pino-Prinzip": Bedürfnisse, Angebot (ohne Objektnamen), Autopilot, Fähigkeiten,
Herzschlag, Repetitions-Wächter, Malen, plan-Strings — ohne Objektlisten/Bälle."""
import os
import sys
import tempfile
import unittest

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if ROOT not in sys.path:
    sys.path.insert(0, ROOT)

from agent import art as ART      # noqa: E402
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
        self.assertEqual(PN.NEEDS, ("muedigkeit", "neugier", "gesellschaft", "ausdruck", "ruhe"))
        for v in n.v.values():
            self.assertTrue(0.0 <= v <= 1.0)
        n.step(10000.0)
        for v in n.v.values():
            self.assertTrue(0.0 <= v <= 1.0)
        self.assertEqual(PN.Needs.from_dict({"muedigkeit": 0.2}).v["muedigkeit"], 0.2)

    def test_rest_lowers_energy_pressure_walking_raises(self):
        a = PN.Needs({"muedigkeit": 0.5, "ruhe": 0.5, "neugier": 0, "gesellschaft": 0, "ausdruck": 0})
        b = PN.Needs({"muedigkeit": 0.5, "ruhe": 0.5, "neugier": 0, "gesellschaft": 0, "ausdruck": 0})
        a.step(10.0, akt="warten")
        b.step(10.0, akt="gehen")
        self.assertLess(a.v["muedigkeit"], b.v["muedigkeit"])
        self.assertLess(a.v["ruhe"], b.v["ruhe"])

    def test_events_reduce_pressure(self):
        n = PN.Needs({"neugier": 0.5, "gesellschaft": 0.5, "ausdruck": 0.5, "muedigkeit": 0, "ruhe": 0})
        n.step(0.0, new_cell=True, new_objects=2, chat=1, malen=True)
        self.assertLess(n.v["neugier"], 0.5)
        self.assertLess(n.v["gesellschaft"], 0.5)
        self.assertLess(n.v["ausdruck"], 0.5)

    def test_strongest_and_text(self):
        n = PN.Needs({"ausdruck": 0.9, "muedigkeit": 0.1, "neugier": 0.1, "gesellschaft": 0.1, "ruhe": 0.1})
        k, v = n.strongest()
        self.assertEqual(k, "ausdruck")
        self.assertAlmostEqual(v, 0.9)
        t = PN.needs_text(n)
        self.assertIn("Bedürfnisse: ", t)
        self.assertIn("Ausdruck 0.90", t)
        self.assertIn("stärkster Drang: Ausdruck", t)

    def test_offers_have_no_object_names(self):
        n = PN.Needs({"ausdruck": 0.9, "muedigkeit": 0.1, "neugier": 0.1, "gesellschaft": 0.1, "ruhe": 0.1})
        o = PN.offers(n)
        self.assertTrue(any("malen" in x for x in o), o)
        n2 = PN.Needs({"muedigkeit": 0.9, "neugier": 0.1, "gesellschaft": 0.1, "ausdruck": 0.1, "ruhe": 0.1})
        self.assertTrue(any("ausruhen" in x for x in PN.offers(n2)))
        self.assertFalse(any("malen" in x for x in PN.offers(n2)))
        n3 = PN.Needs({"neugier": 0.9, "muedigkeit": 0.1, "gesellschaft": 0.1, "ausdruck": 0.1, "ruhe": 0.1})
        self.assertTrue(any("geh weiter" in x for x in PN.offers(n3)))
        self.assertTrue(PN.offers_line(n).startswith("Angebot: "))
        for line in PN.offers(n3) + PN.offers(n):
            for gone in ("huette", "haus", "baum", "wiese", "ufer", "dach", "ball"):
                self.assertNotIn(gone, line)


class AutopilotTests(unittest.TestCase):
    def test_rule(self):
        ok = PN.autopilot_ok
        self.assertTrue(ok("warten", 0, False, False, 10.0))
        self.assertTrue(ok("malen", 0, False, False, 10.0))
        self.assertFalse(ok("warten", 0, False, True, 10.0))       # Chat offen
        self.assertFalse(ok("warten", 2, False, False, 10.0))      # neue Objekte
        self.assertFalse(ok("warten", 0, True, False, 10.0))       # neue Zelle
        self.assertFalse(ok("warten", 0, False, False, 70.0))      # Langeweile
        self.assertFalse(ok("gehen", 0, False, False, 10.0))       # läuft noch
        self.assertFalse(ok("warten", 0, False, False, 10.0, still=25))

    def test_practice_and_text(self):
        s = PN.practice({}, akt="malen")
        self.assertAlmostEqual(s["malen"], 0.05)
        s = PN.practice(s, akt="malen")
        self.assertAlmostEqual(s["malen"], 0.10)
        s = PN.practice(s, new_cell=True, chat=True)
        self.assertIn("erkunden", s)
        self.assertIn("reden", s)
        self.assertNotIn("navigation", s)
        self.assertEqual(PN.practice({"malen": 0.99}, akt="malen")["malen"], 1.0)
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
    def test_malen_im_schema_und_prompt(self):
        self.assertIn("malen", B.ALLOWED_ACTIONS)
        self.assertEqual(len(B.ACTION_SCHEMA["properties"]["aktion"]["enum"]), 4)
        for k in ("motiv", "plan"):
            self.assertIn(k, B.ACTION_SCHEMA["properties"])
            self.assertIn(k, B.ACTION_SCHEMA["required"])
        for word in ("malen", "plan", "Bedürfnisse", "Bewohner", "Kamerabild", "Creek Village"):
            self.assertIn(word, B.LIFE_SYSTEM_PROMPT)

    def test_validate_malen_und_plan(self):
        a, w = B.validate_action({"aktion": "malen", "motiv": "Katze", "dauer_s": 1.5,
                                  "plan": [{"aktion": "drehen", "richtung_grad": 90, "dauer_s": 0.5, "motiv": ""},
                                           {"aktion": "gehen", "dauer_s": 1.0},
                                           {"aktion": "warten", "dauer_s": 1.0}]})
        self.assertEqual(a["aktion"], "malen")
        self.assertEqual(a["motiv"], "Katze")
        self.assertEqual(len(a["plan"]), 2)
        self.assertEqual(a["plan"][0]["aktion"], "drehen")
        self.assertEqual(a["plan"][0]["richtung_grad"], 90)
        self.assertEqual(a["plan"][1]["aktion"], "gehen")
        self.assertEqual(w, [])

    def test_validate_plan_als_texte(self):
        a, w = B.validate_action({"aktion": "warten", "plan": [
            "drehen 90 0.6", "malen Katze", "quatsch", "warten 3"]})
        self.assertEqual(len(a["plan"]), 2)
        self.assertEqual(a["plan"][0]["aktion"], "drehen")
        self.assertEqual(a["plan"][0]["richtung_grad"], 90)
        self.assertEqual(a["plan"][0]["dauer_s"], 0.6)
        self.assertEqual(a["plan"][1]["aktion"], "malen")
        self.assertEqual(a["plan"][1]["motiv"], "Katze")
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


class ArtTests(unittest.TestCase):
    def test_paint_schreibt_png(self):
        with tempfile.TemporaryDirectory() as d:
            p1 = os.path.join(d, "a.png")
            p2 = os.path.join(d, "b.png")
            ART.paint(p1, motiv="Katze", seed=7)
            ART.paint(p2, motiv="Katze", seed=7)
            b1 = open(p1, "rb").read()
            self.assertTrue(b1.startswith(b"\x89PNG\r\n\x1a\n"))
            self.assertGreater(len(b1), 500)
            self.assertEqual(b1, open(p2, "rb").read())
            p3 = os.path.join(d, "c.png")
            ART.paint(p3, motiv="Wald", seed=7)
            self.assertNotEqual(b1, open(p3, "rb").read())


class MindPersistenceTests(unittest.TestCase):
    def test_needs_skills_kunst(self):
        with tempfile.TemporaryDirectory() as d:
            m = M.MindStore(d)
            self.assertEqual(m.needs_data(), {})
            m.save_needs({"muedigkeit": 0.4, "neugier": 0.5, "gesellschaft": 0.5, "ausdruck": 0.5, "ruhe": 0.5})
            m.save_skills({"malen": 0.1})
            m.add_artwork(3, "Katze", "tick_00003_katze.png")
            self.assertEqual(m.self_data["kunst"], 1)
            again = M.MindStore(d)
            self.assertEqual(again.needs_data()["muedigkeit"], 0.4)
            self.assertEqual(again.skills_data()["malen"], 0.1)
            self.assertEqual(again.self_data["kunst"], 1)
            self.assertIn("Katze", again.self_data["kunst_zuletzt"])


class StateTextTests(unittest.TestCase):
    def test_pino_zeilen_im_zustand(self):
        w = W.World()
        s = A.CharState()
        n = PN.Needs({"ausdruck": 0.8, "muedigkeit": 0.2, "neugier": 0.2, "gesellschaft": 0.2, "ruhe": 0.2})
        txt = O.build_life_state_text(s, w, 1, ["Selbstbild: x"], "Langeweile: 20/100 — es ist angenehm.",
                                      [], [], {"message": "noch keine"}, [], "",
                                      needs_line=PN.needs_text(n), offers_line=PN.offers_line(n, w),
                                      skills_line=PN.skills_line({"malen": 0.2}),
                                      delta_line="(Kontext unverändert.)")
        self.assertIn("Bedürfnisse: ", txt)
        self.assertIn("stärkster Drang: Ausdruck", txt)
        self.assertIn("Angebot: ", txt)
        self.assertIn("malen", txt.split("Angebot: ")[1])
        self.assertIn("Fähigkeiten: malen 0.20", txt)
        self.assertIn("(Kontext unverändert.)", txt)
        self.assertLess(txt.index("Langeweile:"), txt.index("Bedürfnisse:"))
        self.assertLess(txt.index("Bedürfnisse:"), txt.index("Angebot:"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
