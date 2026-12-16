"""Unit and 3-tier evaluation tests for detector package."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
ROOT_DIR = DETECTOR_DIR.parent
for p in (DETECTOR_DIR, ROOT_DIR / "benchmark"):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from detect import analyze_rows, compute_longstring, load_csv  # noqa: E402
from evaluate import build_lomo, build_precision_burden, build_tier_comparison, load_all_tiers  # noqa: E402
from survey import packet  # noqa: E402


class DetectorTests(unittest.TestCase):
    def test_five_signals_and_longstring(self) -> None:
        opts = packet("B")["questions"]
        # Force 6 identical index-1 choices in questions 0..5 -> longstring >= 6
        ans = [o[0] for _, o in opts]
        rows = []
        for idx in range(25):
            hr = "12" if idx < 10 else f"{idx % 24:02d}"
            rows.append(
                {
                    "id": f"r{idx}",
                    "variant": "B",
                    "choice": "A",
                    "check_status": "fail" if idx == 0 else "pass",
                    "consistency": "conflict" if idx == 0 else "ok",
                    "started_at": f"2026-12-15T{hr}:00:00+09:00",
                    "finished_at": f"2026-12-15T{hr}:00:05+09:00" if idx == 0 else f"2026-12-15T{hr}:01:00+09:00",
                    "channel": "browser",
                    "response": json.dumps(ans, ensure_ascii=False),
                }
            )
        self.assertGreaterEqual(compute_longstring(rows[0]["response"], "B"), 5)

        res = analyze_rows(rows, enable_surge=True)
        self.assertIn(12, res["surged_hours"])
        r0 = res["rows"][0]
        self.assertEqual(r0["sig_check_fail"], 1)
        self.assertEqual(r0["sig_consistency_conflict"], 1)
        self.assertEqual(r0["sig_speed_flag"], 1)
        self.assertEqual(r0["sig_straightlining"], 1)
        self.assertEqual(r0["sig_hourly_surge"], 1)
        self.assertEqual(r0["risk_tier"], "high_priority_review")

        # When surge is disabled and channel is text, speed & surge stay 0
        rows_text = [dict(r, channel="text") for r in rows]
        res_text = analyze_rows(rows_text, enable_surge=False)
        self.assertEqual(res_text["sig_speed_flag"], 0)
        self.assertEqual(res_text["sig_hourly_surge"], 0)

    def test_synthetic_survey_csv_matches_spreadsheet(self) -> None:
        rows = load_csv(ROOT_DIR / "datasets" / "survey.csv")
        res = analyze_rows(rows, enable_surge=True)
        self.assertEqual(res["complete"], 960)
        self.assertEqual(res["hour_counts"]["12"], 233)
        self.assertIn(12, res["surged_hours"])

    def test_precision_formula_math(self) -> None:
        mock_tier = [{"tier": "t", "variant": "all", "any_signal_pct": 80.0}]
        sim = build_precision_burden(mock_tier)
        # Look up rate=1% (10 AI @80% -> 8 TP), human fpr=5% wait here fpr=4.1%
        row = next(x for x in sim if x["contamination_rate_pct"] == 10 and x["human_fpr_pct"] == 4.1)
        # 100 AI * 0.8 = 80.0; 900 human * 0.041 = 36.9; precision = 80 / 116.9 = 68.43%
        self.assertAlmostEqual(row["expected_ai_flagged_per_1000"], 80.0, places=1)
        self.assertAlmostEqual(row["wrongful_human_flagged_per_1000"], 36.9, places=1)
        self.assertAlmostEqual(row["flag_precision_pct"], 68.43, places=2)

    def test_three_tier_evaluation_outputs(self) -> None:
        tiers = load_all_tiers()
        self.assertEqual(sum(len(r) for _, r in tiers), 360)
        t_comp = build_tier_comparison(tiers)
        self.assertEqual(len(t_comp), 15)
        lomo = build_lomo([r for _, rows in tiers for r in rows])
        self.assertEqual(len(lomo), 6)
        self.assertTrue((DETECTOR_DIR / "tier_comparison.csv").exists())
        self.assertTrue((DETECTOR_DIR / "precision_burden_simulation.csv").exists())
        self.assertTrue((DETECTOR_DIR / "leave_one_model_out.csv").exists())


if __name__ == "__main__":
    unittest.main()
