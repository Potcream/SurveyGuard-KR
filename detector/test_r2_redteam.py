"""Deterministic unit tests for Round 2 (R2) adversarial CUA red-team & escape boundaries."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parents[1]
MOCK_DIR = ROOT_DIR / "mock-survey"
if str(MOCK_DIR) not in sys.path:
    sys.path.insert(0, str(MOCK_DIR))
if str(ROOT_DIR / "detector") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "detector"))

from analyze_r2_redteam import analyze_r2_payload  # noqa: E402
from paradata import score_paradata_v21_candidate_row  # noqa: E402


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


class Round2CuaRedTeamTests(unittest.TestCase):
    def test_r2_summary_controls_zero_fpr_and_escape_boundaries(self) -> None:
        summary_rows = _read_csv(MOCK_DIR / "r2_redteam_summary.csv")
        cf_rows = _read_csv(MOCK_DIR / "r2_redteam_counterfactual_fpr.csv")
        by_cohort = {r["cohort"]: r for r in summary_rows}

        for ctrl in ("ctrl_ios_webkit_jamo", "ctrl_android_moakey", "ctrl_voice_0x800_delayed_chunks"):
            self.assertIn(ctrl, by_cohort)
            self.assertEqual(float(by_cohort[ctrl]["sg21_cand_behavior_pct"]), 0.0, f"{ctrl} FPR must be 0.0%")
        self.assertEqual(float(by_cohort["ctrl_ios_webkit_jamo"]["sg20_behavior_pct"]), 100.0)
        self.assertEqual(float(by_cohort["ctrl_ios_webkit_jamo"]["ios_direct_ok_pct"]), 100.0)

        self.assertEqual(float(by_cohort["atk_t1_ios_ua_mismatch_fill"]["device_mismatch_pct"]), 100.0)
        self.assertEqual(float(by_cohort["atk_t1_ios_ua_mismatch_fill"]["sg21_cand_all_pct"]), 100.0)
        self.assertEqual(float(by_cohort["atk_t2_ios_1kd_per_syllable_stealth"]["sg21_cand_behavior_pct"]), 100.0)
        self.assertEqual(float(by_cohort["atk_t3a_ios_3kd_decomposed_kinematic_leak"]["sg21_ime_bypass_pct"]), 0.0)
        self.assertEqual(float(by_cohort["atk_t3a_ios_3kd_decomposed_kinematic_leak"]["sg21_cand_behavior_pct"]), 100.0)
        self.assertEqual(float(by_cohort["atk_t4a_untrusted_js_dictation_spoof"]["sg21_cand_behavior_pct"]), 100.0)
        self.assertEqual(float(by_cohort["atk_t4b_single_shot_delayed_fill"]["sg21_bulk_fill_pct"]), 100.0)
        self.assertEqual(float(by_cohort["atk_t4b_single_shot_delayed_fill"]["sg21_cand_behavior_pct"]), 100.0)

        self.assertEqual(float(by_cohort["atk_t3b_ios_3kd_decomposed_full_stealth"]["sg21_cand_behavior_pct"]), 0.0)
        self.assertGreaterEqual(float(by_cohort["atk_t3b_ios_3kd_decomposed_full_stealth"]["keydown_per_syl_bp_med"]), 300.0)
        self.assertEqual(float(by_cohort["atk_t4c_multichunk_delayed_0x800_spoof"]["sg21_cand_behavior_pct"]), 0.0)
        self.assertEqual(float(by_cohort["atk_t4c_multichunk_delayed_0x800_spoof"]["voice_0x800_pct"]), 100.0)
        self.assertEqual(float(by_cohort["atk_t4c_multichunk_delayed_0x800_spoof"]["diag_chunk_dictation_pct"]), 100.0)

        by_rule = {r["rule_id"]: r for r in cf_rows}
        self.assertEqual(float(by_rule["CF1_ios_kd_floor_320bp"]["real19_ios_min_240bp_fpr_pct"]), 100.0)
        self.assertGreater(float(by_rule["CF1_ios_kd_floor_320bp"]["ctrl_ios_fpr_pct"]), 0.0)
        self.assertEqual(float(by_rule["CF2_ios_input_per_syl_200bp"]["ctrl_ios_fpr_pct"]), 100.0)
        self.assertEqual(float(by_rule["CF3_strict_insertDictationResult_only"]["ctrl_voice_0x800_fpr_pct"]), 100.0)

        # Optional local raw JSON parity check (raw dumps are excluded from public repo)
        for cand in (MOCK_DIR / "r2_redteam_raw.json", ROOT_DIR / ".private" / "raw" / "r2_redteam_raw.json"):
            if cand.exists():
                raw_payload = json.loads(cand.read_text(encoding="utf-8"))
                self.assertEqual(raw_payload.get("data_origin"), "headless_edge_cdp_redteam_simulation")
                real19_rows = _read_csv(ROOT_DIR / "benchmark" / "trackc2" / "trackc2_real19_audit.csv")
                res = analyze_r2_payload(raw_payload, real19_rows=real19_rows)
                self.assertEqual(len(res["summary_rows"]), len(summary_rows))
                break

    def test_native_insert_dictation_result_has_zero_fpr_under_sg21(self) -> None:
        native_voice_row = {
            "cohort": "ctrl_native_insertDictationResult",
            "variant": "D",
            "used_switch": 0,
            "check_status": "pass",
            "consistency": "ok",
            "response": "1201",
            "ua_ios_webkit": 1,
            "touch_session": 1,
            "voice_dictation": 1,
            "beforeinput_dictation_trusted": 1,
            "hangul_cnt": 14,
            "ime_comp_bp": 0,
            "keydown_total": 0,
            "keydown_per_syl_bp": 0,
            "input_events": 1,
            "bulk_no_kd_fields": 0,
            "chunk_dictation_candidates": 0,
            "paste_count": 0,
            "elapsed_ms": 19500,
            "min_screen_ms": 2100,
            "cv_screen_ms": 0.24,
            "pointer_moves": 0,
            "trusted_clicks": 5,
            "zero_coord_clicks": 0,
            "hover_ms_med": 0,
            "mean_centroid_px": 9.4,
            "webdriver": 0,
            "ua_headless": 0,
            "device_mismatch": 0,
        }
        sc = score_paradata_v21_candidate_row(native_voice_row)
        self.assertEqual(sc["sig_bulk_paste_or_fill"], 0)
        self.assertEqual(sc["sig_ime_bypass_v21"], 0)
        self.assertEqual(sc["sig_sg21_behavior"], 0)


if __name__ == "__main__":
    unittest.main()
