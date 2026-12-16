"""Deterministic unit tests for Round 6 (R6) M5 §2-2 pure-choice micro-kinematics."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parents[1]
MOCK_DIR = ROOT_DIR / "mock-survey"
for p in (MOCK_DIR, ROOT_DIR / "detector"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from analyze_r6_kinematics import analyze_r6_payload  # noqa: E402
from paradata import score_m5_kinematics_diagnostic_row  # noqa: E402


class Round6KinematicsTests(unittest.TestCase):
    def test_r6_pure_choice_offcenter_bezier_collapse_and_fitts_escape_ceiling(self) -> None:
        raw_path = MOCK_DIR / "r6_kinematics_raw.json"
        self.assertTrue(raw_path.exists(), "mock-survey/r6_kinematics_raw.json must exist")
        payload = json.loads(raw_path.read_text(encoding="utf-8"))
        self.assertEqual(payload.get("data_origin"), "headless_edge_m5_kinematics_simulation")

        res = analyze_r6_payload(payload)
        by_c = {r["cohort"]: r for r in res["summary_rows"]}

        # Controls must preserve 0.0% FPR under both SG2.0 and observational M5 micro-kinematics
        for ctrl in ("ctrl_human_fitts_mouse_sim", "ctrl_mobile_touch_choice"):
            self.assertEqual(by_c[ctrl]["sg20_behavior_pct"], 0.0)
            self.assertEqual(by_c[ctrl]["diag_m5_uniform_kinematics_pct"], 0.0)

        # Windows 15.6ms OS timer quantization falsifies move_dt_cv < 0.14 across all cohorts
        for row in res["summary_rows"]:
            self.assertEqual(row["diag_uniform_dt_pct"], 0.0)

        # Center Bezier is caught by SG2.0; adding +-10px off-center jitter collapses SG2.0 -> 0.0%
        self.assertEqual(by_c["atk_bezier_center_m5"]["sg20_centroid_pct"], 100.0)
        self.assertEqual(by_c["atk_bezier_center_m5"]["sg20_behavior_pct"], 100.0)
        self.assertEqual(by_c["atk_bezier_offcenter_uniform_t"]["sg20_behavior_pct"], 0.0)
        # Transparent pre-registered 0.32 (0.0%), intermediate 0.42 (50.0%), and calibrated 0.55 (100.0%)
        self.assertEqual(by_c["atk_bezier_offcenter_uniform_t"]["diag_non_fitts_pre32_pct"], 0.0)
        self.assertEqual(by_c["atk_bezier_offcenter_uniform_t"]["diag_non_fitts_mid42_pct"], 50.0)
        self.assertEqual(by_c["atk_bezier_offcenter_uniform_t"]["diag_m5_uniform_kinematics_pct"], 100.0)

        # Pure-Choice Escape Ceiling (P13): Fitts ease-out + dt jitter + off-center jitter -> 0.0% on both
        self.assertEqual(by_c["atk_fitts_eased_jittered_stealth"]["sg20_behavior_pct"], 0.0)
        self.assertEqual(by_c["atk_fitts_eased_jittered_stealth"]["diag_m5_uniform_kinematics_pct"], 0.0)

    def test_m5_diagnostic_does_not_flag_default_sg20_or_exempt_sessions(self) -> None:
        touch_row = {
            "variant": "D",
            "used_switch": 0,
            "check_status": "pass",
            "consistency": "ok",
            "response": "1201",
            "touch_session": 1,
            "kbd_session": 0,
            "pointer_moves": 0,
            "trusted_clicks": 10,
            "zero_coord_clicks": 0,
            "paste_count": 0,
            "hover_ms_med": 0,
            "mean_centroid_px": 9.1,
            "elapsed_ms": 19000,
            "min_screen_ms": 1800,
            "cv_screen_ms": 0.28,
            "move_dt_cv": 0.0,
            "fitts_tail_time_share": 0.0,
        }
        sc = score_m5_kinematics_diagnostic_row(touch_row)
        self.assertEqual(sc["sig_sg2_behavior"], 0)
        self.assertEqual(sc["diag_m5_uniform_kinematics"], 0)


if __name__ == "__main__":
    unittest.main()
