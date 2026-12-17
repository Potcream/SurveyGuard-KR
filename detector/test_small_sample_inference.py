"""Deterministic unit tests for SS-R3 5-guardrail small-sample inference module."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from small_sample_inference import (  # noqa: E402
    LAYOUT_OFFSETS,
    LOCKED_N25_RECORDS,
    OUT_CF_MODELS_CSV,
    OUT_POSTERIOR_CSV,
    OUT_SENS_CSV,
    compute_unknown_layout_mixture_posteriors,
    run_ss_r3,
)


class SmallSampleInferenceTests(unittest.TestCase):
    def test_locked_n25_counts_and_five_guardrails_hold(self) -> None:
        self.assertEqual(len(LOCKED_N25_RECORDS), 25)
        self.assertEqual(sum(1 for r in LOCKED_N25_RECORDS if r["is_self"] == 0), 22)
        self.assertEqual(sum(1 for r in LOCKED_N25_RECORDS if r["os"] == "ios"), 15)
        self.assertEqual(sum(1 for r in LOCKED_N25_RECORDS if r["os"] == "android"), 7)
        self.assertEqual(sum(1 for r in LOCKED_N25_RECORDS if r["os"] == "windows"), 3)

        res = run_ss_r3()
        for path in (OUT_POSTERIOR_CSV, OUT_CF_MODELS_CSV, OUT_SENS_CSV):
            self.assertTrue(path.exists(), f"Missing {path}")

        by_cf = {r["counterfactual_id"]: r for r in res["counterfactual_rows"]}
        # (a) Structural zero separation avoids negative naive pooled quantile
        self.assertLess(by_cf["CF_SS3a_naive_pooled_ios_plus_nonios_gaussian"]["cf_flawed_val"], 0.0)
        self.assertGreater(by_cf["CF_SS3a_naive_pooled_ios_plus_nonios_gaussian"]["baseline_or_offset_val"], 200.0)

        # (b) Raw partial pooling induces >100bp upward shrinkage on MoaKey; offset NB preserves <=114.3bp lower bound
        self.assertGreater(by_cf["CF_SS3b_raw_partial_pooling_moakey_upward_shrinkage"]["distortion_delta"], 100.0)
        moa_post = next(
            r for r in res["posterior_rows"]
            if r["stratum"] == "moakey" and r["analysis_mode"] == "audit_incl_self_n1"
        )
        expected_moa_floor_l15 = round(math.floor(LAYOUT_OFFSETS["moakey"] * 15) / 15.0 * 100.0, 1)
        self.assertGreaterEqual(moa_post["nb_L15_q01_bp"], expected_moa_floor_l15)
        self.assertLessEqual(moa_post["nb_L15_q05_bp"], 114.3)

        # (c) Exposure model widens L=4 variance relative to L=40 (lower Q05 floor at short L=4)
        cji = next(
            r for r in res["posterior_rows"]
            if r["stratum"] == "cheonjiin" and r["include_self_exp"] is False
        )
        self.assertLessEqual(cji["nb_L4_q05_bp"], cji["nb_L40_q05_bp"])

        # (d) Researcher self-experiments drag Android mean downward cleanly when mistakenly included
        self.assertLess(by_cf["CF_SS3d_include_researcher_self_pseudoreplication"]["distortion_delta"], -100.0)

        # (e) High-composition 50s '잘 모름' (R20 508.3bp) loads onto Cheonjiin more than short 30s R24
        mix = {m["case_id"]: m for m in compute_unknown_layout_mixture_posteriors()}
        self.assertGreater(
            mix["R20_android_50s_unknown_508bp"]["post_p_cheonjiin"],
            mix["R24_android_30s_unknown_350bp"]["post_p_cheonjiin"],
        )

        with OUT_POSTERIOR_CSV.open("r", encoding="utf-8", newline="") as fh:
            self.assertEqual(len(list(csv.DictReader(fh))), len(res["posterior_rows"]))
        with OUT_SENS_CSV.open("r", encoding="utf-8", newline="") as fh:
            self.assertEqual(len(list(csv.DictReader(fh))), 12)


if __name__ == "__main__":
    unittest.main()
