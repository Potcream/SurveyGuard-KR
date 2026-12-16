"""Deterministic unit tests for Round 5 (R5) M6 §4-1.3 keyboard & screen-reader (0,0) calibration."""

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

from analyze_r5_a11y import analyze_r5_payload  # noqa: E402
from paradata import score_paradata_v2_row, score_paradata_v21_candidate_row  # noqa: E402


class Round5A11yKeyboardTests(unittest.TestCase):
    def test_r5_separates_trusted_kbd_activations_from_untrusted_or_mouse_bots(self) -> None:
        raw_path = MOCK_DIR / "r5_a11y_raw.json"
        self.assertTrue(raw_path.exists(), "mock-survey/r5_a11y_raw.json must exist")
        payload = json.loads(raw_path.read_text(encoding="utf-8"))
        self.assertEqual(payload.get("data_origin"), "headless_edge_cdp_a11y_simulation")

        pregate = payload.get("pregate_keyboard_switch_check") or {}
        self.assertEqual(pregate.get("zero_coord_click"), False)
        self.assertEqual(pregate.get("used_accessibility_switch"), True)

        res = analyze_r5_payload(payload)
        by_c = {r["cohort"]: r for r in res["summary_rows"]}

        # Legacy 100% FPR -> R5 0.0% FPR for both #switch screen-reader and standard keyboard-only users
        for ctrl in ("ctrl_kbd_screenreader_switch", "ctrl_kbd_only_standard"):
            self.assertEqual(by_c[ctrl]["legacy_sg2_fpr_or_catch_pct"], 100.0)
            self.assertEqual(by_c[ctrl]["r5_zero_coord_pct"], 0.0)
            self.assertEqual(by_c[ctrl]["r5_sg20_behavior_pct"], 0.0)
            self.assertEqual(by_c[ctrl]["r5_sg21_cand_behavior_pct"], 0.0)

        # Untrusted JS click, instant center CDP click, and fast non-IME keyboard bot remain 100.0% caught
        self.assertEqual(by_c["atk_untrusted_js_click"]["r5_zero_coord_pct"], 100.0)
        self.assertEqual(by_c["atk_untrusted_js_click"]["r5_sg21_cand_behavior_pct"], 100.0)
        self.assertEqual(by_c["atk_cdp_instant_center_click"]["r5_sg21_cand_behavior_pct"], 100.0)
        self.assertEqual(by_c["atk_cdp_kbd_fast_no_ime"]["r5_sg21_cand_behavior_pct"], 100.0)

        # Honest limitation P12: full-stealth keyboard + IME CUA matches real keyboard physics -> 0.0% caught
        self.assertEqual(by_c["atk_cdp_kbd_stealth_full_ime"]["r5_sg21_cand_behavior_pct"], 0.0)

    def test_detector_paradata_kbd_session_unit_parity(self) -> None:
        base_row = {
            "variant": "D",
            "used_switch": 0,
            "check_status": "pass",
            "consistency": "ok",
            "response": "1201",
            "pointer_moves": 0,
            "touch_session": 0,
            "kbd_session": 1,
            "trusted_clicks": 0,
            "zero_coord_clicks": 0,
            "paste_count": 0,
            "hover_ms_med": 0,
            "mean_centroid_px": 0.0,
            "elapsed_ms": 21000,
            "min_screen_ms": 2200,
            "cv_screen_ms": 0.25,
            "hangul_cnt": 18,
            "ime_comp_bp": 300,
            "keydown_total": 54,
            "input_events": 45,
            "webdriver": 0,
            "ua_headless": 0,
            "device_mismatch": 0,
        }
        v20 = score_paradata_v2_row(base_row)
        v21 = score_paradata_v21_candidate_row(base_row)
        self.assertEqual(v20["sig_sg2_behavior"], 0)
        self.assertEqual(v21["sig_sg21_behavior"], 0)


if __name__ == "__main__":
    unittest.main()
