"""Tests für Mind-Store, Langeweile, Reflexions-Merge (pur, ohne Blender)."""
import json
import os
import shutil
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from agent import mind as M  # noqa: E402


class BoredomTests(unittest.TestCase):
    def test_boredom_climb_and_drops(self):
        self.assertAlmostEqual(M.update_boredom(20.0), 22.0)
        self.assertAlmostEqual(M.update_boredom(20.0, waited=True), 23.0)
        self.assertAlmostEqual(M.update_boredom(60.0, new_cell=True), 50.0)
        self.assertAlmostEqual(M.update_boredom(60.0, new_objects=1), 47.0)
        self.assertAlmostEqual(M.update_boredom(60.0, new_objects=2), 32.0)
        self.assertAlmostEqual(M.update_boredom(60.0, interacted=True), 42.0)
        self.assertAlmostEqual(M.update_boredom(60.0, chat=1), 37.0)

    def test_boredom_clamps(self):
        self.assertEqual(M.update_boredom(99.0, waited=True), 100.0)
        self.assertEqual(M.update_boredom(5.0, chat=1, interacted=True, new_cell=True, new_objects=1), 0.0)

    def test_boredom_text_thresholds(self):
        self.assertIn("angenehm", M.boredom_text(10))
        self.assertIn("ruhig", M.boredom_text(55))
        self.assertIn("Zeit für etwas Neues", M.boredom_text(70))
        self.assertIn("langweilst dich sehr", M.boredom_text(95))
        self.assertIsNone(M.boredom_hint(80))
        self.assertIn("langweilst dich sehr", M.boredom_hint(90))


class MindStoreTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm_mind_")
        self.mind_dir = os.path.join(self.tmp, "mind")
        self.store = M.MindStore(self.mind_dir)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_seed_on_first_start(self):
        d = self.store.self_data
        self.assertEqual(d["eigenschaften"], [])
        self.assertEqual(d["saat"], [])
        self.assertEqual(d["selbstbild"], "")
        self.assertEqual(M.MindStore(self.mind_dir, legacy_seed=True).format_self_lines(), [])
        self.assertEqual(d["mag"], [])
        self.assertNotIn("seen", d)
        self.assertEqual(self.store.boredom, 20.0)
        self.assertTrue(os.path.exists(os.path.join(self.mind_dir, "self.json")))

    def test_partial_and_damaged_profile(self):
        from pathlib import Path
        path = Path(self.mind_dir) / "self.json"
        path.write_text(json.dumps({"eigenschaften": ["gesellig"], "name": "Lila"}))
        s = M.MindStore(self.mind_dir)
        self.assertEqual(s.self_data["saat"], ["gesellig"])
        self.assertEqual(s.self_data["selbstbild"], "")
        s.save_needs({"ruhe": .3})
        self.assertEqual(json.loads(path.read_text())["name"], "Lila")
        for broken in ("{", "[]", '{"saat": "bad"}'):
            path.write_text(broken)
            with self.assertRaises(ValueError):
                M.MindStore(self.mind_dir)
            self.assertEqual(path.read_text(), broken)

    def test_learned_traits_do_not_become_protected(self):
        self.store.merge_reflection({"eigenschaft": "neugierig"}, 1)
        s = M.MindStore(self.mind_dir)
        self.assertEqual(s.self_data["saat"], [])
        for i in range(5):
            s.merge_reflection({"eigenschaft": f"neu{i}"}, 2 + i)
        self.assertNotIn("neugierig", s.self_data["eigenschaften"])

    def test_memory_and_retrieve(self):
        s = self.store
        s.add_memory("erlebnis", "Ich habe den roten Ball gegriffen.", 1)
        s.add_memory("erlebnis", "Neue Ecke bei (x=1, y=2) entdeckt.", 2)
        s.add_memory("erkenntnis", "Der Baum ist mein Lieblingsplatz.", 3, wichtig=True)
        s.add_memory("gespraech", "Hallo!", 4)
        s.add_memory("erlebnis", "Ich habe die Tür geöffnet.", 5)
        s.add_memory("erlebnis", "Ich habe den Ball auf den Tisch gelegt.", 6)
        with open(os.path.join(self.mind_dir, "memory.jsonl"), encoding="utf-8") as f:
            lines = f.read().splitlines()
        self.assertEqual(len(lines), 6)
        # letzte 3 (ohne gespraech)
        rec = s.recent_memory()
        self.assertEqual([e["tick"] for e in rec], [3, 5, 6])
        # Stichwort-Treffer holt den älteren Baum-Eintrag
        got = s.retrieve(["baum", "tuer", "bitte"], k=2)
        texts = [e["text"] for e in got]
        self.assertIn("Der Baum ist mein Lieblingsplatz.", texts)
        self.assertEqual(got[-1]["tick"], 6)   # chronologisch, Neuestes zuletzt
        # ohne Treffer: nur die letzten 3
        self.assertEqual(len(s.retrieve(["xyzzy"], k=2)), 3)

    def test_retrieval_skips_near_duplicates(self):
        s = self.store
        s.add_memory("erkenntnis", "Zelt ist ein Hindernis, das ich umgehen muss.", 1, wichtig=True)
        s.add_memory("erkenntnis", "Zelt rechts ist ein Hindernis, das ich umgehen muss.", 2, wichtig=True)
        s.add_memory("erkenntnis", "Die Windmühle steht im Osten.", 3, wichtig=True)
        texts = [e["text"] for e in s.memory_entries(k=0)]
        self.assertIn("Die Windmühle steht im Osten.", texts)
        self.assertEqual(sum("Zelt" in t for t in texts), 1)

    def test_merge_reflection_caps(self):
        s = self.store
        s.add_memory("erlebnis", "x" * 10, 1)
        res = {"zusammenfassung": "Tag war schön.", "mag_neu": ["Baum", "baum", "Roter Ball", "Tisch"],
               "mag_nicht_neu": ["Enge"], "eigenschaft": "geduldig",
               "interessen": ["Tür", "Himmel", "Wolken", "Mond"], "vorhaben": ["Tür öffnen", "Ball suchen", "zu viel"],
               "selbstbild": "S" * 300}
        ch = s.merge_reflection(res, 15)
        d = s.self_data
        self.assertEqual(d["mag"], ["Baum", "Roter Ball"])          # max. 2 neu, dedupe klein/gr.
        self.assertEqual(d["mag_nicht"], ["Enge"])
        self.assertIn("geduldig", d["eigenschaften"])
        self.assertEqual(d["interessen"], ["Tür", "Himmel", "Wolken"])  # max. 3
        self.assertEqual(d["vorhaben"], ["Tür öffnen", "Ball suchen"])  # max. 2
        self.assertEqual(len(d["selbstbild"]), 300)   # Selbstbild nicht mehr bei 200 Zeichen abgeschnitten
        self.assertTrue(any(m["art"] == "reflexion" for m in s.memory))
        self.assertIn("mag", ch)
        # Obergrenze 6: drei weitere Reflexionen sprengen die Liste nicht
        for i in range(3):
            s.merge_reflection({"mag_neu": [f"Ding{i}A", f"Ding{i}B"]}, 20 + i)
        self.assertEqual(len(s.self_data["mag"]), 6)
        self.assertEqual(s.self_data["mag"][-1], "Ding2B")

    def test_merge_seed_traits_kept(self):
        path = os.path.join(self.tmp, "legacy")
        M.MindStore(path, legacy_seed=True)
        s = M.MindStore(path)
        self.assertEqual(s.self_data["selbstbild"], M.SEED_SELBSTBILD)
        self.assertEqual(s.self_data["saat"], M.SEED_SAAT)
        for i in range(6):
            s.merge_reflection({"eigenschaft": f"neu{i}"}, 15 + i)
        eig = s.self_data["eigenschaften"]
        self.assertLessEqual(len(eig), 5)
        for seed_trait in ("neugierig", "vorsichtig", "gesellig"):
            self.assertIn(seed_trait, eig)

    def test_merge_ignores_empty(self):
        s = self.store
        before = json.dumps(s.self_data, sort_keys=True)
        ch = s.merge_reflection({"mag_neu": [], "eigenschaft": None, "selbstbild": "", "interessen": None}, 15)
        self.assertEqual(ch, {})
        self.assertEqual(json.dumps(s.self_data, sort_keys=True), before)
        ch2 = s.merge_reflection("kaputt", 15)
        self.assertEqual(ch2, {})

    def test_empty_reflection_preserves_plans_until_explicit_completion(self):
        s = self.store
        s.merge_reflection({"vorhaben": ["Tür öffnen"]}, 15)
        self.assertEqual(s.self_data["vorhaben"], ["Tür öffnen"])
        self.assertEqual(s.merge_reflection({"vorhaben": []}, 16), {})
        self.assertEqual(M.MindStore(self.mind_dir).self_data["vorhaben"], ["Tür öffnen"])
        s.merge_reflection({"vorhaben": [], "vorhaben_beendet": True}, 17)
        self.assertEqual(s.self_data["vorhaben"], [])

    def test_save_load_roundtrip(self):
        s = self.store
        s.add_memory("erlebnis", "Ball gegriffen", 3)
        s.add_chat("beobachter", "Hallo")
        s.add_chat("wesen", "Hallo zurück")
        s.merge_reflection({"mag_neu": ["Baum"]}, 15)
        s.save_world({"tick": 9, "x": 1.5, "y": 2.5, "yaw": 45.0, "boredom": 47.5})
        s2 = M.MindStore(self.mind_dir)
        self.assertEqual(s2.self_data["mag"], ["Baum"])
        self.assertEqual(s2.world["tick"], 9)
        self.assertEqual(s2.world["x"], 1.5)
        self.assertAlmostEqual(s2.boredom, 47.5)
        self.assertEqual(len(s2.memory), 1)
        self.assertEqual([c["von"] for c in s2.chat], ["beobachter", "wesen"])
        self.assertEqual(s2.world_path.endswith("world.json"), True)

    def test_corrupt_files_do_not_crash(self):
        with open(os.path.join(self.mind_dir, "memory.jsonl"), "a", encoding="utf-8") as f:
            f.write("kaputte zeile\n")
        with open(os.path.join(self.mind_dir, "world.json"), "w", encoding="utf-8") as f:
            f.write('{"tick": 4, "x": 1.0')      # halb geschrieben
        s = M.MindStore(self.mind_dir)
        self.assertIsNone(s.world)

    def test_chat_in_offset(self):
        s = self.store
        ci = os.path.join(self.mind_dir, "chat_in.jsonl")
        with open(ci, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": "2026-12-24T15:00:00", "text": "Hallo"}) + "\n")
            f.write("\n")
            f.write("kaputt\n")
        with open(ci, "a", encoding="utf-8") as f:
            f.write(json.dumps({"t": "2026-12-24T15:00:05", "text": "Wie geht's?"}) + "\n")
            f.write('{"t": "unfertig"')            # halbe Zeile: erst nach Abschluss lesen
        self.assertEqual(s.read_chat_in(), ["Hallo", "Wie geht's?"])
        self.assertEqual(s.read_chat_in(), [])
        with open(ci, "a", encoding="utf-8") as f:
            f.write('}\n')
        self.assertEqual(s.read_chat_in(), [])
        again = M.MindStore(self.mind_dir)
        self.assertEqual(again.read_chat_in(), [])   # Offset persistiert

    def test_archive_and_reset(self):
        s = self.store
        s.add_memory("erlebnis", "x", 1)
        s.merge_reflection({"mag_neu": ["Baum"]}, 2)
        alt = s.archive_and_reset()
        self.assertTrue(os.path.isdir(alt))
        self.assertTrue(os.path.exists(os.path.join(alt, "self.json")))
        self.assertEqual(s.self_data["mag"], [])
        self.assertEqual(s.memory, [])
        self.assertIsNone(s.world)
        self.assertEqual(s.boredom, 20.0)
        self.assertEqual(s.self_data["eigenschaften"], [])

    def test_format_lines(self):
        s = self.store
        self.assertEqual(s.format_self_lines(), [])
        s.merge_reflection({"selbstbild": "Ich bin Lila.", "eigenschaft": "geduldig",
                            "mag_nicht_neu": ["Enge"], "interessen": ["Bach"], "vorhaben": ["Lesen"]}, 1)
        self.assertEqual(s.format_self_lines(), ["Selbstbild: Ich bin Lila.", "Eigenschaften: geduldig",
                                                 "magst nicht: Enge", "Interessen: Bach", "Vorhaben: Lesen"])
        e = {"tick": 10, "art": "erlebnis", "text": "Ball gegriffen", "t": "2026-12-24T15:00:00"}
        self.assertEqual(s.format_memory_line(e, 13), "[vor 3 Ticks] Ball gegriffen")
        self.assertEqual(s.format_memory_line(e, 11), "[vor 1 Tick] Ball gegriffen")
        e_old = {"tick": 1, "art": "erlebnis", "text": "Alte Sache", "t": "2026-12-24T15:00:00"}
        self.assertIn("2026-12-24 15:00", s.format_memory_line(e_old, 300))
        self.assertEqual(s.keywords("Der Rote Ball ist da!"), ["rote", "ball"])  # >= 4 Zeichen, "der"/"ist" raus? nein: "der"/"ist" sind 3
        self.assertEqual(len(s.keywords("der ist ein baum")), 1)


if __name__ == "__main__":
    unittest.main(verbosity=2)
