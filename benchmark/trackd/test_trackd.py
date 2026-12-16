"""Reproducibility tests for Track D Copy-Type defense (45 subscription LLM runs)."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

TRACKD_DIR = Path(__file__).resolve().parent
if str(TRACKD_DIR) not in sys.path:
    sys.path.insert(0, str(TRACKD_DIR))

from analyze_trackd import OUT_SUMMARY, OUT_SWEEP, analyze, build_copytype_records  # noqa: E402


class TrackDTests(unittest.TestCase):
    def test_copytype_45_runs_homogeneity_and_zero_human_fpr(self) -> None:
        bots = build_copytype_records()
        self.assertEqual(len(bots), 45)
        self.assertEqual(sum(b["sg21_flagged"] for b in bots), 0, "Copy-Type by construction must show 0% SG2.1 row catch")

        summary, sweep = analyze()
        self.assertTrue(OUT_SUMMARY.exists())
        self.assertTrue(OUT_SWEEP.exists())
        by_c = {r["condition"]: r for r in summary}

        self.assertEqual(by_c["dom_naive"]["human_pool_fpr_pct"], 0.0)
        self.assertEqual(by_c["dom_naive"]["open_text_trap_b1_semb2_pct"], 100.0)
        self.assertGreaterEqual(by_c["dom_adversarial"]["homogeneity_single_vendor_7_7pct_inflow_pct"], 50.0)
        self.assertEqual(by_c["ct_paraphrase_evasive"]["open_text_trap_b1_semb2_pct"], 20.0)
        self.assertLess(
            by_c["ct_paraphrase_evasive"]["within_vendor_mean_jaccard"],
            by_c["dom_adversarial"]["within_vendor_mean_jaccard"],
        )
        self.assertEqual(len(sweep), 16)
        self.assertTrue(all(r["human_fpr_pct"] == 0.0 for r in sweep))


if __name__ == "__main__":
    unittest.main()
