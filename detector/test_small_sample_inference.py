"""Deterministic unit tests for SS-R3 / SS-R3R 5-guardrail small-sample inference module."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from small_sample_inference import (  # noqa: E402
    LOCKED_N25_RECORDS,
    LOCKED_N26_RECORDS,
    LOCKED_N30_RECORDS,
    OUT_CF_MODELS_CSV,
    OUT_POSTERIOR_CSV,
    OUT_SENS_CSV,
    OUT_TRUNC_SENS_CSV,
    OUT_UNKNOWN_PI_CSV,
    compute_empirical_ime_cu_kd_ratios,
    compute_hangul_automata_min_strokes,
    run_ss_r3,
)


class SmallSampleInferenceTests(unittest.TestCase):
    def test_automata_min_strokes_vary_with_syllable_structure_and_r16_breaks_fixed_350(self) -> None:
        cv_only = compute_hangul_automata_min_strokes("그니시")
        heavy = compute_hangul_automata_min_strokes("괜찮다")
        max_fin = compute_hangul_automata_min_strokes("닭값")

        self.assertEqual(cv_only["rate_2b"], 2.0)
        self.assertEqual(cv_only["rate_cji"], 2.0)  # strictly below legacy fixed 3.50
        self.assertEqual(cv_only["rate_moa"], 1.0)
        self.assertGreater(heavy["rate_2b"], cv_only["rate_2b"])
        self.assertGreater(heavy["rate_cji"], cv_only["rate_cji"])
        self.assertGreater(heavy["rate_moa"], cv_only["rate_moa"])
        self.assertEqual(max_fin["rate_2b"], 4.0)

        # Verify cu != keystroke empirical IME ratios (all strictly below 1.0)
        eta = compute_empirical_ime_cu_kd_ratios()
        self.assertLess(eta["windows_2beolsik"]["cu_to_kd_ratio"], 1.0)
        self.assertLess(eta["android_cheonjiin_all"]["cu_to_kd_ratio"], 1.0)
        self.assertLess(eta["android_moakey_self"]["cu_to_kd_ratio"], 1.0)

    def test_locked_n26_preserves_n25_and_adds_r26_android_qwerty(self) -> None:
        self.assertEqual(len(LOCKED_N25_RECORDS), 25)
        self.assertEqual(len(LOCKED_N26_RECORDS), 26)
        self.assertEqual(sum(1 for r in LOCKED_N26_RECORDS if r["is_self"] == 0), 23)
        self.assertEqual(sum(1 for r in LOCKED_N26_RECORDS if r["os"] == "android"), 8)
        self.assertEqual(sum(1 for r in LOCKED_N26_RECORDS if r["os"] == "android" and r["is_self"] == 0), 5)
        r26 = LOCKED_N26_RECORDS[-1]
        self.assertEqual(r26["obs_id"], "R26")
        self.assertEqual(r26["effective_layout"], "2beolsik_qwerty")
        self.assertEqual((r26["L"], r26["cu"], r26["kd"]), (11, 68, 78))

    def test_locked_n30_preserves_n26_and_adds_r27_to_r30(self) -> None:
        self.assertEqual(len(LOCKED_N26_RECORDS), 26)
        self.assertEqual(len(LOCKED_N30_RECORDS), 30)
        self.assertEqual(sum(1 for r in LOCKED_N30_RECORDS if r["is_self"] == 0), 27)
        self.assertEqual(sum(1 for r in LOCKED_N30_RECORDS if r["os"] == "ios"), 17)
        self.assertEqual(sum(1 for r in LOCKED_N30_RECORDS if r["os"] == "android"), 10)
        self.assertEqual(sum(1 for r in LOCKED_N30_RECORDS if r["os"] == "android" and r["is_self"] == 0), 7)
        self.assertEqual([r["obs_id"] for r in LOCKED_N30_RECORDS[-4:]], ["R27", "R28", "R29", "R30"])
        self.assertEqual(LOCKED_N30_RECORDS[-3]["effective_layout"], "cheonjiin")
        self.assertEqual(LOCKED_N30_RECORDS[-1]["effective_layout"], "unknown_android")

    def test_locked_n25_five_guardrails_truncation_sensitivity_and_unknown_pi_grid(self) -> None:
        self.assertEqual(len(LOCKED_N25_RECORDS), 25)
        self.assertEqual(sum(1 for r in LOCKED_N25_RECORDS if r["is_self"] == 0), 22)
        self.assertEqual(sum(1 for r in LOCKED_N25_RECORDS if r["os"] == "ios"), 15)
        self.assertEqual(sum(1 for r in LOCKED_N25_RECORDS if r["os"] == "android"), 7)
        self.assertEqual(sum(1 for r in LOCKED_N25_RECORDS if r["os"] == "windows"), 3)

        res = run_ss_r3()
        for path in (OUT_POSTERIOR_CSV, OUT_CF_MODELS_CSV, OUT_SENS_CSV, OUT_TRUNC_SENS_CSV, OUT_UNKNOWN_PI_CSV):
            self.assertTrue(path.exists(), f"Missing {path}")

        by_cf = {r["counterfactual_id"]: r for r in res["counterfactual_rows"]}
        # (a) Structural zero separation avoids negative naive pooled quantile
        self.assertLess(by_cf["CF_SS3a_naive_pooled_ios_plus_nonios_gaussian"]["cf_flawed_val"], 0.0)
        self.assertGreater(by_cf["CF_SS3a_naive_pooled_ios_plus_nonios_gaussian"]["baseline_or_offset_val"], 200.0)

        # (b.1) Raw partial pooling induces >100bp upward shrinkage on MoaKey; IME-calibrated Q05 <= 114.3bp
        self.assertGreater(by_cf["CF_SS3b_raw_partial_pooling_moakey_upward_shrinkage"]["distortion_delta"], 100.0)
        moa_post = next(
            r for r in res["posterior_rows"]
            if r["stratum"] == "moakey" and r["analysis_mode"] == "audit_incl_self_n1"
        )
        self.assertLessEqual(moa_post["nb_L15_q05_bp"], 114.3)
        self.assertLess(moa_post["unclamped_L15_q05_bp"], moa_post["nb_L15_q05_bp"])

        # (b.2-3) Fixed 3.50 fails R16 (330.8bp) with negative residual & zero-clamping crushes lower tail vs T4 unclamped
        cji_trunc = {
            r["regime"]: r
            for r in res["truncation_rows"]
            if r["stratum"] == "cheonjiin" and r["include_self_exp"] is True and r["complexity_profile"] == "pure_cv_delta0"
        }
        self.assertGreaterEqual(cji_trunc["T1_fixed_const"]["neg_residual_count"], 1)
        self.assertLess(cji_trunc["T1_fixed_const"]["min_signed_residual_bp"], 0.0)
        self.assertGreaterEqual(cji_trunc["T2_struct_uncal"]["neg_residual_count"], 1)
        self.assertEqual(cji_trunc["T3_struct_ime_cal"]["neg_residual_count"], 0)
        self.assertGreater(cji_trunc["T1_fixed_const"]["q05_minus_unclamped_t4_bp"], 100.0)
        self.assertLess(cji_trunc["T4_unclamped_signed_t"]["L15_q05_bp"], cji_trunc["T3_struct_ime_cal"]["L15_q05_bp"])

        # (c) Exposure model widens L=4 variance relative to L=40
        cji = next(
            r for r in res["posterior_rows"]
            if r["stratum"] == "cheonjiin" and r["include_self_exp"] is False
        )
        self.assertLessEqual(cji["nb_L4_q05_bp"], cji["nb_L40_q05_bp"])

        # (d) Researcher self-experiments drag Android mean downward
        self.assertLess(by_cf["CF_SS3d_include_researcher_self_pseudoreplication"]["distortion_delta"], -100.0)

        # (e) Unknown '잘 모름' (n=2) uses fixed sensitivity grid pi in {0.2, 0.5, 0.8} without point estimate
        grid_2b = [
            r for r in res["unknown_pi_rows"]
            if r["stratum"] == "2beolsik" and r["grid_role"] == "core_sensitivity_grid"
        ]
        self.assertEqual([r["pi_2beolsik_android_unknown"] for r in grid_2b], [0.2, 0.5, 0.8])
        self.assertEqual([r["effective_n"] for r in grid_2b], [3.4, 4.0, 4.6])
        self.assertLess(grid_2b[0]["nb_L15_q95_bp"], grid_2b[2]["nb_L15_q95_bp"])

        for path, mem_rows in (
            (OUT_POSTERIOR_CSV, res["posterior_rows"]),
            (OUT_CF_MODELS_CSV, res["counterfactual_rows"]),
            (OUT_SENS_CSV, res["sensitivity_rows"]),
            (OUT_TRUNC_SENS_CSV, res["truncation_rows"]),
            (OUT_UNKNOWN_PI_CSV, res["unknown_pi_rows"]),
        ):
            with path.open("r", encoding="utf-8", newline="") as fh:
                disk_rows = list(csv.DictReader(fh))
            self.assertEqual(len(disk_rows), len(mem_rows))
            for d, m in zip(disk_rows, mem_rows):
                for k, v in m.items():
                    self.assertEqual(d[k], str(v), f"mismatch in {path.name}: {k}")


if __name__ == "__main__":
    unittest.main()
