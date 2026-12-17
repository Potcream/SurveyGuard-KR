"""Deterministic tests for Round 7 (R7) cross-track multi-layer coverage matrix."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from multilayer_matrix import DEFAULT_OUT_CSV, build_multilayer_matrix  # noqa: E402


class MultiLayerMatrixTests(unittest.TestCase):
    def test_csv_matches_deterministic_generator_byte_for_byte(self) -> None:
        self.assertTrue(DEFAULT_OUT_CSV.exists(), "detector/multilayer_coverage_matrix.csv must exist")
        with DEFAULT_OUT_CSV.open("r", encoding="utf-8", newline="") as fh:
            disk_rows = list(csv.DictReader(fh))
        gen_rows = build_multilayer_matrix()
        self.assertEqual(len(disk_rows), len(gen_rows))
        for disk_r, gen_r in zip(disk_rows, gen_rows):
            self.assertEqual(disk_r["entry_id"], gen_r["entry_id"])
            for k, v in gen_r.items():
                self.assertEqual(disk_r[k], str(v), f"mismatch on {disk_r['entry_id']}.{k}")

    def test_controls_preserve_zero_fpr_while_legacy_layers_had_blindspots(self) -> None:
        rows = build_multilayer_matrix()
        controls = [r for r in rows if r["role"] == "control"]
        self.assertEqual(len(controls), 13)
        for ctrl in controls:
            for col in ("content_or_bait_pct", "sg21_cand_r5_pct"):
                if ctrl[col] != "na":
                    self.assertEqual(float(ctrl[col]), 0.0, f"non-zero control FPR on {ctrl['entry_id']}.{col}")
            if ctrl["entry_id"] != "r2_ctrl_voice_0x800_delayed_chunks" and ctrl["cohort_3gram_or_obs_pct"] != "na":
                self.assertEqual(float(ctrl["cohort_3gram_or_obs_pct"]), 0.0)

        by_id = {r["entry_id"]: r for r in rows}
        # Delayed-chunk 0x800 control lights observational chunk tag only while keeping SG2.1-cand FPR at 0.0%
        self.assertEqual(float(by_id["r2_ctrl_voice_0x800_delayed_chunks"]["sg21_cand_r5_pct"]), 0.0)
        self.assertEqual(float(by_id["r2_ctrl_voice_0x800_delayed_chunks"]["cohort_3gram_or_obs_pct"]), 100.0)
        self.assertEqual(float(by_id["tc_human_mobile_touch_kr_ime"]["sg1_gen1_pct"]), 100.0)
        self.assertEqual(float(by_id["tc2_human_ios_webkit_jamo"]["sg20_pct"]), 100.0)
        self.assertEqual(float(by_id["r5_ctrl_kbd_screenreader_switch"]["sg20_pct"]), 100.0)
        self.assertEqual(float(by_id["r5_ctrl_kbd_only_standard"]["sg20_pct"]), 100.0)

    def test_every_single_client_layer_has_blindspot_and_escape_ceilings_are_explicit(self) -> None:
        rows = build_multilayer_matrix()
        attacks = [r for r in rows if r["role"] == "attack"]
        for col in ("content_or_bait_pct", "sg1_gen1_pct", "sg20_pct", "sg21_cand_r5_pct", "cohort_3gram_or_obs_pct"):
            zero_attacks = [r["entry_id"] for r in attacks if r[col] != "na" and float(r[col]) == 0.0]
            self.assertTrue(zero_attacks, f"layer {col} unexpectedly lacks documented 0.0% blindspot")

        by_id = {r["entry_id"]: r for r in rows}
        expected_escapes = {
            "r2_atk_t3b_ios_3kd_decomposed_full_stealth": "P10_ESCAPE_IOS_3KD_STEALTH",
            "r2_atk_t4c_multichunk_delayed_0x800_spoof": "P11_ESCAPE_0X800_MULTICHUNK",
            "r5_atk_cdp_kbd_stealth_full_ime": "P12_ESCAPE_KBD_STEALTH_FULL_IME",
            "r6_atk_fitts_eased_jittered_stealth": "P13_ESCAPE_PURE_CHOICE_FITTS",
            "td_ct_paraphrase_evasive": "P7_OPENTEXT_3GRAM_0PCT_NEEDS_B4A",
        }
        for eid, gap in expected_escapes.items():
            self.assertEqual(by_id[eid]["residual_gap_code"], gap)

        # Verify SS-R5 appended real_human_audit & prior_tail_stress rows keep existing 49 control/attack rows intact
        self.assertEqual(len(rows), 52)
        self.assertEqual(by_id["ss_real25_q1_natural_indep22"]["role"], "real_human_audit")
        self.assertEqual(float(by_id["ss_real25_q1_natural_indep22"]["sg21_cand_r5_pct"]), 0.0)
        self.assertEqual(by_id["ss_real25_q1_natural_indep22"]["residual_gap_code"], "WILKS95_WALL_NEEDS_N59_PER_STRATUM")
        self.assertEqual(float(by_id["ss_real25_q3_ios_streaming_voice"]["sg21_cand_r5_pct"]), 100.0)
        self.assertEqual(by_id["ss2_ios_short_L6_heavy_suggestion_bar"]["role"], "prior_tail_stress")
        self.assertGreater(float(by_id["ss2_ios_short_L6_heavy_suggestion_bar"]["sg21_cand_r5_pct"]), 10.0)


if __name__ == "__main__":
    unittest.main()
