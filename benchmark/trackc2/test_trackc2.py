"""Unit tests verifying Track C-2 90-session Edge+CDP and 2026-12-16 initial real n=19 strata findings."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

TRACKC2_DIR = Path(__file__).resolve().parent
ROOT_DIR = TRACKC2_DIR.parents[1]
if str(TRACKC2_DIR) not in sys.path:
    sys.path.insert(0, str(TRACKC2_DIR))
if str(ROOT_DIR / "toolkit") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "toolkit"))

from analyze_trackc2 import OUT_REAL19, OUT_SUMMARY, OUT_SWEEP, RAW_JSON, analyze  # noqa: E402
from surveyguard_cli import decode_sg2_token  # noqa: E402


class TrackC2Tests(unittest.TestCase):
    def test_trackc2_raw_summary_and_real19_audit(self) -> None:
        self.assertTrue(RAW_JSON.exists(), f"Missing {RAW_JSON}; run node benchmark/trackc2/driver_trackc2.cjs")
        records = json.loads(RAW_JSON.read_text(encoding="utf-8"))
        self.assertEqual(len(records), 90)
        for r in records:
            dec = decode_sg2_token(r["sg2_token"])
            self.assertTrue(dec["valid"], f"Invalid SG2 CRC on {r['id']}: {dec}")

        summary, sweep, real19 = analyze()
        self.assertTrue(OUT_SUMMARY.exists())
        self.assertTrue(OUT_SWEEP.exists())
        self.assertTrue(OUT_REAL19.exists())
        self.assertGreater(len(sweep), 10)

        by_c = {r["cohort"]: r for r in summary}
        # 1. Existing SG2.0 false-flags 100% of real-like iOS WebKit Korean typists (comp=0)
        self.assertEqual(by_c["human_ios_webkit_jamo"]["sg20_flagged_pct"], 100.0)
        # 2. SG2.1-candidate clears 100% of iOS jamo typists AND Android MoaKey typists
        self.assertEqual(by_c["human_ios_webkit_jamo"]["sg21_cand_flagged_pct"], 0.0)
        self.assertEqual(by_c["human_android_moakey_touch"]["sg21_cand_flagged_pct"], 0.0)
        # 3. Naive iOS exemption (keydown > 0) is bypassed 100% by 1-keydown/syllable spoof CUA,
        #    while SG2.1-candidate (floor=180 bp) catches 100%
        self.assertEqual(by_c["cua_spoofed_keydown_char"]["sg21_naive_flagged_pct"], 0.0)
        self.assertEqual(by_c["cua_spoofed_keydown_char"]["sg21_cand_flagged_pct"], 100.0)
        # 4. Clipboard-panel paste without paste event is caught 100% by sig_bulk_paste_or_fill
        self.assertEqual(by_c["mobile_clipboard_panel_paste"]["sg21_bulk_paste_pct"], 100.0)
        self.assertEqual(by_c["mobile_clipboard_panel_paste"]["sg21_cand_flagged_pct"], 100.0)
        # 5. Desktop hardened CUA stays 100% caught
        self.assertEqual(by_c["cua_hardened_bezier_char"]["sg21_cand_flagged_pct"], 100.0)
        # 6. Keyboard mic without insertDictationResult is flagged diagnostically for human review
        self.assertGreaterEqual(by_c["mobile_keyboard_mic_chunks"]["sg21_diag_chunk_mic_pct"], 80.0)

        r_map = {r["stratum"]: r for r in real19}
        self.assertEqual(r_map["ios_iphone_min_bound"]["sg20_flagged"], 1)
        self.assertEqual(r_map["ios_iphone_min_bound"]["sg21_cand_flagged"], 0)
        self.assertEqual(r_map["android_moakey_self"]["sg21_cand_flagged"], 0)
        self.assertEqual(r_map["q2_clipboard_panel_paste"]["sg21_bulk_paste"], 1)


if __name__ == "__main__":
    unittest.main()
