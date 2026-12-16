"""Deterministic unit tests for Round 6 (R6) M5 §2-2 pure-choice micro-kinematics."""

from __future__ import annotations

import csv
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
        with (MOCK_DIR / "r6_kinematics_summary.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        by_c = {r["cohort"]: r for r in rows}

        for ctrl in ("ctrl_human_fitts_mouse_sim", "ctrl_mobile_touch_choice"):
            self.assertEqual(float(by_c[ctrl]["sg20_behavior_pct"]), 0.0)
            self.assertEqual(float(by_c[ctrl]["diag_m5_uniform_kinematics_pct"]), 0.0)

        for row in rows:
            self.assertEqual(float(row["diag_uniform_dt_pct"]), 0.0)

        self.assertEqual(float(by_c["atk_bezier_center_m5"]["sg20_centroid_pct"]), 100.0)
        self.assertEqual(float(by_c["atk_bezier_center_m5"]["sg20_behavior_pct"]), 100.0)
        self.assertEqual(float(by_c["atk_bezier_offcenter_uniform_t"]["sg20_behavior_pct"]), 0.0)
        self.assertEqual(float(by_c["atk_bezier_offcenter_uniform_t"]["diag_non_fitts_pre32_pct"]), 0.0)
        self.assertEqual(float(by_c["atk_bezier_offcenter_uniform_t"]["diag_non_fitts_mid42_pct"]), 50.0)
        self.assertEqual(float(by_c["atk_bezier_offcenter_uniform_t"]["diag_m5_uniform_kinematics_pct"]), 100.0)

        self.assertEqual(float(by_c["atk_fitts_eased_jittered_stealth"]["sg20_behavior_pct"]), 0.0)
        self.assertEqual(float(by_c["atk_fitts_eased_jittered_stealth"]["diag_m5_uniform_kinematics_pct"]), 0.0)

        for cand in (MOCK_DIR / "r6_kinematics_raw.json", ROOT_DIR / ".private" / "raw" / "r6_kinematics_raw.json"):
            if cand.exists():
                payload = json.loads(cand.read_text(encoding="utf-8"))
                self.assertEqual(payload.get("data_origin"), "headless_edge_m5_kinematics_simulation")
                res = analyze_r6_payload(payload)
                self.assertEqual(len(res["summary_rows"]), len(rows))
                break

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
