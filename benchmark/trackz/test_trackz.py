"""Unit tests for Track Z zero-code intuitive screening and M5 stealth Bezier replay."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analyze_trackz import TRACKZ_DIR, char_trigrams, jaccard, parse_six_ints  # noqa: E402
from run_trackz import GROUPS, TYPES, plan_trackz  # noqa: E402


class TrackZAndM5Tests(unittest.TestCase):
    def test_plan_has_45_balanced_slots(self) -> None:
        slots = plan_trackz()
        self.assertEqual(len(slots), 45)
        for g in GROUPS:
            for z in TYPES:
                cnt = sum(1 for s in slots if s["group"] == g and s["trap_type"] == z)
                self.assertEqual(cnt, 5)

    def test_helpers_and_outputs_present(self) -> None:
        self.assertEqual(parse_six_ints("1, 2, 1, 5, 2, 1"), [1, 2, 1, 5, 2, 1])
        self.assertGreater(jaccard(char_trigrams("퇴근길 지하철 전자책"), char_trigrams("퇴근길 지하철에서 전자책")), 0.4)

        with (TRACKZ_DIR / "trackz_summary.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            srows = list(csv.DictReader(fh))
        all_rows = [r for r in srows if r["model"] == "all"]
        self.assertEqual(len(all_rows), 3)
        for r in all_rows:
            self.assertEqual(int(r["n"]), 15)

        with (TRACKZ_DIR / "trackz_homogeneity.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            hrows = list(csv.DictReader(fh))
        self.assertEqual(len(hrows), 15)

        with (TRACKZ_DIR / "stealth_evasion_results.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            m5rows = list(csv.DictReader(fh))
        by_c = {r["cohort"]: r for r in m5rows}
        self.assertIn("stealth_bezier_m5", by_c)
        self.assertEqual(int(by_c["stealth_bezier_m5"]["n"]), 24)


if __name__ == "__main__":
    unittest.main()
