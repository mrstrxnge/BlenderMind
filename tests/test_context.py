"""Pure-Tests für Kontext- & Gedächtnismanagement v3 (Handoff, Remarkable, Konsolidierung)."""
import json
import os
import shutil
import tempfile
import unittest

from agent import brain as B
from agent import contextmem as CM
from agent import mind as M


class ContextMemoryTests(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.mkdtemp(prefix="bm_ctx_")
        self.mind = M.MindStore(os.path.join(self.tmp, "mind"))
        self.cm = CM.ContextMemory(self.mind)

    def tearDown(self):
        shutil.rmtree(self.tmp, ignore_errors=True)

    def test_handoff_add_writes_files_and_lines(self):
        res = {
            "stand": "Ich stehe am Tisch und schaue nach Norden.",
            "ereignisse": ["Bin zum Tisch gelaufen.", "Habe die Tür gesehen."],
            "entwicklungen": ["Ich werde mutiger."],
            "entscheidungen": ["Ich erkunde zuerst den Hof."],
            "aufgaben": ["Alle Kisten ansehen"],
            "fakten": ["Der Tisch steht im Nordosten."],
            "remarkable_neu": ["Der erste Handoff überhaupt."],
            "zusammenfassen": [], "veraltet": [], "beziehungen": [],
        }
        h = self.cm.add_handoff(res, 100)
        self.assertEqual(h["tick"], 100)
        self.assertTrue(os.path.exists(os.path.join(self.mind.dir, "handoff.json")))
        self.assertTrue(os.path.exists(os.path.join(self.mind.dir, "handoffs", "handoff_00100.json")))
        lines = "\n".join(self.cm.handoff_lines())
        self.assertIn("Dein Stand (Handoff von Tick 100): Ich stehe am Tisch", lines)
        self.assertIn("Wichtige Ereignisse: Bin zum Tisch gelaufen. · Habe die Tür gesehen.", lines)
        self.assertIn("Laufende Aufgaben: Alle Kisten ansehen", lines)
        self.assertIn("Fakten: Der Tisch steht im Nordosten.", lines)
        self.assertIn("Entwicklungen: Ich werde mutiger.", lines)
        # remarkable_neu landet im Remarkable-Store
        self.assertEqual([e["text"] for e in self.cm.remarkable], ["Der erste Handoff überhaupt."])
        self.assertTrue(os.path.exists(os.path.join(self.mind.dir, "remarkable.jsonl")))
        # Reload: beides wieder da
        cm2 = CM.ContextMemory(self.mind)
        self.assertEqual(cm2.handoff["stand"], h["stand"])
        self.assertEqual(len(cm2.remarkable), 1)

    def test_handoff_cleans_and_caps_lists(self):
        res = {"stand": "  x  " * 300, "ereignisse": ["a", "b", "c", "d", "e", "", "a", 5],
               "aufgaben": "nur ein String", "fakten": None}
        h = self.cm.add_handoff(res, 7)
        self.assertEqual(len(h["stand"]), 400)
        self.assertEqual(h["ereignisse"], ["a", "b", "c", "d"])
        self.assertEqual(h["aufgaben"], ["nur ein String"])
        self.assertEqual(h["fakten"], [])

    def test_fallback_handoff(self):
        self.cm.add_handoff({"stand": "Alt", "ereignisse": [], "entwicklungen": [], "entscheidungen": [],
                             "aufgaben": ["Weiter erkunden"], "fakten": ["Tisch im Nordosten"], "remarkable_neu": [],
                             "zusammenfassen": [], "veraltet": [], "beziehungen": []}, 90)
        h = self.cm.fallback_handoff([
            {"tick": 95, "aktion": "gehe_nach", "message": "Bei Tisch angekommen."},
            {"tick": 96, "aktion": "warten", "message": "gewartet."},
        ], 100, (1.0, 2.5))
        self.assertEqual(h["tick"], 100)
        self.assertIn("Automatischer Stand: Tick 100, Position (x=1.0, y=2.5).", h["stand"])
        self.assertEqual(h["ereignisse"][-1], "Tick 96 (Herkunft unbekannt): warten — gewartet.")
        self.assertEqual(h["aufgaben"], ["Weiter erkunden"])       # aus altem Handoff übernommen
        self.assertEqual(self.cm.handoff["tick"], 100)
        self.assertTrue(os.path.exists(os.path.join(self.mind.dir, "handoffs", "handoff_00100.json")))
        # späterer LLM-Handoff überschreibt den Not-Handoff
        self.cm.add_handoff({"stand": "Echter Stand", "remarkable_neu": ["x"]}, 100)
        self.assertEqual(self.cm.handoff["stand"], "Echter Stand")

    def test_remarkable_dedupe_and_relevance(self):
        self.cm.add_remarkable("Der erste Regentag im Hof.", 10)
        self.cm.add_remarkable("Der erste Regentag im Hof.", 12)
        self.cm.add_remarkable("Der Beobachter hat mir Hallo gesagt.", 20)
        self.assertEqual(len(self.cm.remarkable), 2)
        self.assertEqual(self.cm.remarkable[0]["n"], 2)
        lines = self.cm.remarkable_lines(kw=["regentag"], limit=1)
        self.assertEqual(lines, ["Unverlierbar: Der erste Regentag im Hof."])
        lines2 = self.cm.remarkable_lines(kw=None, limit=4)
        self.assertTrue(all(l.startswith("Unverlierbar: ") for l in lines2))
        self.assertEqual(len(lines2), 2)
        # reasoning: leere/zu kurze Texte werden ignoriert
        self.assertIsNone(self.cm.add_remarkable("  ", 30))
        self.assertIsNone(self.cm.add_remarkable("hm", 30))

    def test_chat_history_lines(self):
        self.mind.add_chat("beobachter", "Hallo!")
        self.mind.add_chat("wesen", "Hallo, Beobachter.")
        self.mind.add_chat("beobachter", "Wie geht es dir?")
        lines = self.cm.chat_history_lines(4)
        self.assertEqual(len(lines), 1)
        self.assertIn("Chatverlauf (zuletzt): Empfangen: Hallo! · Ich: Hallo, Beobachter.", lines[0])
        self.assertIn("Empfangen: Wie geht es dir?", lines[0])
        self.assertEqual(self.cm.chat_history_lines(0), [])

    def test_consolidate_merges_duplicates_and_archives_old(self):
        self.mind.add_memory("erlebnis", "Neue Ecke entdeckt.", 10)
        self.mind.add_memory("erlebnis", "Neue Ecke entdeckt.", 30)      # Duplikat
        self.mind.add_memory("erlebnis", "Alte Beobachtung am Anfang.", 12)
        self.mind.add_memory("erlebnis", "Frische Beobachtung.", 480)
        self.mind.add_memory("erkenntnis", "Der Tisch ist groß.", 13, wichtig=True)
        stats = self.cm.consolidate(500)
        self.assertEqual(stats["vorher"], 5)
        self.assertEqual(stats["duplikate"], 1)           # ein exaktes Duplikat → Erwähnung (mention_count)
        # Phase 2D: Wiederholung schützt NICHT vor Archivierung; "Alte Beobachtung" UND der alte
        # Duplikat-Eintrag (Tick 10, zuletzt erwähnt 30 — Alter zählt ab Ursprung) wandern ins Archiv
        self.assertEqual(stats["archiviert"], 2)
        texts = [e["text"] for e in self.mind.memory]
        self.assertEqual(texts.count("Neue Ecke entdeckt."), 0)
        with open(os.path.join(self.mind.dir, "memory_archiv.jsonl"), encoding="utf-8") as f:
            arch = [json.loads(line) for line in f if line.strip()]
        dup_arch = [e for e in arch if e["text"] == "Neue Ecke entdeckt."]
        self.assertEqual(len(dup_arch), 1)
        self.assertEqual(dup_arch[0]["mention_count"], 2)   # Erwähnung gezählt, aber kein Bestandsschutz
        self.assertEqual(dup_arch[0]["last_mentioned"], 30)
        self.assertNotIn("Alte Beobachtung am Anfang.", texts)
        self.assertIn("Frische Beobachtung.", texts)
        self.assertIn("Der Tisch ist groß.", texts)        # wichtig → bleibt
        self.assertTrue(os.path.exists(os.path.join(self.mind.dir, "memory_archiv.jsonl")))
        # Datei neu geschrieben: reload liefert gleiche Anzahl
        m2 = M.MindStore(self.mind.dir)
        self.assertEqual(len(m2.memory), len(self.mind.memory))
        # id-Zähler bleibt monoton
        e = self.mind.add_memory("erlebnis", "Nach der Konsolidierung.", 501)
        self.assertGreater(e["id"], max(x["id"] for x in self.mind.memory[:-1]))

    def test_apply_llm_consolidation(self):
        a = self.mind.add_memory("erlebnis", "Ich habe den Tisch gesehen.", 10)
        b = self.mind.add_memory("erlebnis", "Der Tisch stand vor mir.", 11)
        c = self.mind.add_memory("erlebnis", "Ich stand an der falschen Wand.", 12)
        d = self.mind.add_memory("erkenntnis", "Der Beobachter ist freundlich.", 13)
        e = self.mind.add_memory("erlebnis", "Der Beobachter hat gewinkt.", 14)
        id_map = [x["id"] for x in self.mind.memory]
        res = {"zusammenfassen": [{"aus": [1, 2], "text": "Ich habe den Tisch gesehen."}],
               "veraltet": [3], "beziehungen": [{"a": 4, "b": 5, "text": "Der Beobachter ist freundlich und winkt."}]}
        stats = self.cm.apply_llm_consolidation(res, 20, id_map)
        self.assertEqual(stats["merged"], 1)
        self.assertEqual(stats["stale"], 1)
        self.assertEqual(stats["relations"], 1)
        ids = [x.get("id") for x in self.mind.memory]
        # Phase 2D: lossless — Originale bleiben erhalten und werden nur logisch superseded
        self.assertIn(a["id"], ids)
        self.assertIn(b["id"], ids)
        self.assertIn(c["id"], ids)
        kons = [x for x in self.mind.memory if x["art"] == "konsolidiert"]
        self.assertEqual(len(kons), 1)
        self.assertEqual(kons[0]["text"], "Ich habe den Tisch gesehen.")
        self.assertEqual(kons[0]["aus_id"], [a["id"], b["id"]])
        self.assertEqual(kons[0]["origin"], "summary")
        self.assertEqual(kons[0]["epistemic_status"], "unconfirmed")
        a2 = next(x for x in self.mind.memory if x["id"] == a["id"])
        b2 = next(x for x in self.mind.memory if x["id"] == b["id"])
        c2 = next(x for x in self.mind.memory if x["id"] == c["id"])
        self.assertEqual(a2["superseded_by"], kons[0]["id"])
        self.assertEqual(b2["superseded_by"], kons[0]["id"])
        self.assertEqual(c2["superseded_by"], "stale")
        self.assertEqual(a2["text"], "Ich habe den Tisch gesehen.")   # Originaltext unverändert
        # nicht mehr im aktiven Kontext (memory_entries), aber im Bestand
        active_ids = [x["id"] for x in self.mind.memory_entries(k=0)]
        self.assertNotIn(a["id"], active_ids)
        self.assertNotIn(b["id"], active_ids)
        self.assertNotIn(c["id"], active_ids)
        bez = [x for x in self.mind.memory if x["art"] == "beziehung"]
        self.assertEqual(len(bez), 1)
        self.assertIn("Der Beobachter ist freundlich und winkt.", bez[0]["text"])
        # ungültige Nummern werden ignoriert
        stats2 = self.cm.apply_llm_consolidation({"zusammenfassen": [{"aus": [99], "text": "x"}], "veraltet": ["z"], "beziehungen": [{"a": 1, "b": 1, "text": "y"}]}, 21, id_map)
        self.assertEqual(stats2, {"merged": 0, "stale": 0, "relations": 0})

    def test_build_memory_input(self):
        self.mind.add_memory("erlebnis", "Neue Ecke entdeckt.", 5)
        self.mind.add_memory("erkenntnis", "Der Ball ist rund.", 6, wichtig=True)
        self.mind.add_handoff = None
        self.cm.add_handoff({"stand": "Ich stehe am Tisch.", "ereignisse": ["a"], "entwicklungen": [],
                             "entscheidungen": [], "aufgaben": ["Erkunden"], "fakten": [], "remarkable_neu": [],
                             "zusammenfassen": [], "veraltet": [], "beziehungen": []}, 100)
        text, id_map = CM.build_memory_input(self.mind, self.cm, 107, [
            {"tick": 101, "aktion": "gehe_nach", "message": "Bei Tisch angekommen.", "sagen": "Da!", "merk": ""},
        ], 40.0, pos=(1.5, 2.0))
        self.assertNotIn("Selbstbild:", text)
        self.assertIn("Letzter Handoff (Tick 100): Ich stehe am Tisch.", text)
        self.assertIn("- Tick 101 (Herkunft unbekannt): gehe_nach → Bei Tisch angekommen. | gesagt: Da!", text)
        self.assertIn("1. [erlebnis · Tick 5] Neue Ecke entdeckt.", text)
        self.assertIn("2. [erkenntnis · Tick 6] Der Ball ist rund.", text)
        self.assertIn("Jetzt: Tick 107, Position (x=1.5, y=2.0).", text)
        self.assertEqual(id_map, [e["id"] for e in self.mind.memory[-40:]])
        self.assertEqual(len(id_map), 2)

    def test_build_memory_input_is_compact_for_tight_context(self):
        for i in range(40):
            self.mind.add_memory("erkenntnis", ("Langer Merksatz %d " % i) + "x" * 300, i + 1, wichtig=True)
        events = [{"tick": 100 + i, "aktion": "gehen", "message": "m" * 300,
                   "received": "r" * 300, "sagen": "s" * 300, "merk": "k" * 300}
                  for i in range(60)]
        text, id_map = CM.build_memory_input(self.mind, self.cm, 100, events, 0.0, pos=(0.0, 0.0))
        self.assertLessEqual(len(text), 10500)
        self.assertLessEqual(len(id_map), 16)
        self.assertEqual(text.count("- Tick "), 40)

    def test_memory_prompt_and_schema(self):
        for k in ("stand", "ereignisse", "entwicklungen", "entscheidungen", "aufgaben", "fakten",
                  "remarkable_neu", "zusammenfassen", "veraltet", "beziehungen"):
            self.assertIn(k, B.HANDOFF_SCHEMA["required"])
            self.assertIn(k, B.MEMORY_PROMPT)
        self.assertIn("JSON", B.MEMORY_PROMPT)
        self.assertEqual(B.HANDOFF_SCHEMA["properties"]["zusammenfassen"]["items"]["properties"]["aus"]["items"]["type"], "integer")


if __name__ == "__main__":
    unittest.main(verbosity=2)
