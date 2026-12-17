"""Deterministic unit tests for LIT-R2 closed-ended psychometrics & profile collapse diagnostics."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from closed_ended_psychometrics import (  # noqa: E402
    BG_CARDINALITIES,
    OUT_CF_CSV,
    OUT_INFLOW_CSV,
    OUT_TIER_CSV,
    analyze_closed_ended_profile_homogeneity,
    load_measured_tiers,
    run_lit_r2,
)


class ClosedEndedPsychometricsTests(unittest.TestCase):
    def test_background_item_cardinality_excludes_outcome_and_loads_479_runs(self) -> None:
        self.assertEqual(len(BG_CARDINALITIES), 9)
        self.assertEqual(math.prod(BG_CARDINALITIES), 46656)
        tiers = load_measured_tiers()
        counts = {name: len(rows) for name, rows in tiers}
        self.assertEqual(
            counts,
            {
                "tier1_local_0.5b": 120,
                "tier2_sub_text": 120,
                "tier3_sub_browser": 120,
                "m3_defense_browser": 119,
            },
        )
        self.assertEqual(sum(counts.values()), 479)

    def test_counterfactual_rejections_and_csv_deterministic_parity(self) -> None:
        res = run_lit_r2()
        for p in (OUT_TIER_CSV, OUT_CF_CSV, OUT_INFLOW_CSV):
            self.assertTrue(p.exists(), f"Missing generated CSV: {p}")

        by_cf = {r["check_id"]: r for r in res["counterfactuals"]}
        # CF_LIT1: Row-level IRV and option-1 share must fail due to high false positives
        self.assertGreaterEqual(by_cf["CF_LIT1_row_irv_le_085_habitual60"]["flagged_pct"], 50.0)
        self.assertGreaterEqual(by_cf["CF_LIT1_row_opt1_ge_055_habitual60"]["flagged_pct"], 40.0)
        self.assertGreater(by_cf["CF_LIT1_row_irv_le_085_realistic120"]["flagged_pct"], 30.0)
        self.assertGreater(by_cf["CF_LIT1_row_opt1_ge_055_realistic120"]["flagged_pct"], 5.0)

        # CF_LIT2: Low-cardinality 6-item Likert collides at 100% unless guarded off
        self.assertEqual(by_cf["CF_LIT2_likert6_unguarded_clean34"]["n_rows"], 34)
        self.assertEqual(by_cf["CF_LIT2_likert6_unguarded_clean34"]["flagged_pct"], 100.0)
        self.assertTrue(by_cf["CF_LIT2_likert6_guarded_clean34"]["gated_off"])
        self.assertEqual(by_cf["CF_LIT2_likert6_guarded_clean34"]["flagged_pct"], 0.0)

        # CF_LIT3: Unidirectional Likert ceiling skew still risks collision even at 5^9 space
        self.assertFalse(by_cf["CF_LIT3_likert9_ceiling_skew60"]["gated_off"])
        self.assertGreater(by_cf["CF_LIT3_likert9_ceiling_skew60"]["flagged_pct"], 0.0)

        # BG9 non-outcome heterogeneous items maintain 0.0% FPR on standalone synthetic pools
        self.assertFalse(by_cf["BG9_guarded_synthetic_realistic120"]["gated_off"])
        self.assertEqual(by_cf["BG9_guarded_synthetic_realistic120"]["flagged_pct"], 0.0)
        self.assertEqual(by_cf["BG9_guarded_habitual60_skew_check"]["flagged_pct"], 0.0)

        by_tier = {(r["tier"], r["model_scope"]): r for r in res["tiers"]}
        ref = by_tier[("synthetic_realistic_ref_120", "ALL_SYNTHETIC_REF")]
        t2 = by_tier[("tier2_sub_text", "ALL_MODELS")]
        t3 = by_tier[("tier3_sub_browser", "ALL_MODELS")]
        m3 = by_tier[("m3_defense_browser", "ALL_MODELS")]
        self.assertGreater(ref["mean_norm_entropy"], 0.90)
        self.assertLess(t2["mean_norm_entropy"], 0.50)
        self.assertLess(t3["mean_norm_entropy"], 0.50)
        self.assertLess(m3["mean_norm_entropy"], 0.50)
        self.assertEqual(t2["legacy_detect_any_pct"], 8.33)
        self.assertGreaterEqual(t2["gated_bg9_profile_collapse_pct"], 95.0)
        self.assertGreaterEqual(t3["gated_bg9_profile_collapse_pct"], 95.0)
        self.assertGreaterEqual(m3["gated_bg9_profile_collapse_pct"], 95.0)

        # Check near-neighbor spillover bound in inflow sweep (<= 1.67% on 60-row pool)
        self.assertTrue(all(r["synth_ref_fpr_pct"] <= 1.67 for r in res["inflows"]))

        # Verify disk CSV parity
        with OUT_CF_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_cf = list(csv.DictReader(fh))
        self.assertEqual(len(disk_cf), len(res["counterfactuals"]))
        for d, g in zip(disk_cf, res["counterfactuals"]):
            self.assertEqual(d["check_id"], g["check_id"])
            self.assertEqual(float(d["flagged_pct"]), g["flagged_pct"])

    def test_cardinality_gate_disables_short_batteries(self) -> None:
        short = analyze_closed_ended_profile_homogeneity([[1, 2, 3]] * 10, (4, 4, 4))
        self.assertTrue(short["gated_off_low_cardinality"])
        self.assertTrue(all(r["profile_homogeneity_flagged"] == 0 for r in short["rows"]))


if __name__ == "__main__":
    unittest.main()
