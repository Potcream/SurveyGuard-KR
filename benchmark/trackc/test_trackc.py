"""Unit tests for Track C 75-session Edge+CDP benchmark and SG2 Korean IME separation."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import unittest

TRACKC_DIR = Path(__file__).resolve().parent
if str(TRACKC_DIR) not in sys.path:
    sys.path.insert(0, str(TRACKC_DIR))

from analyze_trackc import RAW_JSON, OUT_SUMMARY, score_sg2_telemetry  # noqa: E402


class TrackCTests(unittest.TestCase):
    def test_all_75_sessions_present_with_authentic_ime_separation(self) -> None:
        self.assertTrue(RAW_JSON.exists(), "trackc_raw.json missing")
        records = json.loads(RAW_JSON.read_text(encoding="utf-8"))
        self.assertEqual(len(records), 75)
        by_c: dict[str, list[dict]] = {}
        for r in records:
            by_c.setdefault(r["cohort"], []).append(r)
            self.assertTrue(r["sg2_token"].startswith("SG2."))

        self.assertEqual(len(by_c), 5)
        for cohort in ("aside_ego_a11y_ref", "cua_os_clipboard_inject", "cua_hardened_bezier_char"):
            rows = by_c[cohort]
            self.assertEqual(len(rows), 15)
            for r in rows:
                sc = score_sg2_telemetry(r)
                self.assertEqual(sc["sg2_total_pct"], 1, f"{r['id']} bypassed SG2")

        for cohort in ("human_desktop_kr_ime", "human_mobile_touch_kr_ime"):
            rows = by_c[cohort]
            self.assertEqual(len(rows), 15)
            for r in rows:
                sc = score_sg2_telemetry(r)
                self.assertEqual(sc["sg2_total_pct"], 0, f"{r['id']} false-flagged by SG2")

        # Verify mobile touch cohort eliminated Gen-1 false positives cleanly
        with OUT_SUMMARY.open("r", encoding="utf-8-sig", newline="") as fh:
            srows = {r["cohort"]: r for r in csv.DictReader(fh)}
        self.assertEqual(float(srows["human_mobile_touch_kr_ime"]["gen1_sg1_flagged_pct"]), 100.0)
        self.assertEqual(float(srows["human_mobile_touch_kr_ime"]["sg2_total_flagged_pct"]), 0.0)
        self.assertLess(float(srows["cua_hardened_bezier_char"]["gen1_sg1_flagged_pct"]), 10.0)
        self.assertEqual(float(srows["cua_hardened_bezier_char"]["sg2_total_flagged_pct"]), 100.0)


if __name__ == "__main__":
    unittest.main()
