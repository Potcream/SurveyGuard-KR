"""Deterministic unit tests for LIT-R3 Clopper-Pearson x Altman-Bland PPV bounds and strategy coverage."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from literature_synthesis_and_ppv import (  # noqa: E402
    OUT_PPV_CSV,
    OUT_REAL21_CSV,
    OUT_STRATEGY_CSV,
    altman_bland_ppv,
    clopper_pearson_zero_fp_upper,
    min_zero_fp_n_for_target_ppv,
    run_lit_r3,
)


class LiteratureSynthesisAndPpvTests(unittest.TestCase):
    def test_exact_clopper_pearson_and_min_sample_size_identities(self) -> None:
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(2) * 100.0, 77.64, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(5) * 100.0, 45.07, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(13) * 100.0, 20.58, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(19) * 100.0, 14.59, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(21) * 100.0, 13.29, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(30) * 100.0, 9.50, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(60) * 100.0, 4.87, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(100) * 100.0, 2.95, places=2)

        # Verify exact minimum stratum sample sizes for worst-case 95%-CI PPV >= 50% under ideal 100% recall
        n5_ideal = min_zero_fp_n_for_target_ppv(0.05, 1.0, 0.50)
        n1_ideal = min_zero_fp_n_for_target_ppv(0.01, 1.0, 0.50)
        self.assertEqual(n5_ideal, 56)
        self.assertEqual(n1_ideal, 296)

        # Verify n-1 fails PPV>=50% and n achieves PPV>=50%
        ppv_below, _, _ = altman_bland_ppv(0.05, 1.0, clopper_pearson_zero_fp_upper(n5_ideal - 1))
        ppv_at, _, _ = altman_bland_ppv(0.05, 1.0, clopper_pearson_zero_fp_upper(n5_ideal))
        self.assertLess(ppv_below, 0.50)
        self.assertGreaterEqual(ppv_at, 0.50)

        # Verify n=21 real cumulative pilot worst-case 95%-CI PPV remains < 30% at 5% contamination even at 100% recall
        ppv_n21_5pct, _, _ = altman_bland_ppv(0.05, 1.0, clopper_pearson_zero_fp_upper(21))
        self.assertLess(ppv_n21_5pct, 0.30)

    def test_real21_cumulative_sg21_zero_natural_fpr_clamp_and_cf_lit4_rejection(self) -> None:
        res = run_lit_r3()
        self.assertTrue(OUT_REAL21_CSV.exists())
        by_s = {r["stratum"]: r for r in res["real21_rows"]}

        # Cumulative Q1 natural typing represents 21 unique respondents across strata (13 iPhone + 3 PC + 5 Android)
        q1_natural = [
            r for r in res["real21_rows"]
            if r["task"] == "Q1_natural" and r["stratum"] != "ios_iphone_max_bound"
        ]
        self.assertEqual(sum(r["n_represented"] for r in q1_natural), 21)
        self.assertTrue(all(r["sg21_cand_flagged"] == 0 for r in res["real21_rows"] if r["task"].startswith("Q1")))
        self.assertTrue(all(r["sg2_token_valid"] for r in res["real21_rows"]))

        # Verify 12/17 independent Android additions (50s=508bp, 60plus Cheonjiin=756bp) and overflow clamp -> 999
        self.assertEqual(by_s["android_50s_unknown_indep"]["sg2_token_ime_bp_clamped"], 508)
        self.assertEqual(by_s["android_60plus_cheonjiin_indep"]["sg2_token_ime_bp_clamped"], 756)
        self.assertEqual(by_s["editing_overflow_clamp_probe"]["sg2_token_ime_bp_clamped"], 999)

        # Verify Q2 cumulative 21/21 detection (20 paste event + 1 clipboard panel)
        self.assertEqual(by_s["q2_paste_event_20_of_21"]["sg21_bulk_paste"], 1)
        self.assertEqual(by_s["q2_clipboard_panel_1_of_21"]["sg21_bulk_paste"], 1)

        # CF_LIT4: Symmetric/upper cutoff (>500 bp) falsely flags 100% (2/2) of 12/17 50s/60+ Android peers -> REJECTED
        self.assertEqual(by_s["android_50s_unknown_indep"]["cf_lit4_upper_500bp_flagged"], 1)
        self.assertEqual(by_s["android_60plus_cheonjiin_indep"]["cf_lit4_upper_500bp_flagged"], 1)

        with OUT_REAL21_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_real21 = list(csv.DictReader(fh))
        self.assertEqual(len(disk_real21), len(res["real21_rows"]))
        for d, g in zip(disk_real21, res["real21_rows"]):
            self.assertEqual(d["stratum"], g["stratum"])
            self.assertEqual(int(d["sg2_token_ime_bp_clamped"]), g["sg2_token_ime_bp_clamped"])
            self.assertEqual(int(d["sg21_cand_flagged"]), g["sg21_cand_flagged"])
            self.assertEqual(int(d["cf_lit4_upper_500bp_flagged"]), g["cf_lit4_upper_500bp_flagged"])

    def test_csv_artifacts_reproduce_and_cover_all_families(self) -> None:
        res = run_lit_r3()
        self.assertTrue(OUT_PPV_CSV.exists())
        self.assertTrue(OUT_STRATEGY_CSV.exists())
        self.assertTrue(OUT_REAL21_CSV.exists())

        with OUT_PPV_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_ppv = list(csv.DictReader(fh))
        with OUT_STRATEGY_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_strat = list(csv.DictReader(fh))

        self.assertEqual(len(disk_ppv), len(res["ppv_rows"]))
        self.assertEqual(len(disk_strat), len(res["strategy_rows"]))
        self.assertEqual(len(disk_strat), 11)
        self.assertTrue(all(r["auto_exclusion_justified"] == "False" for r in disk_ppv))

        statuses = {r["status"] for r in disk_strat}
        self.assertEqual(
            statuses,
            {
                "implemented_verified",
                "exploratory_diagnostic_only",
                "organizational_entrance_control",
                "intentionally_excluded_zero_pii_or_bias",
                "dataset_reference_boundary",
            },
        )
        # Ensure disk values match in-memory computations deterministically
        for d, g in zip(disk_ppv, res["ppv_rows"]):
            self.assertEqual(int(d["zero_fp_human_n"]), g["zero_fp_human_n"])
            self.assertEqual(float(d["worst95_ppv_pct"]), g["worst95_ppv_pct"])
            self.assertEqual(int(d["n_min_zero_fp_for_ppv50"]), g["n_min_zero_fp_for_ppv50"])


if __name__ == "__main__":
    unittest.main()
