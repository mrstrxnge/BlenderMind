"""Semantic regression checks for the streaming and batched comparison paths."""
import json
from pathlib import Path
import tempfile
import unittest

from agent import cognitionreport, contextaudit, memorypolicy, runsummary, similarity


class MemoryPerformanceTests(unittest.TestCase):
    def test_shortcut_matches_full_scores_including_nondefault_thresholds(self):
        texts = ["", "!!!", "ich", "ich bin", "heute Morgen", "Die Mühle ist hoch",
                 "Die Mühle ist nicht hoch", "Ich mag den Wald", "Ich mochte den Wald",
                 "Am Bach 2 Bäume", "Am Bach 3 Bäume", "AM BACH 2 BÄUME", "Bach"]
        for threshold in (0., .45, .70, 1.1):
            for x in texts:
                for y in texts:
                    a, b = similarity.Claim(x), similarity.Claim(y)
                    full = similarity.compare_claims(x,y,jaccard_min=threshold)
                    score = similarity.near_score(a,b,threshold,.8)
                    fast = similarity.compare_prepared(a,b,jaccard_min=threshold,similar_only=True)
                    self.assertEqual(full["similar"], score is not None)
                    self.assertEqual(fast, full if full["similar"] else None)
                    if score is not None:
                        self.assertEqual(round(score,3),full["jaccard"])

    def test_exact_is_not_always_lexically_similar(self):
        texts = ["!!!", "!!!", "ich", "Ich", "Am Bach stehen 2 Bäume",
                 "Am Bach stehen 3 Bäume", "Der Wald rauscht", "Der Wald rauscht."]
        data = runsummary.duplicate_analysis([dict(text=t) for t in texts])
        self.assertEqual(data["pairs"],28)
        self.assertEqual(data["exact_duplicate_pairs"],2)
        self.assertEqual(data["same_claim_pairs"],1)
        self.assertEqual(data["conflict_reasons"]["numbers"],1)
        self.assertEqual(data["entries_with_any_near_duplicate"],4)
        self.assertEqual(data["mergeable_entries"],6)

    def test_history_tail_excludes_superseded_and_honors_order(self):
        row = dict(text="Am See",origin="hypothesis",epistemic_status="hypothesized")
        entries = [dict(row,id=1),dict(row,id=2),None,dict(row,id=3,superseded_by=5)]
        for source in (entries,iter(entries)):
            result = memorypolicy.decide(row,source,max_compare=1)
            self.assertEqual(result["target"]["id"],2)
            self.assertEqual(result["compared"],1)

    def test_audit_late_section_and_missing_channel(self):
        rows = [dict(total_tokens_est=10,section_tokens_est={"a":4}),
                dict(total_tokens_est=20,section_tokens_est={"b":4}),{}]
        summary = contextaudit.summarize(iter(rows))
        self.assertEqual(summary["section_tokens_est"]["b"]["n"],3)
        self.assertEqual(summary["section_share_pct_est"]["b"]["max"],20.)
        self.assertEqual(summary["section_share_pct_est"]["a"]["median"],0.)
        self.assertEqual(contextaudit.summarize(iter([])),{"n":0})

    def test_stream_preserves_zero_and_error_conventions(self):
        with tempfile.TemporaryDirectory() as d:
            rows = [dict(quelle="queue",prompt_tokens=0,latency_s=0),
                    dict(quelle="modell",prompt_tokens=10,state_text="Mühle",
                         action=dict(sagen="Ja"),llm_fehler="timeout",llm_fehler_art="timeout")]
            path = Path(d)/"log.jsonl"
            path.write_text("[]\n" + "\n".join(map(json.dumps,rows)) + "\n{",encoding="utf-8")
            self.assertEqual(runsummary.read_jsonl(path), rows)
            summary = runsummary.build_run_summary(d)
            report = cognitionreport.analyze_run(d)
            self.assertEqual(summary["tokens"]["prompt_tokens"]["median"],5.)
            self.assertEqual(report["prompt_tokens_median_max"],[10,10])
            self.assertEqual(report["state_text_chars_median_max"],[5,5])
            self.assertEqual(summary["ticks"]["llm_fehler_by_class"],{"timeout":1})
            self.assertEqual(report["errors"],1)

    def test_exact_trigram_masks_and_large_vocabulary_fallback(self):
        index = similarity.TrigramIndex()
        texts = ["", "!!!", "Mühle", "MÜHLE", "I", "Spuren am Brunnen", "Spuren im Brunnen"]
        claims = [similarity.Claim(t) for t in texts]
        for a in claims:
            for b in claims:
                self.assertEqual(index.cosine(a,b), similarity.trigram_cosine(a.raw,b.raw))
        # More than 4,096 distinct trigrams force the full-set path mid-pair.
        import itertools
        large = " ".join("".join(p) for p in itertools.product("abcdefghijklmnopq",repeat=3))
        other = similarity.Claim(large)
        for a, b in ((claims[-1],other), (other,other), (claims[-2],claims[-1])):
            self.assertEqual(index.cosine(a,b), similarity.trigram_cosine(a.raw,b.raw))
        self.assertIsNone(index.positions)
        self.assertFalse(index.masks)
