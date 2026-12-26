"""Phase 2C: Write-Time Memory Policy — konservative Dedupe, geschützte Ereignisse, Zähler, Cluster, Metadaten."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent import memorypolicy as MP   # noqa: E402
from agent import mind as M            # noqa: E402
from agent import policy as POL        # noqa: E402


def _entry(art="erkenntnis", text="", tick=1, origin=None, epi=None, evidence=None, **kw):
    if origin is None:
        origin, epi2 = MP.PV.origin_for_new(art, text)
        epi = epi or epi2
    e = {"id": kw.pop("id", 1), "tick": tick, "art": art, "text": text, "origin": origin,
         "epistemic_status": epi or "unconfirmed", "evidence_refs": evidence or [], "legacy_inferred": False}
    e.update(MP.counters_default(tick, origin, confirmed=(e["epistemic_status"] == "confirmed" and bool(evidence)),
                                 evidence_refs=evidence))
    e.update(kw)
    return e


class DecideTests(unittest.TestCase):
    def setUp(self):
        self.pol = POL.load_policy(preset="dedupe")

    def test_exact_duplicate_becomes_mention(self):
        old = _entry(text="Die Windmühle ist ein Geheimnis.", tick=1)
        new = _entry(text="die Windmühle ist ein Geheimnis.", tick=5)   # nur Groß/Klein/Whitespace
        d = MP.decide(new, [old], policy=self.pol)
        self.assertEqual(d["action"], "mention")
        self.assertEqual(d["reason"], "exact_duplicate")
        self.assertIs(d["target"], old)

    def test_same_claim_near_identical_becomes_mention(self):
        old = _entry(text="Ich bewundere die unvergesslichen Bilder im Dorf, wie die braune Kuh mit weißen Flecken.", tick=1)
        new = _entry(text="Ich bewundere die unvergesslichen Bilder im Dorf — wie die braune Kuh mit weißen Flecken!", tick=9)
        d = MP.decide(new, [old], policy=self.pol)
        self.assertEqual(d["action"], "mention")
        self.assertEqual(d["reason"], "same_claim")

    def test_different_claim_stays_new(self):
        old = _entry(text="Die Kuh steht auf der Wiese am Bach.", tick=1)
        new = _entry(text="Die Windmühle dreht sich langsam im Wind.", tick=2)
        d = MP.decide(new, [old], policy=self.pol)
        self.assertEqual(d["action"], "new")

    def test_development_kept_separate_with_cluster(self):
        old = _entry(text="Ich finde die Windmühle interessant.", tick=1)
        new = _entry(text="Ich finde die Windmühle immer interessanter.", tick=2)
        d = MP.decide(new, [old], policy=self.pol)
        self.assertEqual(d["action"], "separate")
        self.assertEqual(d["reason"], "guard_conflict")
        self.assertIn("intensity_or_change", d["rep"]["reasons"])
        self.assertTrue(d["cluster_id"].startswith("cl-"))
        # Auch die Umkehrrichtung (früher/„nicht mehr") bleibt getrennt
        new2 = _entry(text="Die Windmühle interessiert mich inzwischen weniger.", tick=3)
        self.assertNotEqual(MP.decide(new2, [old, new], policy=self.pol)["action"], "mention")

    def test_negation_and_numbers_kept_separate(self):
        old = _entry(text="Ich mag die Windmühle.", tick=1)
        self.assertEqual(MP.decide(_entry(text="Ich mag die Windmühle nicht.", tick=2), [old], policy=self.pol)["action"], "separate")
        a = _entry(art="erkenntnis", text="Der Brunnen ist 5 Meter tief.", tick=3)
        b = _entry(art="erkenntnis", text="Der Brunnen ist 7 Meter tief.", tick=4)
        d = MP.decide(b, [a], policy=self.pol)
        self.assertEqual(d["action"], "separate")
        self.assertIn("numbers", d["rep"]["reasons"])

    def test_cross_origin_group_kept_separate(self):
        hyp = _entry(art="erkenntnis", text="Die Windmühle verbirgt ein Geheimnis.", tick=1)   # hypothesis/hypothesized
        refl = _entry(art="reflexion", text="Die Windmühle verbirgt ein Geheimnis.", tick=2)  # reflection/unconfirmed
        d = MP.decide(refl, [hyp], policy=self.pol)
        self.assertEqual(d["action"], "separate")
        self.assertEqual(d["reason"], "cross_group")
        # gleiche Gruppe: Hypothese + Hypothese → mention
        hyp2 = _entry(art="erkenntnis", text="Die Windmühle verbirgt ein Geheimnis!", tick=3)
        self.assertEqual(MP.decide(hyp2, [hyp], policy=self.pol)["action"], "mention")

    def test_protected_events_not_merged(self):
        ev1 = [{"kind": "exploration_arrived", "tick": 10, "xy": [1.0, 2.0]}]
        ev2 = [{"kind": "exploration_arrived", "tick": 30, "xy": [1.0, 2.0]}]
        old = _entry(art="exploration", text="Angekommen bei x=1.00, y=2.00.", tick=10,
                     origin="action_result", epi="confirmed", evidence=ev1, id=10)
        new = _entry(art="exploration", text="Angekommen bei x=1.00, y=2.00.", tick=30,
                     origin="action_result", epi="confirmed", evidence=ev2, id=11)
        d = MP.decide(new, [old], policy=self.pol)
        self.assertEqual(d["action"], "separate")
        self.assertEqual(d["reason"], "protected_event")
        # derselbe Beleg doppelt geschrieben → mention (Duplikat desselben Ereignisses)
        dup = _entry(art="exploration", text="Angekommen bei x=1.00, y=2.00.", tick=10,
                     origin="action_result", epi="confirmed", evidence=ev1, id=12)
        d2 = MP.decide(dup, [old], policy=self.pol)
        self.assertEqual(d2["action"], "mention")
        self.assertEqual(d2["reason"], "exact_duplicate")

    def test_world_events_distinct_evidence_kept_separate(self):
        old = _entry(art="erlebnis", text="Neue Ecke entdeckt.", tick=1, origin="world", epi="confirmed",
                     evidence=[{"kind": "cell_entered", "tick": 1, "cell": [1, 1]}], id=1)
        new = _entry(art="erlebnis", text="Neue Ecke entdeckt.", tick=50, origin="world", epi="confirmed",
                     evidence=[{"kind": "cell_entered", "tick": 50, "cell": [4, 4]}], id=2)
        d = MP.decide(new, [old], policy=self.pol)
        self.assertEqual(d["action"], "separate")
        self.assertEqual(d["reason"], "protected_event")

    def test_cross_group_similar_statement_gets_no_merge(self):
        other = _entry(art="gespraech", text="Die Windmühle ist ein Geheimnis.", tick=1)     # statement_other
        self_entry = _entry(art="erkenntnis", text="Die Windmühle ist ein Geheimnis!", tick=2)
        d = MP.decide(self_entry, [other], policy=self.pol)
        self.assertEqual(d["action"], "separate")
        self.assertEqual(d["reason"], "cross_group")

    def test_inactive_entries_ignored(self):
        old = _entry(text="Die Windmühle ist ein Geheimnis.", tick=1)
        old["superseded_by"] = 99
        new = _entry(text="Die Windmühle ist ein Geheimnis.", tick=2)
        d = MP.decide(new, [old], policy=self.pol)
        self.assertEqual(d["action"], "new")

    def test_counters_default_and_enrich_idempotent(self):
        c = MP.counters_default(5, "world", confirmed=True, evidence_refs=[{"kind": "x"}])
        self.assertEqual(c["mention_count"], 1)
        self.assertEqual(c["evidence_count"], 1)
        self.assertEqual(c["served_count"], 0)
        self.assertEqual(c["last_mentioned"], 5)
        self.assertEqual(c["last_confirmed"], 5)
        self.assertIsNone(c["last_served"])
        old = {"tick": 3, "n": 4}
        self.assertTrue(MP.enrich_counters(old))
        self.assertEqual(old["mention_count"], 4)     # Altbestand: n wird zu mention_count, kein n-Schutz mehr nötig
        self.assertEqual(old["evidence_count"], 0)    # keine erfundenen Bestätigungen
        self.assertIsNone(old["last_confirmed"])
        self.assertFalse(MP.enrich_counters(old))


class MindStoreDedupeTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm_mem_pol_")
        self.mind_dir = os.path.join(self.tmp, "mind")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_dedupe_disabled_by_default(self):
        st = M.MindStore(self.mind_dir)
        st.add_memory("erkenntnis", "Die Windmühle ist ein Geheimnis.", 1)
        st.add_memory("erkenntnis", "Die Windmühle ist ein Geheimnis.", 2)
        self.assertEqual(len(st.memory), 2)   # Baseline-Verhalten unverändert

    def test_dedupe_enabled_mentions_and_archives_original(self):
        pol = POL.load_policy(preset="dedupe")
        st = M.MindStore(self.mind_dir, policy=pol)
        st.set_runtime_context(model="qwen3vl-8b", policy=pol, policy_version=1, world_id="Map_200x200")
        a = st.add_memory("erkenntnis", "Die Kuh mit ihren weißen Flecken ist charmant und schaut mir direkt in die Kamera.", 1)
        b = st.add_memory("erkenntnis", "Die Kuh mit ihren weißen Flecken ist charmant und schaut mir direkt in die Kamera!", 5)
        self.assertEqual(len(st.memory), 1)
        self.assertIs(b, a)
        self.assertEqual(a["mention_count"], 2)
        self.assertEqual(a["last_mentioned"], 5)
        self.assertEqual(a["created_by_model"], "qwen3vl-8b")
        self.assertEqual(a["policy_version"], 1)
        self.assertEqual(a["world_id"], "Map_200x200")
        # Originaltext der zweiten Erwähnung liegt im Mention-Archiv
        lines = [json.loads(x) for x in Path(os.path.join(self.mind_dir, "memory_mentions.jsonl")).read_text(encoding="utf-8").splitlines() if x.strip()]
        self.assertEqual(len(lines), 1)
        self.assertEqual(lines[0]["target_id"], a["id"])
        self.assertTrue(lines[0]["text"].endswith("!"))
        self.assertEqual(lines[0]["reason"], "same_claim")
        # auch nach Neuladen: 1 Eintrag, mention_count 2
        st2 = M.MindStore(self.mind_dir, policy=pol)
        self.assertEqual(len(st2.memory), 1)
        self.assertEqual(st2.memory[0]["mention_count"], 2)
        # Ingest-Events protokolliert (für Telemetrie)
        ev = st.drain_ingest_events()
        self.assertEqual([e["action"] for e in ev], ["new", "mention"])
        self.assertTrue(all(e["ms"] >= 0 for e in ev))

    def test_development_and_preferences_not_merged(self):
        pol = POL.load_policy(preset="dedupe")
        st = M.MindStore(self.mind_dir, policy=pol)
        e1 = st.add_memory("erkenntnis", "Ich finde die Windmühle interessant.", 1)
        e2 = st.add_memory("erkenntnis", "Ich finde die Windmühle immer interessanter.", 2)
        e3 = st.add_memory("erkenntnis", "Ich möchte herausfinden, wie die Windmühle funktioniert.", 3)
        self.assertEqual(len(st.memory), 3)
        self.assertNotEqual(e1["id"], e2["id"])
        self.assertEqual(e2.get("cluster_id"), e1.get("cluster_id") or e2.get("cluster_id"))
        self.assertTrue(str(e2.get("cluster_id", "")).startswith("cl-"))
        self.assertNotIn("cluster_id", e3)   # ganz andere Aussage ohne enge Verwandtschaft

    def test_exploration_protected_visits_counted_and_no_dedupe(self):
        pol = POL.load_policy(preset="dedupe")
        st = M.MindStore(self.mind_dir, policy=pol)
        st.set_runtime_context(model="m", policy=pol, policy_version=1, world_id="Map_200x200")
        e1 = st.record_exploration("arrived", 10, 4.0, 7.0)
        e2 = st.record_exploration("arrived", 50, 4.0, 7.0)
        self.assertEqual(len([e for e in st.memory if e["art"] == "exploration"]), 2)
        self.assertEqual(e1["origin"], "action_result")
        self.assertEqual(e1["epistemic_status"], "confirmed")
        self.assertEqual(e1["visit_count"], 1)
        self.assertEqual(e2["visit_count"], 2)
        self.assertEqual(e1["place_id"], "xy:4:7")
        self.assertEqual(e1["action_result_id"], "exploration_arrived:10")
        self.assertEqual(e1["world_id"], "Map_200x200")
        self.assertEqual(e1["evidence_count"], 1)
        # keine mention-Events für geschützte Ereignisse
        acts = [e["action"] for e in st.drain_ingest_events()]
        self.assertNotIn("mention", acts)

    def test_old_profile_gets_counters_not_invented_evidence(self):
        os.makedirs(self.mind_dir, exist_ok=True)
        legacy = {"id": 1, "t": "2026-12-25T13:00:00", "tick": 7, "art": "erkenntnis",
                  "text": "Die Windmühle ist ein Geheimnis.", "ort": None, "wichtig": True, "n": 3}
        with open(os.path.join(self.mind_dir, "memory.jsonl"), "w", encoding="utf-8") as f:
            f.write(json.dumps(legacy, ensure_ascii=False) + "\n")
        st = M.MindStore(self.mind_dir)
        e = st.memory[0]
        self.assertEqual(e["mention_count"], 3)
        self.assertEqual(e["evidence_count"], 0)
        self.assertIsNone(e["last_confirmed"])
        self.assertNotIn("created_by_model", e)     # keine künstlichen Felder für Altbestand
        self.assertTrue(e["legacy_inferred"])
        raw1 = Path(os.path.join(self.mind_dir, "memory.jsonl")).read_text(encoding="utf-8")
        M.MindStore(self.mind_dir)
        self.assertEqual(raw1, Path(os.path.join(self.mind_dir, "memory.jsonl")).read_text(encoding="utf-8"))


if __name__ == "__main__":
    unittest.main(verbosity=2)
