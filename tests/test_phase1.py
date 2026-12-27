"""Phase 1 (Cognitive Homeostasis): Herkunft, Ähnlichkeit, Loop-Monitor, Kontext-Audit, Policy, Run-Summary.

Alles pur/deterministisch, keine LLM-Aufrufe, kein bpy.
"""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent import cognitionreport as CR          # noqa: E402
from agent import contextaudit as CA             # noqa: E402
from agent import livecore as LC                 # noqa: E402
from agent import loopmonitor as LM              # noqa: E402
from agent import mind as M                      # noqa: E402
from agent import policy as POL                  # noqa: E402
from agent import provenance as PV               # noqa: E402
from agent import runsummary as RS               # noqa: E402
from agent import similarity as SIM              # noqa: E402


class SimilarityTests(unittest.TestCase):
    def test_fold_and_tokens(self):
        self.assertEqual(SIM.fold("Die Windmühle!  "), "die windmuehle")
        self.assertEqual(SIM.content_tokens("Ich mag die Windmühle."), ["windmuehle"])
        self.assertIn("windmuehle", SIM.content_tokens("Die Windmühle ist alt."))

    def test_jaccard_and_trigram(self):
        a = "Die Windmühle ist mein neues Hauptinteresse — sie ist interessanter als die Kuh."
        b = "Die Windmühle ist mein neues Hauptinteresse. Sie ist interessanter als die Kuh."
        self.assertEqual(SIM.jaccard(a, a), 1.0)
        self.assertGreater(SIM.jaccard(a, b), 0.9)
        self.assertGreater(SIM.trigram_cosine(a, b), 0.9)
        self.assertEqual(SIM.jaccard("Die Kuh ist groß.", "Der Bach ist kalt."), 0.0)

    def test_compare_claims_true_positive(self):
        r = SIM.compare_claims("Die Windmühle ist ein Geheimnis.", "Die Windmühle ist ein Geheimnis!")
        self.assertTrue(r["similar"])
        self.assertFalse(r["meaning_conflict"])
        self.assertTrue(r["same_claim"])
        r2 = SIM.compare_claims(
            "Die Windmühle ist mein neues Hauptinteresse — sie ist interessanter als die Kuh.",
            "Die Windmühle ist mein neues Hauptinteresse. Sie ist interessanter als die Kuh.")
        self.assertTrue(r2["same_claim"])

    def test_compare_claims_negation(self):
        r = SIM.compare_claims("Ich mag die Windmühle.", "Ich mag die Windmühle nicht.")
        self.assertFalse(r["same_claim"])
        self.assertIn("negation", r["reasons"])

    def test_compare_claims_intent_vs_experience(self):
        r = SIM.compare_claims("Ich habe die Windmühle besucht.", "Ich möchte die Windmühle besuchen.")
        self.assertFalse(r["same_claim"])
        self.assertIn("intent_vs_experience", r["reasons"])

    def test_compare_claims_time_reference(self):
        r = SIM.compare_claims("Ich war früher müde.", "Ich bin gerade müde.")
        self.assertFalse(r["same_claim"])
        self.assertIn("time_reference", r["reasons"])

    def test_compare_claims_numbers(self):
        r = SIM.compare_claims("Die Windmühle ist 5 Meter hoch.", "Die Windmühle ist 7 Meter hoch.")
        self.assertTrue(r["similar"])
        self.assertFalse(r["same_claim"])
        self.assertIn("numbers", r["reasons"])

    def test_compare_claims_entities(self):
        r = SIM.compare_claims("Der Brunnen ist ein Geheimnis.", "Der Briefkasten ist ein Geheimnis.")
        self.assertFalse(r["same_claim"])
        self.assertIn("entities", r["reasons"])

    def test_compare_claims_entities_calibrated_side_noun_not_blocking(self):
        """Kalibrierung Phase 2B: gleichlautende Aussage mit anderer Schlussfloskel ist dieselbe Aussage."""
        a = ("Die Kuh mit ihren weißen Flecken ist charmant und schaut mir direkt in die Kamera. Ich werde sie nicht "
             "vergessen. Das Haus mit dem roten Dach ist seltsam, als wäre es auf mich gewartet. Die Windmühle ist "
             "ein Geheimnis und ein Teil dieser Geschichte.")
        b = ("Die Kuh mit ihren weißen Flecken ist charmant und schaut mir direkt in die Kamera. Ich werde sie nicht "
             "vergessen. Das Haus mit dem roten Dach ist seltsam, als wäre es auf mich gewartet. Die Windmühle ist "
             "ein Geheimnis und ein weiteres seltsames Detail.")
        r = SIM.compare_claims(a, b)
        self.assertTrue(r["same_claim"], r)
        # Satzanfangs-Füllwörter sind keine Entitäten
        self.assertNotIn("auch", SIM.entities("Auch das Haus ist schön."))
        self.assertIn("haus", SIM.entities("Auch das Haus ist schön."))

    def test_compare_claims_personal_development_is_not_duplicate(self):
        """Lukas' Beispiele: ähnliche Sätze mit Entwicklung dürfen NICHT als Duplikat gelten."""
        a = "Ich finde die Windmühle interessant."
        b = "Ich finde die Windmühle immer interessanter."
        c = "Ich möchte herausfinden, wie die Windmühle funktioniert."
        d = "Die Windmühle interessiert mich inzwischen weniger."
        for x, y in ((a, b), (a, c), (a, d), (b, d), (c, d)):
            r = SIM.compare_claims(x, y)
            self.assertFalse(r["same_claim"], (x, y, r))
        self.assertIn("intensity_or_change", SIM.compare_claims(a, b)["reasons"])
        self.assertIn("intensity_or_change", SIM.compare_claims(a, d)["reasons"])

    def test_compare_claims_uncertain_stays_false(self):
        r = SIM.compare_claims("Die Kuh steht auf der Wiese.", "Der Wind weht über das Feld.")
        self.assertFalse(r["same_claim"])
        self.assertFalse(r["similar"])

    def test_echo_and_prompt(self):
        a = "Sehr schön — der Bach und die alten Häuser gefallen mir."
        b = "sehr schön - der bach und die alten häuser gefallen mir."
        self.assertTrue(SIM.echo_similarity(a, b)["echo"])
        self.assertGreaterEqual(SIM.prompt_similarity("wie heißt du?", "wie heißt du"), 0.99)
        self.assertLess(SIM.prompt_similarity("wie heißt du?", "erzähl mir von der Windmühle"), 0.4)

    def test_opener(self):
        self.assertEqual(SIM.opener("Mein Name ist Lila. Ich bin müde."), "name lila muede")


class ProvenanceTests(unittest.TestCase):
    def test_mapping_new(self):
        self.assertEqual(PV.origin_for_new("erlebnis"), ("world", "confirmed"))
        self.assertEqual(PV.origin_for_new("exploration"), ("action_result", "confirmed"))
        self.assertEqual(PV.origin_for_new("erkenntnis"), ("hypothesis", "hypothesized"))
        self.assertEqual(PV.origin_for_new("reflexion"), ("reflection", "unconfirmed"))
        self.assertEqual(PV.origin_for_new("gespraech", "Beobachter: hi"), ("statement_other", "unconfirmed"))
        self.assertEqual(PV.origin_for_new("gespraech", "Ich: hallo"), ("statement_self", "unconfirmed"))
        self.assertEqual(PV.origin_for_new("konsolidiert"), ("summary", "unconfirmed"))

    def test_metadata_validation(self):
        meta = PV.metadata("hypothesis")
        self.assertEqual(meta["epistemic_status"], "hypothesized")
        self.assertEqual(meta["evidence_refs"], [])
        self.assertFalse(meta["legacy_inferred"])
        with self.assertRaises(ValueError):
            PV.metadata("erfunden")
        with self.assertRaises(ValueError):
            PV.metadata("world", "vielleicht")

    def test_ensure_metadata_legacy_and_idempotent(self):
        e = {"id": 1, "art": "erkenntnis", "text": "Die Windmühle ist ein Geheimnis."}
        self.assertTrue(PV.ensure_metadata(e))
        self.assertEqual(e["origin"], "hypothesis")
        self.assertEqual(e["epistemic_status"], "hypothesized")
        self.assertTrue(e["legacy_inferred"])
        self.assertEqual(e["evidence_refs"], [])
        self.assertFalse(PV.ensure_metadata(e))          # idempotent
        # Altbestand wird nie als bestätigt erfunden
        for art, origin in (("exploration", "action_result"), ("erlebnis", "world"), ("reflexion", "reflection"),
                            ("konsolidiert", "summary")):
            x = {"art": art, "text": "irgendwas"}
            PV.ensure_metadata(x)
            self.assertEqual(x["origin"], origin)
            self.assertEqual(x["epistemic_status"], "unconfirmed")
            self.assertTrue(x["legacy_inferred"])
        g = {"art": "gespraech", "text": "Ich: Hallo"}
        PV.ensure_metadata(g)
        self.assertEqual(g["origin"], "statement_self")
        self.assertEqual(g["epistemic_status"], "unconfirmed")
        self.assertFalse(PV.validate_metadata(e))

    def _legacy_mind(self):
        tmp = tempfile.mkdtemp(prefix="bm_mind_legacy_")
        mind_dir = os.path.join(tmp, "mind")
        os.makedirs(mind_dir)
        lines = [
            {"id": 1, "t": "2026-12-25T13:30:00", "tick": 1, "art": "erlebnis",
             "text": "Neue Ecke bei (x=1, y=2) entdeckt.", "ort": None, "wichtig": False},
            {"id": 2, "t": "2026-12-25T13:31:00", "tick": 2, "art": "erkenntnis",
             "text": "Die Windmühle verbirgt ein Geheimnis.", "ort": None, "wichtig": True},
            {"id": 3, "t": "2026-12-25T13:32:00", "tick": 3, "art": "gespraech",
             "text": "Beobachter: wie heißt du?", "ort": None, "wichtig": False},
            {"id": 4, "t": "2026-12-25T13:33:00", "tick": 4, "art": "gespraech",
             "text": "Ich: Mein Name ist Lila.", "ort": None, "wichtig": False},
        ]
        with open(os.path.join(mind_dir, "memory.jsonl"), "w", encoding="utf-8") as f:
            for e in lines:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        return tmp, mind_dir

    def test_mindstore_migration_idempotent_on_copy(self):
        tmp, mind_dir = self._legacy_mind()
        try:
            before = [json.loads(l) for l in Path(os.path.join(mind_dir, "memory.jsonl")).read_text(encoding="utf-8").splitlines()]
            store = M.MindStore(mind_dir)
            self.assertEqual(len(store.memory), 4)
            by_id = {e["id"]: e for e in store.memory}
            self.assertEqual(by_id[2]["origin"], "hypothesis")
            self.assertEqual(by_id[2]["epistemic_status"], "hypothesized")
            self.assertTrue(by_id[2]["legacy_inferred"])
            self.assertEqual(by_id[3]["origin"], "statement_other")
            self.assertEqual(by_id[4]["origin"], "statement_self")
            # Texte, art, id unverändert
            for old in before:
                new = by_id[old["id"]]
                self.assertEqual(new["text"], old["text"])
                self.assertEqual(new["art"], old["art"])
                self.assertEqual(new["tick"], old["tick"])
            raw1 = Path(os.path.join(mind_dir, "memory.jsonl")).read_text(encoding="utf-8")
            # Retrieval-Verhalten unverändert (gespraech-Einträge zählen nicht als recent)
            got = store.retrieve(["windmühle"], k=2)
            self.assertEqual([e["text"] for e in got],
                             ["Neue Ecke bei (x=1, y=2) entdeckt.", "Die Windmühle verbirgt ein Geheimnis."])
            # zweiter Load: keine Änderung, Bytes identisch
            M.MindStore(mind_dir)
            raw2 = Path(os.path.join(mind_dir, "memory.jsonl")).read_text(encoding="utf-8")
            self.assertEqual(raw1, raw2)
            # neue Einträge: legacy_inferred=False, Origin aus Pfad
            e = store.add_memory("erkenntnis", "Der Bach ist laut.", 10, wichtig=True)
            self.assertEqual(e["origin"], "hypothesis")
            self.assertEqual(e["epistemic_status"], "hypothesized")
            self.assertFalse(e["legacy_inferred"])
            e2 = store.add_memory("erkenntnis", "Etwas Bestätigtes.", 11, origin="world",
                                  epistemic_status="confirmed", evidence_refs=[{"kind": "cell_entered", "tick": 11}])
            self.assertEqual(e2["origin"], "world")
            self.assertEqual(e2["evidence_refs"], [{"kind": "cell_entered", "tick": 11}])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)

    def test_counts(self):
        c = PV.counts([{"art": "erkenntnis", "text": "x"}, {"art": "erlebnis", "text": "y", "origin": "world",
                                                              "epistemic_status": "confirmed", "legacy_inferred": False}])
        self.assertEqual(c["n"], 2)
        self.assertEqual(c["origins"].get("hypothesis"), 1)
        self.assertEqual(c["origins"].get("world"), 1)


class LoopMonitorTests(unittest.TestCase):
    def setUp(self):
        self.policy = POL.load_policy(preset="baseline")

    def test_cross_stream_sentence_is_diagnostic_only(self):
        sentence = "Sieben bunte Schiffe passieren leuchtende Hafenlichter."
        for bounded in (False, True):
            mon = LM.LoopMonitor(policy=self.policy, window_only=bounded)
            mon.on_chat(1, "Welche Farben?", sentence + " Meer und Himmel spiegeln sich im ruhigen Wasser.")
            rec = mon.on_free_speech(2, sentence)[0]
            self.assertEqual(rec["classification"], "echo_loop")
            self.assertTrue(rec["scores"]["sentence_echo"])
            self.assertTrue(mon.on_self_statement(3, sentence)[0]["is_loop"])
            other = LM.LoopMonitor(policy=self.policy)
            other.on_free_speech(1, sentence)
            self.assertFalse(other.on_chat(2, "Welche Farben?", sentence)[0]["is_loop"])
            self.assertFalse(LM._sentences("Sehr schön."))
            self.assertFalse(LM._sentences(sentence) & LM._sentences("Keine " + sentence))

    def test_live_windows_preserve_per_stream_results(self):
        full = LM.LoopMonitor(policy=self.policy)
        bounded = LM.LoopMonitor(policy=self.policy, window_only=True)
        for i in range(60):
            for method, args in (("on_chat", (i, f"Frage {i%3}", f"Antwort Nummer {i%7}")),
                                 ("on_free_speech", (i, f"Wasser am Steg {i%5}")),
                                 ("on_self_statement", (i, f"Eigener Eindruck {i%2}"))):
                if method == "on_chat" and i % 4:
                    continue
                self.assertEqual(getattr(full, method)(*args), getattr(bounded, method)(*args))
        self.assertLessEqual(len(bounded.answers), 3 * bounded.window)
        self.assertEqual(len(bounded.prompts), 2)
        self.assertEqual(bounded.stats, full.stats)

    def test_lila_self_statement_opening_loop(self):
        mon = LM.LoopMonitor(policy=self.policy)
        texts = [
            "Ich bin Lila, ein müder, aber neugieriger kleiner Bewohner. Die Windmühle wartet auf mich.",
            "Ich bin Lila, ein müder, aber neugieriger kleiner Bewohner. Der Bach glitzert im Licht.",
            "Ich bin Lila, ein müder, aber neugieriger kleiner Bewohner. Der Briefkasten ist gelb.",
        ]
        recs = [mon.on_self_statement(i + 1, t, source="merk") for i, t in enumerate(texts)]
        self.assertEqual(recs[0][0]["classification"], "normal")
        r3 = recs[2][0]
        self.assertTrue(r3["is_loop"])
        self.assertEqual(r3["classification"], "opening_loop")
        self.assertIn("opening_loop", r3["types"])
        self.assertEqual(mon.summary()["stats"]["opening_loop"], 1)

    def test_chat_opening_loop_requires_different_prompts(self):
        mon = LM.LoopMonitor(policy=self.policy)
        mon.on_chat(1, "wie geht es dir?", "Mein Name ist Lila. Ich bin müde, aber neugierig. Ich sehe den Bach.")
        mon.on_chat(2, "was macht die Kuh?", "Mein Name ist Lila. Ich bin müde, aber neugierig. Die Kuh steht am Zaun.")
        r = mon.on_chat(3, "wo ist die Windmühle?", "Mein Name ist Lila. Ich bin müde, aber neugierig. Dort hinten dreht sie sich.")
        self.assertEqual(r[0]["classification"], "opening_loop")
        self.assertIn("opening_loop", r[0]["types"])

    def test_legit_repeat_same_question(self):
        mon = LM.LoopMonitor(policy=self.policy)
        mon.on_chat(1, "wie heißt du?", "Ich heiße Lila und wohne in Creek Village.")
        r = mon.on_chat(2, "wie heißt du?", "Ich heiße Lila und wohne in Creek Village.")
        self.assertEqual(r[0]["classification"], "legit_repeat")
        self.assertFalse(r[0]["is_loop"])
        self.assertEqual(mon.summary()["stats"]["opening_loop"], 0)

    def test_echo_loop_different_prompt(self):
        mon = LM.LoopMonitor(policy=self.policy)
        a = "Die Windmühle ist groß und alt, und ich mag sie sehr."
        mon.on_chat(1, "erzähl mir etwas über die Windmühle", "Die Windmühle ist groß und alt, und ich mag sie sehr.")
        r = mon.on_chat(2, "wie war dein Tag heute?", a)
        self.assertEqual(r[0]["classification"], "echo_loop")
        self.assertTrue(r[0]["is_loop"])

    def test_theme_focus_is_not_a_loop(self):
        """Kalibrierung Phase 2B: anhaltendes Interesse an einem Thema ist noch kein Loop."""
        mon = LM.LoopMonitor(policy=self.policy)
        texts = [
            "Am Bach steht die Kuh und ein Geheimnis.",
            "Der alte Brunnen bleibt ein Geheimnis für mich.",
            "Hinter der Windmühle wartet ein Geheimnis auf mich.",
        ]
        recs = [mon.on_self_statement(i + 1, t) for i, t in enumerate(texts)]
        r = recs[2][0]
        self.assertIn("theme_focus", r["types"])
        self.assertNotIn("theme_fixation", r["types"])
        self.assertIn("geheimnis", r["theme_tokens"])
        self.assertEqual(r["classification"], "theme_focus")
        self.assertFalse(r["is_loop"])

    def test_theme_fixation_with_stylistic_repeat(self):
        """Themenfixierung = wiederkehrendes Thema UND stilistische Wiederholung (Opening/Echo)."""
        mon = LM.LoopMonitor(policy=self.policy)
        texts = [
            "Die Windmühle ist ein Geheimnis und ich bewundere sie.",
            "Die Windmühle ist ein Geheimnis und ich bewundere sie sehr.",
            "Die Windmühle ist ein Geheimnis und ich bewundere sie immer.",
        ]
        recs = [mon.on_self_statement(i + 1, t) for i, t in enumerate(texts)]
        r = recs[2][0]
        self.assertIn("theme_fixation", r["types"])
        self.assertIn("geheimnis", r["theme_tokens"])
        self.assertTrue(r["is_loop"])
        self.assertIn(r["classification"], ("echo_loop", "opening_loop"))

    def test_short_or_disabled(self):
        mon = LM.LoopMonitor(policy=self.policy)
        self.assertEqual(mon.on_chat(1, "hi", ""), [])
        self.assertEqual(mon.on_self_statement(2, "ok"), [])
        pol = POL.load_policy(preset="baseline")
        pol["loop_monitor"]["enabled"] = False
        mon2 = LM.LoopMonitor(policy=pol)
        self.assertEqual(mon2.on_chat(1, "a b c", "Mein Name ist Lila und ich bin müde."), [])

    def test_seed_from_chat_and_summarize(self):
        chat = [{"von": "beobachter", "text": "hallo"}, {"von": "wesen", "text": "Hallo! Ich sehe die alte Windmühle."}]
        mon = LM.LoopMonitor(policy=self.policy, seed_chat=chat)
        self.assertEqual(mon.stats["observed"], 0)
        r = mon.on_chat(5, "und was noch?", "Hallo! Ich sehe die alte Windmühle.")
        self.assertEqual(r[0]["classification"], "echo_loop")
        s = LM.summarize_records(mon.drain_records())
        self.assertEqual(s["counts"]["echo_loop"], 1)
        self.assertTrue(s["top_openers"])


class ContextAuditTests(unittest.TestCase):
    def test_est_and_strip(self):
        self.assertEqual(CA.est_tokens(400), 100.0)
        self.assertEqual(CA.strip_label("Erinnerung: [vor 3 Ticks] Die Windmühle ist alt."), "Die Windmühle ist alt.")
        self.assertEqual(CA.strip_label("Unverlierbar: Der Bach ist schön."), "Der Bach ist schön.")

    def test_build_audit_sections_duplicates_budget(self):
        sections = {
            "self": ["Selbstbild: Ich bin ein neugieriger kleiner Bewohner."],
            "handoff": ["Dein Stand (Handoff von Tick 100): Ich stehe am Bach."],
            "remarkable": ["Unverlierbar: Die Windmühle ist ein Geheimnis."],
            "memory": ["Erinnerung: [vor 3 Ticks] Die Windmühle ist ein Geheimnis."],
            "chat_history": ["Chatverlauf (zuletzt): Beobachter: hallo · Ich: Die Windmühle ist ein Geheimnis."],
            "chat_current": ["Beobachter sagt: „wie geht es dir?“"],
            "needs": ["Bedürfnisse: Müdigkeit 0.36 · Neugier 0.22"],
            "observer": [], "task": [], "episodes": [], "simulation": ["Simulation: Stimmung 0.50."],
            "delta": [], "hint": [], "notebook": [], "recent": ["Letzte Aktion: gewartet."],
        }
        total = sum(len(x) for ls in sections.values() for x in ls) + 120
        rec = CA.build_audit(7, sections, total_chars=total, budget_tokens_est=50, memory_ids=[4, 9],
                             remarkable_served=["Die Windmühle ist ein Geheimnis."])
        self.assertEqual(rec["tick"], 7)
        self.assertEqual(rec["token_estimate_method"], "chars/4 (Schätzung, kein Tokenizer)")
        self.assertTrue(rec["over_budget_est"])
        self.assertEqual(rec["total_chars"], total)
        self.assertEqual(rec["memory_ids_served"], [4, 9])
        self.assertGreaterEqual(rec["core_chars"], 120)
        self.assertGreater(rec["section_tokens_est"]["memory"], 0)
        self.assertGreaterEqual(rec["duplicate_count"], 1)
        pair = [d for d in rec["duplicates"] if {d["a"], d["b"]} == {"memory", "chat_history"}]
        self.assertTrue(pair)
        self.assertTrue(pair[0]["same_claim"])
        comp = CA.compact(rec)
        self.assertNotIn("duplicates", comp)
        self.assertEqual(comp["total_chars"], total)
        s = CA.summarize([rec, rec])
        self.assertEqual(s["n"], 2)
        self.assertEqual(s["ticks_with_duplicates"], 2)
        self.assertEqual(s["memory_served_top"][0]["id"], "4")
        self.assertEqual(s["memory_served_top"][0]["n"], 2)
        self.assertIn("memory", s["section_tokens_est"])


class PolicyTests(unittest.TestCase):
    def test_defaults_presets_merge_and_errors(self):
        p = POL.load_policy()
        self.assertEqual(p["preset"], "baseline")
        self.assertFalse(p["dedupe"]["enabled"])
        self.assertTrue(p["loop_monitor"]["enabled"])
        self.assertEqual(POL.get(p, "context_audit.budget_tokens_est"), 1400)
        h = POL.load_policy(preset="homeostasis")
        self.assertTrue(h["dedupe"]["enabled"])
        self.assertTrue(h["habituation"]["enabled"])
        self.assertFalse(h["active_intervention"]["enabled"])
        a = POL.load_policy(preset="active")
        self.assertTrue(a["active_intervention"]["enabled"])
        tmp = tempfile.mkdtemp(prefix="bm_pol_")
        try:
            fp = os.path.join(tmp, "policy.json")
            Path(fp).write_text(json.dumps({"context_audit": {"budget_tokens_est": 900}}), encoding="utf-8")
            q = POL.load_policy(path=fp, preset="dedupe")
            self.assertEqual(q["context_audit"]["budget_tokens_est"], 900)
            self.assertTrue(q["dedupe"]["enabled"])
            Path(fp).write_text(json.dumps({"gibtsnicht": 1}), encoding="utf-8")
            with self.assertRaises(ValueError):
                POL.load_policy(path=fp)
            with self.assertRaises(ValueError):
                POL.load_policy(preset="quatsch")
            snap = POL.write_snapshot(tmp, p)
            self.assertEqual(snap["sha256"], POL.snapshot(p)["sha256"])
            self.assertTrue(os.path.exists(os.path.join(tmp, "policy_snapshot.json")))
            self.assertNotEqual(POL.snapshot(p)["sha256"], POL.snapshot(h)["sha256"])
        finally:
            shutil.rmtree(tmp, ignore_errors=True)


class ChatGateLoggingTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm_gate_")
        self.mind = M.MindStore(os.path.join(self.tmp, "mind"))

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_events_cover_greeting_repeat_no_answer_and_publish(self):
        g = LC.ChatGate()
        g.receive(["hallo"], self.mind, tick=1)
        self.assertFalse(g.answer_with("", 2, self.mind))
        ev = g.drain_events()
        self.assertEqual(ev[-1]["kind"], "empty")
        self.assertEqual(ev[-1]["action"], "no_answer")
        self.assertTrue(g.pending)
        # Gruß ist eine vollwertige Antwort → published, kein Filter
        self.assertTrue(g.answer_with("Hallo!", 3, self.mind))
        ev = g.drain_events()
        self.assertEqual(ev[-1]["kind"], "greeting")
        self.assertEqual(ev[-1]["action"], "published")
        self.assertEqual(ev[-1]["original"], "Hallo!")
        self.assertEqual(ev[-1]["published"], "Hallo!")
        self.assertEqual(ev[-1]["retries"], 0)
        self.assertEqual(g.drain_events(), [])
        self.assertEqual([e for e in self.mind.memory if e["art"] == "gespraech"], [])
        self.assertEqual([c["text"] for c in self.mind.chat], ["hallo", "Hallo!"])

    def test_exact_repeat_is_published_and_classified(self):
        g = LC.ChatGate()
        g.receive(["frage 1"], self.mind, tick=1)
        a = "Die Brücke über den Bach ist aus Holz."
        self.assertTrue(g.answer_with(a, 2, self.mind))
        g.drain_events()
        g.receive(["frage 2"], self.mind, tick=3)
        self.assertTrue(g.answer_with(a, 4, self.mind))
        ev = g.drain_events()[-1]
        self.assertEqual(ev["action"], "published")
        self.assertEqual(ev["kind"], "exact_repeat")
        self.assertEqual(ev["published"], a)

    def test_silence_drops_pending_after_two_empty_ticks(self):
        g = LC.ChatGate()
        g.receive(["bist du da?"], self.mind, tick=1)
        self.assertFalse(g.answer_with("", 2, self.mind))
        self.assertTrue(g.pending)
        self.assertFalse(g.answer_with("", 3, self.mind))
        self.assertEqual(g.pending, [])
        self.assertFalse(g.force)
        self.assertEqual([e["action"] for e in g.drain_events()], ["no_answer", "no_answer"])


class RunSummaryAndReportTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm_summary_")
        self.run_dir = os.path.join(self.tmp, "run")
        os.makedirs(self.run_dir)
        self.mind_dir = os.path.join(self.tmp, "mind")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def _write(self, name, rows):
        with open(os.path.join(self.run_dir, name), "w", encoding="utf-8") as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False) + "\n")

    def test_non_object_metadata_and_independent_arrival_indicators(self):
        self._write("meta.json", [None])
        self._write("policy_snapshot.json", [["old"]])
        self._write("log.jsonl", [
            {"result": {"arrived": True, "collided": True}, "auto_result": "arrived"},
            {"result": {"arrived": True}, "quelle": "kommando"},
            {"result": {"arrived": "false"}}, {"result": None}])
        report = RS.write_run_summary(self.run_dir)
        self.assertIsNone(report["meta"]["model"])
        self.assertIsNone(report["policy"]["preset"])
        self.assertEqual(report["ticks"]["result_arrived"], 2)
        self.assertEqual(report["ticks"]["result_collided"], 1)
        self.assertEqual(report["ticks"]["result_arrived_and_collided"], 1)

    def test_build_and_write_summary(self):
        self._write("log.jsonl", [
            {"tick": 1, "quelle": "modell", "prompt_tokens": 2600, "out_tokens": 320, "latency_s": 11.2,
             "state_text": "x" * 3800, "action": {"sagen": "Mein Name ist Lila. Ich bin müde."},
             "chat_antwort": False, "llm_fehler": None},
            {"tick": 2, "quelle": "modell", "prompt_tokens": 2700, "out_tokens": 300, "latency_s": 10.1,
             "state_text": "y" * 3900, "action": {"sagen": "Die Windmühle ist groß."}, "chat_antwort": True},
            {"tick": 3, "quelle": "autopilot", "action": {"sagen": ""}, "chat_antwort": False},
        ])
        self._write("context_audit.jsonl", [{
            "tick": 1, "token_estimate_method": "chars/4 (Schätzung, kein Tokenizer)", "budget_tokens_est": 1400,
            "over_budget_est": False, "total_chars": 3800, "total_tokens_est": 950.0,
            "section_chars": {"memory": 200}, "section_tokens_est": {"memory": 50.0, "self": 120.0},
            "core_chars": 3000, "core_tokens_est": 750.0, "duplicate_count": 0, "duplicates": [],
            "memory_ids_served": [3], "remarkable_served": []}])
        self._write("loop_events.jsonl", [
            {"tick": 1, "stream": "chat", "classification": "opening_loop", "is_loop": True,
             "opener": "mein name ist", "theme_tokens": ["lila"], "types": ["opening_loop"], "scores": {}},
            {"tick": 2, "stream": "chat", "classification": "normal", "is_loop": False,
             "opener": "die windmuehle ist", "theme_tokens": [], "types": [], "scores": {}}])
        self._write("chat_gate.jsonl", [
            {"tick": 1, "kind": "greeting", "action": "published", "retries": 0, "original": "Hallo!", "published": "Hallo!"}])
        pol = POL.load_policy(preset="baseline")
        POL.write_snapshot(self.run_dir, pol)
        mind = M.MindStore(self.mind_dir)
        mind.add_memory("erkenntnis", "Die Windmühle ist ein Geheimnis.", 1, wichtig=True)
        mind.add_memory("erkenntnis", "Die Windmühle ist ein Geheimnis!", 2)
        s = RS.write_run_summary(self.run_dir, mind=mind, policy=pol)
        self.assertTrue(os.path.exists(os.path.join(self.run_dir, "run_summary.json")))
        self.assertEqual(s["ticks"]["total"], 3)
        self.assertEqual(s["ticks"]["model"], 2)
        self.assertEqual(s["ticks"]["queue"], 0)
        self.assertEqual(s["ticks"]["autopilot"], 1)
        self.assertEqual(s["ticks"]["chat_antworten"], 1)
        self.assertEqual(s["ticks"]["model_sagen_nonempty"], 2)
        self.assertEqual(s["ticks"]["model_sagen_ohne_chat_antwort"], 1)
        self.assertEqual(s["tokens"]["prompt_tokens"]["median"], 2650.0)
        self.assertEqual(s["tokens"]["state_text_chars"]["max"], 3900.0)
        self.assertEqual(s["context_audit"]["n"], 1)
        self.assertEqual(s["loops"]["counts"]["opening_loop"], 1)
        self.assertEqual(s["chat_gate"]["published"], 1)
        self.assertEqual(s["chat_gate"]["discarded_attempts"], 0)
        self.assertEqual(s["chat_gate"]["kinds"].get("greeting"), 1)
        self.assertEqual(s["memory"]["inventory"]["n"], 2)
        self.assertGreaterEqual(s["memory"]["duplicates"]["same_claim_pairs"], 1)
        self.assertEqual(s["policy"]["preset"], "baseline")
        self.assertEqual(s["policy"]["sha256"], POL.snapshot(pol)["sha256"])

    def test_cognitionreport_read_only(self):
        # Altprofil ohne Metadaten: Report darf nichts schreiben/migrieren
        os.makedirs(self.mind_dir)
        legacy = [
            {"id": 1, "tick": 1, "art": "erkenntnis", "text": "Ich bin Lila, ein müder, aber neugieriger kleiner Bewohner. Die Windmühle ist mein Geheimnis."},
            {"id": 2, "tick": 2, "art": "erkenntnis", "text": "Ich bin Lila, ein müder, aber neugieriger kleiner Bewohner. Der Bach glitzert schön."},
            {"id": 3, "tick": 3, "art": "erkenntnis", "text": "Ich bin Lila, ein müder, aber neugieriger kleiner Bewohner. Der Briefkasten ist gelb."},
            {"id": 4, "tick": 4, "art": "erkenntnis", "text": "Die Windmühle ist mein Geheimnis."},
        ]
        with open(os.path.join(self.mind_dir, "memory.jsonl"), "w", encoding="utf-8") as f:
            for e in legacy:
                f.write(json.dumps(e, ensure_ascii=False) + "\n")
        with open(os.path.join(self.mind_dir, "chat.jsonl"), "w", encoding="utf-8") as f:
            for c in ({"t": "x", "von": "beobachter", "text": "wie heißt du?"},
                      {"t": "x", "von": "wesen", "text": "Mein Name ist Lila."},
                      {"t": "x", "von": "beobachter", "text": "wie heißt du?"},
                      {"t": "x", "von": "wesen", "text": "Mein Name ist Lila."}):
                f.write(json.dumps(c, ensure_ascii=False) + "\n")
        before = Path(os.path.join(self.mind_dir, "memory.jsonl")).read_text(encoding="utf-8")
        rep = CR.analyze_mind(self.mind_dir)
        after = Path(os.path.join(self.mind_dir, "memory.jsonl")).read_text(encoding="utf-8")
        self.assertEqual(before, after)
        self.assertEqual(rep["memory"]["inventory"]["origins"].get("hypothesis"), 4)
        self.assertGreaterEqual(rep["self_statement_monitor"]["stats"]["opening_loop"], 1)
        self.assertEqual(rep["chat"]["answers"], 2)
        self.assertEqual(rep["chat"]["monitor"]["stats"]["legit_repeat"], 1)

    def test_analyze_run_old_format(self):
        self._write("log.jsonl", [{"tick": 1, "quelle": "modell", "prompt_tokens": 2500, "out_tokens": 100,
                                   "state_text": "a" * 3000, "action": {"sagen": "Hi"}, "chat_antwort": False}])
        r = CR.analyze_run(self.run_dir)
        self.assertEqual(r["ticks"], 1)
        self.assertEqual(r["model_ticks"], 1)
        self.assertFalse(r["telemetry_files"]["context_audit"])
        self.assertEqual(r["errors"], 0)


if __name__ == "__main__":
    unittest.main(verbosity=2)
