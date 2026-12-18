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
    OUT_REAL25_CSV,
    OUT_REAL26_CSV,
    OUT_REAL30_CSV,
    OUT_STRATEGY_CSV,
    altman_bland_ppv,
    clopper_pearson_zero_fp_upper,
    min_zero_fp_n_for_target_ppv,
    run_lit_r3,
)


class LiteratureSynthesisAndPpvTests(unittest.TestCase):
    def test_exact_clopper_pearson_and_min_sample_size_identities(self) -> None:
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(2) * 100.0, 77.64, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(4) * 100.0, 52.71, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(5) * 100.0, 45.07, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(6) * 100.0, 39.30, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(7) * 100.0, 34.82, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(8) * 100.0, 31.23, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(9) * 100.0, 28.31, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(10) * 100.0, 25.89, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(13) * 100.0, 20.58, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(15) * 100.0, 18.10, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(17) * 100.0, 16.16, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(19) * 100.0, 14.59, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(21) * 100.0, 13.29, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(22) * 100.0, 12.73, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(23) * 100.0, 12.21, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(25) * 100.0, 11.29, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(26) * 100.0, 10.88, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(27) * 100.0, 10.50, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(29) * 100.0, 9.81, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(30) * 100.0, 9.50, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(59) * 100.0, 4.95, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(60) * 100.0, 4.87, places=2)
        self.assertLessEqual(clopper_pearson_zero_fp_upper(59) * 100.0, 5.0)
        self.assertGreater(clopper_pearson_zero_fp_upper(58) * 100.0, 5.0)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(100) * 100.0, 2.95, places=2)

        # Verify n=25 cumulative pilot worst-case 95%-CI PPV at 5% contamination remains < 35% (< 50%)
        ppv_n25_5pct, _, _ = altman_bland_ppv(0.05, 1.0, clopper_pearson_zero_fp_upper(25))
        self.assertAlmostEqual(ppv_n25_5pct * 100.0, 31.79, places=2)
        self.assertLess(ppv_n25_5pct, 0.35)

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

        # Verify 12/17am snapshot n=21 worst-case 95%-CI PPV remains < 30% at 5% contamination even at 100% recall
        ppv_n21_5pct, _, _ = altman_bland_ppv(0.05, 1.0, clopper_pearson_zero_fp_upper(21))
        self.assertLess(ppv_n21_5pct, 0.30)

    def test_real21_cumulative_sg21_zero_natural_fpr_clamp_and_cf_lit4_rejection(self) -> None:
        res = run_lit_r3()
        self.assertTrue(OUT_REAL21_CSV.exists())
        by_s = {r["stratum"]: r for r in res["real21_rows"]}

        # 12/17am snapshot Q1 natural typing represents 21 responses across strata (18 indep + 3 self: 13 iPhone + 3 PC + 5 Android)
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

        # Verify 12/17am snapshot Q2 21/21 detection (20 paste event + 1 clipboard panel)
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

    def test_real25_cumulative_audit_age_edit_tail_ios_voice_and_cf_lit5(self) -> None:
        res = run_lit_r3()
        self.assertTrue(OUT_REAL25_CSV.exists())
        by_s = {r["stratum"]: r for r in res["real25_rows"]}

        # Cumulative Q1 natural typing represents 25 responses (n_indep=22 + 3 self: 15 iPhone + 3 PC + 7 Android)
        q1_natural = [
            r for r in res["real25_rows"]
            if r["task"] == "Q1_natural" and r["stratum"] != "ios_iphone_max_bound"
        ]
        self.assertEqual(sum(r["n_represented"] for r in q1_natural), 25)
        self.assertTrue(all(r["sg21_cand_flagged"] == 0 for r in res["real25_rows"] if r["task"].startswith("Q1")))
        self.assertTrue(all(r["sg2_token_valid"] for r in res["real25_rows"]))

        # Verify Q2 cumulative 25/25 detection (22 paste events + 1 kd=0 panel + 2 Android kd=1 panels caught via IME=0)
        q2_rows = [r for r in res["real25_rows"] if r["task"] == "Q2_paste"]
        self.assertEqual(sum(r["n_represented"] for r in q2_rows), 25)
        self.assertTrue(all(r["sg21_cand_flagged"] == 1 for r in q2_rows))
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_2_of_25"]["sg21_bulk_paste"], 0)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_2_of_25"]["sg21_cand_flagged"], 1)

        # 30s independent Android Q3 editing tails (643 bp, 750 bp) pass SG2.1-cand while failing CF_LIT4 (>500 bp)
        self.assertEqual(by_s["q3_android_30s_cheonjiin_edit_tail_row6"]["sg21_cand_flagged"], 0)
        self.assertEqual(by_s["q3_android_30s_cheonjiin_edit_tail_row6"]["cf_lit4_upper_500bp_flagged"], 1)
        self.assertEqual(by_s["q3_android_30s_unknown_edit_tail_row8"]["sg21_cand_flagged"], 0)
        self.assertEqual(by_s["q3_android_30s_unknown_edit_tail_row8"]["cf_lit4_upper_500bp_flagged"], 1)

        # External iOS streaming voice rows emit diag_chunk_dictation=1 & SG2.1 flag, while naive chunk exemption fails R2 spoof check
        for sname in ("q3_ios_30s_voice_stream_indep_row7", "q3_ios_30s_voice_stream_indep_row9"):
            self.assertEqual(by_s[sname]["diag_chunk_dictation"], 1)
            self.assertEqual(by_s[sname]["sg21_cand_flagged"], 1)
            self.assertEqual(by_s[sname]["cf_lit5_naive_chunk_exempt_flag"], 0)
        self.assertEqual(by_s["r2_atk_t4c_multichunk_spoof_probe"]["diag_chunk_dictation"], 1)
        self.assertEqual(by_s["r2_atk_t4c_multichunk_spoof_probe"]["sg21_cand_flagged"], 1)
        self.assertEqual(by_s["r2_atk_t4c_multichunk_spoof_probe"]["cf_lit5_naive_chunk_exempt_flag"], 0)

        with OUT_REAL25_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_real25 = list(csv.DictReader(fh))
        self.assertEqual(len(disk_real25), len(res["real25_rows"]))
        for d, g in zip(disk_real25, res["real25_rows"]):
            self.assertEqual(d["stratum"], g["stratum"])
            self.assertEqual(int(d["sg21_cand_flagged"]), g["sg21_cand_flagged"])
            self.assertEqual(int(d["diag_chunk_dictation"]), g["diag_chunk_dictation"])
            self.assertEqual(int(d["cf_lit5_naive_chunk_exempt_flag"]), g["cf_lit5_naive_chunk_exempt_flag"])

    def test_real26_cumulative_audit_adds_1218_android_qwerty_with_zero_natural_fp(self) -> None:
        res = run_lit_r3()
        self.assertTrue(OUT_REAL26_CSV.exists())
        by_s = {r["stratum"]: r for r in res["real26_rows"]}

        # Cumulative Q1 natural typing represents 26 responses (n_indep=23 + 3 self: 15 iPhone + 3 PC + 8 Android)
        q1_natural = [
            r for r in res["real26_rows"]
            if r["task"] == "Q1_natural" and r["stratum"] != "ios_iphone_max_bound"
        ]
        self.assertEqual(sum(r["n_represented"] for r in q1_natural), 26)
        self.assertTrue(all(r["sg21_cand_flagged"] == 0 for r in res["real26_rows"] if r["task"].startswith("Q1")))
        self.assertTrue(all(r["sg2_token_valid"] for r in res["real26_rows"]))

        # Verify 12/18 Android 30s 2beolsik QWERTY Q1 (618 bp) & Q3 (530 bp) pass SG2.1-cand while triggering CF_LIT4 (>500 bp)
        self.assertEqual(by_s["android_30s_qwerty_indep_1218_row9"]["sg21_cand_flagged"], 0)
        self.assertEqual(by_s["android_30s_qwerty_indep_1218_row9"]["cf_lit4_upper_500bp_flagged"], 1)
        self.assertEqual(by_s["q3_android_30s_qwerty_edit_tail_1218_row9"]["sg21_cand_flagged"], 0)
        self.assertEqual(by_s["q3_android_30s_qwerty_edit_tail_1218_row9"]["cf_lit4_upper_500bp_flagged"], 1)

        # Verify Q2 cumulative 26/26 detection
        q2_rows = [r for r in res["real26_rows"] if r["task"] == "Q2_paste"]
        self.assertEqual(sum(r["n_represented"] for r in q2_rows), 26)
        self.assertTrue(all(r["sg21_cand_flagged"] == 1 for r in q2_rows))

        with OUT_REAL26_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_real26 = list(csv.DictReader(fh))
        self.assertEqual(len(disk_real26), len(res["real26_rows"]))
        for d, g in zip(disk_real26, res["real26_rows"]):
            self.assertEqual(d["stratum"], g["stratum"])
            self.assertEqual(int(d["sg21_cand_flagged"]), g["sg21_cand_flagged"])
            self.assertEqual(int(d["cf_lit4_upper_500bp_flagged"]), g["cf_lit4_upper_500bp_flagged"])

    def test_real30_cumulative_audit_and_bulk_kd_sweep(self) -> None:
        res = run_lit_r3()
        self.assertTrue(OUT_REAL30_CSV.exists())
        by_s = {r["stratum"]: r for r in res["real30_rows"]}

        q1_natural = [
            r for r in res["real30_rows"]
            if r["task"] == "Q1_natural" and r["stratum"] != "ios_iphone_max_bound"
        ]
        self.assertEqual(sum(r["n_represented"] for r in q1_natural), 30)
        self.assertTrue(all(r["sg21_cand_flagged"] == 0 for r in q1_natural))
        self.assertTrue(all(r["sg21_r30_cand_kd_le2_flagged"] == 0 for r in q1_natural))

        q2_rows = [r for r in res["real30_rows"] if r["task"] == "Q2_paste"]
        self.assertEqual(sum(r["n_represented"] for r in q2_rows), 30)
        self.assertTrue(all(r["sg21_cand_flagged"] == 1 for r in q2_rows))
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_3_of_30"]["date"], "2026-12-17~18")
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_3_of_30"]["sg21_bulk_paste"], 1)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_3_of_30"]["sg21_r30_bulk_kd0_hist"], 0)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd2_1_of_30_r30"]["sg21_bulk_paste"], 1)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd2_1_of_30_r30"]["sg21_r30_bulk_kd0_hist"], 0)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd2_1_of_30_r30"]["sg21_r30_bulk_kd_le2"], 1)

        with OUT_REAL30_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_real30 = list(csv.DictReader(fh))
        self.assertEqual(len(disk_real30), len(res["real30_rows"]))
        for d, g in zip(disk_real30, res["real30_rows"]):
            self.assertEqual(d["stratum"], g["stratum"])
            self.assertEqual(int(d["sg21_r30_bulk_kd_le2"]), g["sg21_r30_bulk_kd_le2"])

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
        n7_ppv = [r for r in disk_ppv if r["stratum_label"] == "real_android_total_1217_or_indep_1218_evening_n7"]
        self.assertEqual(len(n7_ppv), 16)
        self.assertTrue(all(r["zero_fp_human_n"] == "7" and r["fpr_95_upper_pct"] == "34.82" for r in n7_ppv))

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
