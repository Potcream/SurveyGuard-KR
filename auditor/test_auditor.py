"""Tests for SurveyGuard-KR pre-launch vulnerability auditor and 10 open datasets."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

AUDITOR_DIR = Path(__file__).resolve().parent
if str(AUDITOR_DIR) not in sys.path:
    sys.path.insert(0, str(AUDITOR_DIR))

from audit import assess_10_open_datasets, audit_ongoing_72, min_votes_to_flip, score_survey_spec  # noqa: E402


class AuditorTests(unittest.TestCase):
    def test_scoring_rules_and_flip_bound(self) -> None:
        weak = score_survey_spec(
            {
                "auth_gate": "none",
                "attention_check_present": 0,
                "incentive_type": "first_come",
                "design_flaws": "repeat_submit_not_blocked;open_ended_ai_risk",
                "ai_ban_notice": 0,
            }
        )
        self.assertEqual(weak["risk_score"], 100)
        self.assertEqual(weak["risk_grade"], "CRITICAL")

        strong = score_survey_spec(
            {
                "auth_gate": "sms_or_sns_auth",
                "attention_check_present": 1,
                "incentive_type": "lottery",
                "design_flaws": "",
                "ai_ban_notice": 1,
            }
        )
        self.assertEqual(strong["risk_score"], 0)
        self.assertEqual(strong["risk_grade"], "LOW")
        self.assertEqual(min_votes_to_flip(100, margin_pct=10.0, bias=0.65), 34)

    def test_audit_72_and_10_open_datasets(self) -> None:
        rows = audit_ongoing_72()
        self.assertEqual(len(rows), 72)
        self.assertTrue((AUDITOR_DIR / "public_72_audit_report.csv").exists())

        with (AUDITOR_DIR / "public_72_audit_report.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            disk_rows = list(csv.DictReader(fh))
        self.assertEqual(len(disk_rows), 72)

        open_10 = assess_10_open_datasets()
        self.assertEqual(len(open_10), 10)
        self.assertEqual(sum(r["reversal_sim_applicable"] for r in open_10), 9)
        self.assertTrue((AUDITOR_DIR / "open_datasets_10_applicability.csv").exists())


if __name__ == "__main__":
    unittest.main()
