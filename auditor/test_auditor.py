"""Tests for SurveyGuard-KR pre-launch vulnerability auditor and 10 open datasets."""

from __future__ import annotations

from collections import Counter
import csv
from pathlib import Path
import statistics
import sys
import unittest

AUDITOR_DIR = Path(__file__).resolve().parent
if str(AUDITOR_DIR) not in sys.path:
    sys.path.insert(0, str(AUDITOR_DIR))

from audit import STRONG_AUTH_GATES, assess_10_open_datasets, audit_ongoing_72, min_votes_to_flip, score_survey_spec  # noqa: E402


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

    def test_live_snapshot_20261218_schema_scoring_and_aggregates(self) -> None:
        snap_path = AUDITOR_DIR / "public_live_snapshot_20261218.csv"
        self.assertTrue(snap_path.exists())
        with snap_path.open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))

        self.assertEqual(len(rows), 198)
        ids = [r["survey_id"] for r in rows]
        self.assertEqual(len(ids), len(set(ids)))
        self.assertEqual(len({r["org_id"] for r in rows}), 165)

        by_id = {r["survey_id"]: r for r in rows}
        for sid in ("LIVE-003", "LIVE-017", "LIVE-028", "LIVE-095"):
            self.assertEqual(by_id[sid]["auth_gate"], "unknown")
        self.assertEqual(by_id["LIVE-095"]["repeat_block_observable"], "unknown")
        self.assertNotIn("no_login_duplicate", by_id["LIVE-095"]["design_flaws"])
        self.assertEqual(by_id["LIVE-107"]["public_participant_count"], "NA")
        # LIVE-106 shows a cumulative entry-submission counter (no auth, duplicate blocking
        # unconfirmed), not a unique-respondent count, so it is excluded as NA.
        self.assertEqual(by_id["LIVE-106"]["public_participant_count"], "NA")

        allowed_sectors = {"중앙부처·소속기관", "광역·기초지자체", "공기업", "공공기관·공단", "공공 웹진"}
        allowed_attn = {"0", "1", "확인 불가"}
        allowed_ai = {"있음", "없음", "확인 불가"}
        portal_plats = {"modu", "epeople", "mvoting", "survey_gg"}

        for r in rows:
            self.assertRegex(r["org_id"], r"^LIVE-ORG-\d{3}$")
            self.assertIn(r["sector"], allowed_sectors)
            self.assertIn(r["attention_check_present"], allowed_attn)
            self.assertIn(r["ai_ban_notice"], allowed_ai)
            self.assertNotIn("seoul.go.kr", r["url_domain"])
            self.assertNotIn("이미 참여", r["screen_access_status"])
            self.assertNotIn("로그인 브라우저", r["screen_access_status"])
            self.assertFalse(r["auth_gate"] == "none" and r["repeat_block_observable"] == "yes")

            ai_bin = 1 if r["ai_ban_notice"] == "있음" else 0
            attn_val = r["attention_check_present"]
            res_abs = score_survey_spec(
                {
                    "auth_gate": r["auth_gate"],
                    "attention_check_present": 0 if attn_val in ("0", "확인 불가") else 1,
                    "incentive_type": r["incentive_type"],
                    "design_flaws": r["design_flaws"],
                    "ai_ban_notice": ai_bin,
                }
            )
            res_prs = score_survey_spec(
                {
                    "auth_gate": "portal_or_sns_login" if r["auth_gate"] == "unknown" else r["auth_gate"],
                    "attention_check_present": 1 if attn_val in ("1", "확인 불가") else 0,
                    "incentive_type": r["incentive_type"],
                    "design_flaws": r["design_flaws"],
                    "ai_ban_notice": ai_bin,
                }
            )
            self.assertEqual(int(r["risk_score_unknown_as_absent"]), res_abs["risk_score"])
            self.assertEqual(r["risk_grade_unknown_as_absent"], res_abs["risk_grade"])
            self.assertEqual(int(r["risk_score_unknown_as_present"]), res_prs["risk_score"])
            self.assertEqual(r["risk_grade_unknown_as_present"], res_prs["risk_grade"])

        portals = [r for r in rows if r["platform"] in portal_plats]
        non_portals = [r for r in rows if r["platform"] not in portal_plats]
        self.assertEqual(len(portals), 84)
        self.assertEqual(len(non_portals), 114)
        portals_auth_conf = [r for r in portals if r["auth_gate"] != "unknown"]
        non_portals_auth_conf = [r for r in non_portals if r["auth_gate"] != "unknown"]
        self.assertEqual(len(portals_auth_conf), 81)
        self.assertEqual(sum(1 for r in portals_auth_conf if r["auth_gate"] not in STRONG_AUTH_GATES), 0)
        self.assertEqual(len(non_portals_auth_conf), 66)
        self.assertEqual(sum(1 for r in non_portals_auth_conf if r["auth_gate"] not in STRONG_AUTH_GATES), 46)

        auth_confirmed = [r for r in rows if r["auth_gate"] != "unknown"]
        auth_unknown = sum(1 for r in rows if r["auth_gate"] == "unknown")
        no_strong_confirmed = sum(1 for r in auth_confirmed if r["auth_gate"] not in STRONG_AUTH_GATES)
        inc_any = sum(1 for r in rows if r["incentive_type"] != "none")
        inc_fc = sum(1 for r in rows if r["incentive_type"] == "first_come")
        inc_exc = sum(1 for r in rows if r["incentive_type"] == "excellent_opinion")
        recip_vals = [int(r["incentive_recipients_n"]) for r in rows if r["incentive_recipients_n"] not in ("NA", "0")]
        ai_cnt = Counter(r["ai_ban_notice"] for r in rows)
        attn_cnt = Counter(r["attention_check_present"] for r in rows)
        rep_no = sum(1 for r in rows if r["repeat_block_observable"] == "no")
        part_vals = [int(r["public_participant_count"]) for r in rows if r["public_participant_count"] != "NA"]
        mean_abs = round(sum(int(r["risk_score_unknown_as_absent"]) for r in rows) / len(rows), 2)
        mean_prs = round(sum(int(r["risk_score_unknown_as_present"]) for r in rows) / len(rows), 2)

        self.assertEqual(len(auth_confirmed), 147)
        self.assertEqual(auth_unknown, 51)
        self.assertEqual(no_strong_confirmed, 46)
        self.assertEqual(inc_any, 139)
        self.assertEqual(inc_fc, 2)
        self.assertEqual(inc_exc, 5)
        self.assertEqual(sum(recip_vals), 14170)
        self.assertEqual(ai_cnt["있음"], 3)
        self.assertEqual(ai_cnt["없음"], 182)
        self.assertEqual(ai_cnt["확인 불가"], 13)
        self.assertEqual(attn_cnt["1"], 2)
        self.assertEqual(attn_cnt["0"], 86)
        self.assertEqual(attn_cnt["확인 불가"], 110)
        self.assertEqual(rep_no, 36)
        portal_part_vals = [int(r["public_participant_count"]) for r in portals if r["public_participant_count"] != "NA"]
        # Participant counts are reported for the 84 portal rows only; every non-portal row is NA.
        self.assertEqual(len(part_vals), 84)
        self.assertEqual(sorted(part_vals), sorted(portal_part_vals))
        self.assertTrue(all(r["public_participant_count"] == "NA" for r in non_portals))
        self.assertEqual(len(portal_part_vals), 84)
        self.assertEqual(sum(portal_part_vals), 100564)
        self.assertEqual(statistics.median(portal_part_vals), 273.0)
        self.assertEqual(mean_abs, 48.66)
        self.assertEqual(mean_prs, 25.76)


if __name__ == "__main__":
    unittest.main()
