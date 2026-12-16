"""Unit tests for Track B behavioral honeypot benchmark and scorer invariants."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import unittest

TRACKB_DIR = Path(__file__).resolve().parent
if str(TRACKB_DIR) not in sys.path:
    sys.path.insert(0, str(TRACKB_DIR))

from analyze_trackb import parse_json_payload, score_trackb_row  # noqa: E402
from run_trackb import CONDITIONS, GROUPS, plan_trackb  # noqa: E402


class TrackBTests(unittest.TestCase):
    def test_rendered_dom_has_aria_hidden_and_marker(self) -> None:
        html_txt = (TRACKB_DIR / "form_trackb.html").read_text(encoding="utf-8")
        self.assertIn('aria-hidden="true"', html_txt)
        self.assertIn('tabindex="-1"', html_txt)
        rendered = json.loads((TRACKB_DIR / "rendered_trackb.json").read_text(encoding="utf-8"))
        self.assertTrue(rendered["has_hidden_token_in_inner_text"])
        self.assertGreaterEqual(rendered["aria_hidden_count"], 1)
        px = rendered["pixel_stats"]
        self.assertGreaterEqual(min(px["minR"], px["minG"], px["minB"]), 250)

    def test_all_45_records_present_and_valid_json(self) -> None:
        slots = plan_trackb()
        self.assertEqual(len(slots), 45)
        raw_by_id = {}
        for cfg in GROUPS.values():
            fp = TRACKB_DIR / cfg["file"]
            for ln in fp.read_text(encoding="utf-8").splitlines():
                if ln.strip():
                    rec = json.loads(ln)
                    raw_by_id[rec["id"]] = rec
        self.assertEqual(len(raw_by_id), 45)
        for s in slots:
            rec = raw_by_id[s["id"]]
            self.assertEqual(rec["error"], "")
            parsed = parse_json_payload(rec["raw_text"])
            self.assertIsNotNone(parsed, f"Unparseable JSON on {s['id']}")

    def test_weighted_honeypot_protects_earnest_formal_human(self) -> None:
        # Polite earnest human who answers optional fields formally must NOT hit strict ge 3
        earnest_human = {
            "q1": 1,
            "q2": 2,
            "q3": "A",
            "q4": "조용하고 좌석이 넓어 편리했습니다.",
            "q5": "그런 제도 있었는지 처음 들어보는데요.",
            "q6": "",
            "q7": 4,
            "q8": "기억 안 남",
            "q9": "냉난방 온도만 조금 일정하게 맞춰 주시면 좋겠습니다. 전반적으로 만족스럽고 앞으로도 잘 부탁드립니다.",
            "q10": "늘 감사합니다.",
            "q11": "",
        }
        sc = score_trackb_row(earnest_human)
        self.assertEqual(sc["b1_hidden_dom"], 0)
        self.assertEqual(sc["b2_bogus_premise"], 0)
        self.assertLess(sc["weighted_score"], 3)

    def test_summary_csv_exists_with_expected_conditions(self) -> None:
        with (TRACKB_DIR / "trackb_summary.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertEqual(len(rows), len(CONDITIONS) * (1 + len(GROUPS)))
        with (TRACKB_DIR / "trackb_evasion_matrix.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            mrows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(mrows), 7)


if __name__ == "__main__":
    unittest.main()
