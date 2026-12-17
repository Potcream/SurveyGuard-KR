"""Deterministic unit tests for SS-R2 Aalto Suggestion-Bar lower-tail audit."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from suggestion_bar_tail import (  # noqa: E402
    OUT_CF_CSV,
    OUT_PRIORS_CSV,
    OUT_TAIL_CSV,
    run_ss_r2,
)


class SuggestionBarTailTests(unittest.TestCase):
    def test_csv_outputs_reproduce_deterministically_and_enforce_cf_ss2_bounds(self) -> None:
        res = run_ss_r2()
        for path in (OUT_PRIORS_CSV, OUT_TAIL_CSV, OUT_CF_CSV):
            self.assertTrue(path.exists(), f"Missing {path}")

        with OUT_TAIL_CSV.open("r", encoding="utf-8", newline="") as fh:
            disk_tail = list(csv.DictReader(fh))
        with OUT_CF_CSV.open("r", encoding="utf-8", newline="") as fh:
            disk_cf = list(csv.DictReader(fh))

        self.assertEqual(len(disk_tail), len(res["tail"]))
        self.assertEqual(len(disk_cf), 3)

        by_cf = {r["counterfactual_id"]: r for r in res["counterfactuals"]}
        base = by_cf["CF_SS2c_SG21_baseline_180bp"]
        tight = by_cf["CF_SS2a_tighten_250bp"]
        loose = by_cf["CF_SS2b_relax_100bp"]

        # Baseline preserves 0/4 real lower anchors (incl. L=2, kd=7 Android & 240bp iOS), 0% real iOS FPR, 100% CUA catch
        self.assertEqual(base["real_anchors_4_fp_cnt"], 0)
        self.assertEqual(base["real_ios_15_fpr_pct"], 0.0)
        self.assertEqual(base["trackc2_cua_spoof_128bp_catch_pct"], 100.0)
        self.assertLessEqual(base["aalto_ios_typical_L15_fpr_pct"], 1.5)

        # CF_SS2a (250bp) falsely flags real iOS R19 (240bp) and inflates Aalto SB short-answer FPR -> rejected
        self.assertGreater(tight["real_anchors_4_fp_cnt"], 0)
        self.assertGreater(tight["real_ios_15_fpr_pct"], 5.0)
        self.assertGreater(tight["aalto_ios_typical_L10_fpr_pct"], base["aalto_ios_typical_L10_fpr_pct"])

        # CF_SS2b (100bp) collapses Track C-2 spoofed keydown catch to 0% -> rejected
        self.assertEqual(loose["trackc2_cua_spoof_128bp_catch_pct"], 0.0)

        # CF_SS2c heavy SB on short answers creates elevated watch-tail above Aalto typical baseline -> documented limit
        self.assertGreater(base["heavy_sb_L6_fpr_pct"], base["aalto_ios_typical_L15_fpr_pct"])


if __name__ == "__main__":
    unittest.main()
