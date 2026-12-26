"""Phase 2D: Konsolidierung/Archiv (verlustfrei, superseded_by, Crash-Repair), Chat-Entkopplung, ChatGate-History."""
import json
import os
from pathlib import Path
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))

from agent import contextmem as CM        # noqa: E402
from agent import livecore as LC          # noqa: E402
from agent import memorypolicy as MP      # noqa: E402
from agent import mind as M               # noqa: E402
from agent import policy as POL           # noqa: E402


class ConsolidationLosslessTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm_2d_")
        self.mind = M.MindStore(os.path.join(self.tmp, "mind"))
        self.cm = CM.ContextMemory(self.mind)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_confirmed_experiences_never_superseded_by_llm(self):
        exp = self.mind.record_exploration("arrived", 10, 3.0, 4.0)
        hyp = self.mind.add_memory("erkenntnis", "Die Windmühle ist ein Geheimnis.", 11)
        id_map = [exp["id"], hyp["id"]]
        res = {"zusammenfassen": [{"aus": [1, 2], "text": "Angekommen und Windmühle ist ein Geheimnis."}],
               "veraltet": [1], "beziehungen": []}
        stats = self.cm.apply_llm_consolidation(res, 20, id_map)
        self.assertEqual(stats["merged"], 1)
        self.assertEqual(stats["stale"], 0)
        exp2 = next(e for e in self.mind.memory if e["id"] == exp["id"])
        self.assertNotIn("superseded_by", exp2)
        self.assertEqual(exp2["text"], exp["text"])
        hyp2 = next(e for e in self.mind.memory if e["id"] == hyp["id"])
        kons = next(e for e in self.mind.memory if e["art"] == "konsolidiert")
        self.assertEqual(hyp2["superseded_by"], kons["id"])
        # bestätigtes Ereignis bleibt im aktiven Kontext
        active_ids = [e["id"] for e in self.mind.memory_entries(k=0)]
        self.assertIn(exp["id"], active_ids)

    def test_crash_between_summary_and_supersede_repaired_on_load(self):
        a = self.mind.add_memory("erkenntnis", "Die Windmühle ist ein Geheimnis.", 1)
        b = self.mind.add_memory("erkenntnis", "Der Bach glitzert schön.", 2)
        # Simulation: Zusammenfassung wurde angehängt, Quellen aber noch nicht markiert (Prozessabbruch)
        summary = self.mind.add_memory("konsolidiert", "Windmühle Geheimnis, Bach schön.", 3, wichtig=True,
                                       origin="summary", epistemic_status="unconfirmed", evidence_refs=[])
        summary["aus_id"] = [a["id"], b["id"]]
        self.mind.save_memory()
        # Neustart → Repair beim Laden
        st2 = M.MindStore(self.mind.dir)
        by_id = {e["id"]: e for e in st2.memory}
        self.assertEqual(by_id[a["id"]]["superseded_by"], summary["id"])
        self.assertEqual(by_id[b["id"]]["superseded_by"], summary["id"])
        self.assertNotIn(a["id"], [e["id"] for e in st2.memory_entries(k=0)])
        self.assertNotIn(b["id"], [e["id"] for e in st2.memory_entries(k=0)])
        self.assertIn(summary["id"], [e["id"] for e in st2.memory_entries(k=0)])
        # idempotent: zweiter Load ändert nichts
        raw1 = Path(os.path.join(self.mind.dir, "memory.jsonl")).read_text(encoding="utf-8")
        M.MindStore(self.mind.dir)
        self.assertEqual(raw1, Path(os.path.join(self.mind.dir, "memory.jsonl")).read_text(encoding="utf-8"))

    def test_cycles_removed_by_repair(self):
        entries = [{"id": 1, "text": "a", "superseded_by": 2}, {"id": 2, "text": "b", "superseded_by": 1},
                   {"id": 3, "text": "c", "superseded_by": 99}]
        changed = MP.repair_supersession(entries)
        self.assertGreaterEqual(changed, 2)
        self.assertNotIn("superseded_by", entries[2])   # unauflösbarer Verweis → wieder aktiv
        # Zyklus ist aufgelöst: kein Verweis mehr kreist (einer der beiden Links darf als Kette bleiben)
        by_id = {e["id"]: e for e in entries}
        for e in entries[:2]:
            seen, cur = set(), e
            while isinstance(cur, dict) and cur.get("superseded_by"):
                self.assertNotIn(id(cur), seen)
                seen.add(id(cur))
                nxt = cur["superseded_by"]
                if nxt == "stale":
                    break
                cur = by_id.get(nxt)
        self.assertEqual(MP.repair_supersession(entries), 0)

    def test_old_exact_duplicates_count_mentions_without_protection(self):
        self.mind.add_memory("erkenntnis", "Der Bach ist schön.", 10)
        self.mind.add_memory("erkenntnis", "Der Bach ist schön.", 20)
        self.mind.add_memory("erkenntnis", "Der Bach ist schön.", 30)
        # absichtlich: 3 identische Einträge (Dedupe war aus) → consolidate zählt Erwähnungen
        self.cm.consolidate(40)
        act = self.mind.memory_entries(k=0)
        e = next(x for x in act if x["text"] == "Der Bach ist schön.")
        self.assertEqual(e["mention_count"], 3)
        self.assertEqual(e["last_mentioned"], 30)
        self.assertNotIn("n", e)                     # kein n-Turbo mehr
        # Alter > ARCHIVE_AFTER und keine Bestätigung → archiviert trotz mention_count>1
        stats = self.cm.consolidate(40 + CM.ARCHIVE_AFTER_TICKS + 100)
        self.assertGreaterEqual(stats["archiviert"], 1)
        self.assertEqual([x for x in self.mind.memory if x["text"] == "Der Bach ist schön."], [])
        arch = [json.loads(l) for l in Path(os.path.join(self.mind.dir, "memory_archiv.jsonl")).read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len([x for x in arch if x["text"] == "Der Bach ist schön."]), 1)

    def test_superseded_originals_archived_after_grace_but_resolvable(self):
        a = self.mind.add_memory("erkenntnis", "Die Windmühle ist ein Geheimnis.", 10)
        b = self.mind.add_memory("erkenntnis", "Der Bach glitzert schön.", 11)
        id_map = [a["id"], b["id"]]
        self.cm.apply_llm_consolidation({"zusammenfassen": [{"aus": [1, 2], "text": "Windmühle Geheimnis, Bach schön."}],
                                         "veraltet": [], "beziehungen": []}, 20, id_map)
        kons = next(e for e in self.mind.memory if e["art"] == "konsolidiert")
        self.assertEqual(next(e for e in self.mind.memory if e["id"] == a["id"])["superseded_by"], kons["id"])
        # Schonfrist: noch nicht archiviert
        self.cm.consolidate(20 + CM.ARCHIVE_AFTER_TICKS // 2 - 1)
        self.assertIn(a["id"], [e["id"] for e in self.mind.memory])
        # danach ins Archiv: Hauptdatei wächst nicht unbegrenzt, IDs/Original/Verweis bleiben auflösbar
        stats = self.cm.consolidate(20 + CM.ARCHIVE_AFTER_TICKS // 2 + 5)
        self.assertEqual(stats["archiviert"], 2)
        self.assertNotIn(a["id"], [e["id"] for e in self.mind.memory])
        arch = [json.loads(l) for l in Path(os.path.join(self.mind.dir, "memory_archiv.jsonl")).read_text(encoding="utf-8").splitlines() if l.strip()]
        archived = {e["id"]: e for e in arch}
        self.assertIn(a["id"], archived)
        self.assertEqual(archived[a["id"]]["text"], a["text"])
        self.assertEqual(archived[a["id"]]["superseded_by"], kons["id"])
        self.assertEqual(kons["aus_id"], [a["id"], b["id"]])   # Verweis bleibt auflösbar über Archiv-ID
        self.assertIn(kons["id"], [e["id"] for e in self.mind.memory])
        # nach Neuladen: keine fälschliche Reaktivierung durch Repair
        st2 = M.MindStore(self.mind.dir)
        self.assertNotIn(a["id"], [e["id"] for e in st2.memory])

    def test_remarkable_eviction_ignores_repetition_count(self):
        self.cm.add_remarkable("Der allererste Regentag im Hof.", 1)
        for t in range(2, 8):
            self.cm.add_remarkable("Der allererste Regentag im Hof.", t)   # 6 Wiederholungen → n=6
        unique = ["Apfelbaum", "Birkenwald", "Dorfbrunnen", "Fischerboot", "Glockenturm", "Holzbruecke",
                  "Kraeuterbeet", "Lehmofen", "Muehlrad", "Nußbaum", "Obstgarten", "Pflasterweg"]
        for i in range(CM.MAX_REMARKABLE):
            self.cm.add_remarkable(f"Ein anderes wichtiges Ereignis beim {unique[i]} im Dorf.", 10 + i)
        texts = [e["text"] for e in self.cm.remarkable]
        self.assertNotIn("Der allererste Regentag im Hof.", texts)          # Alter zählt, nicht n
        self.assertEqual(len(self.cm.remarkable), CM.MAX_REMARKABLE)


class ChatDecoupleAndHistoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm_2d_chat_")
        self.mind = M.MindStore(os.path.join(self.tmp, "mind"))
        self.pol = POL.load_policy()
        self.mind.set_runtime_context(model="gemma3-12b", policy=self.pol, policy_version=1)
        self.hist = os.path.join(self.mind.dir, "chat_gate_history.jsonl")

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_chat_only_in_chat_archive_with_model_metadata(self):
        gate = LC.ChatGate(history_path=self.hist, model="gemma3-12b")
        gate.receive(["Hallo, wie geht es dir?"], self.mind, tick=1)
        self.assertTrue(gate.answer_with("Mir geht es gut, danke!", tick=2, mind=self.mind))
        self.assertEqual([m for m in self.mind.memory if m["art"] == "gespraech"], [])
        self.assertEqual([c["von"] for c in self.mind.chat], ["beobachter", "wesen"])
        self.assertTrue(all(c.get("created_by_model") == "gemma3-12b" for c in self.mind.chat))

    def test_history_persisted_and_cross_session_filter_off_by_default(self):
        g1 = LC.ChatGate(history_path=self.hist, model="m1")
        g1.receive(["erzähl was"], self.mind, tick=1)
        answer = "Die Brücke über den Bach ist aus altem Holz."
        self.assertTrue(g1.answer_with(answer, tick=2, mind=self.mind))
        lines = [json.loads(l) for l in Path(self.hist).read_text(encoding="utf-8").splitlines() if l.strip()]
        self.assertEqual(len(lines), 1)
        for k in ("t", "tick", "session", "model", "text", "norm_sha1"):
            self.assertIn(k, lines[0])
        self.assertEqual(lines[0]["model"], "m1")
        # neue Sitzung, Standard: Historie nur Diagnose → gleiche Antwort wird nicht gefiltert
        g2 = LC.ChatGate(history_path=self.hist, model="m1")
        self.assertEqual(len(g2.prev_session_answers), 1)
        self.assertEqual(g2.last_answers, [])
        g2.receive(["neue Frage"], self.mind, tick=10)
        self.assertTrue(g2.answer_with(answer, tick=11, mind=self.mind))
        # neue Sitzung MIT cross_session_filter → alte Antwort gilt als Wiederholung (konfigurierbar)
        g3 = LC.ChatGate(history_path=self.hist, model="m1", cross_session_filter=True)
        self.assertEqual(len(g3.last_answers), 2)
        g3.receive(["noch eine Frage"], self.mind, tick=20)
        # seit der ChatGate-Überarbeitung (26.12.): cross_session_filter klassifiziert nur noch, filtert nicht
        self.assertTrue(g3.answer_with(answer, tick=21, mind=self.mind))
        ev = g3.drain_events()[-1]
        self.assertEqual((ev["action"], ev["kind"]), ("published", "exact_repeat"))

    def test_corrupt_history_lines_tolerated(self):
        with open(self.hist, "w", encoding="utf-8") as f:
            f.write("kein json\n" + json.dumps({"text": "Gültige alte Antwort."}) + "\n")
        g = LC.ChatGate(history_path=self.hist)
        self.assertEqual(len(g.prev_session_answers), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
