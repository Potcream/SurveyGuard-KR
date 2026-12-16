"""Validation and zero-PII enforcement tests for Milestone 1.5 field-study."""

from __future__ import annotations

import csv
import hashlib
from pathlib import Path
import re
import unittest

FIELD_DIR = Path(__file__).resolve().parent
REPO_ROOT = FIELD_DIR.parent

EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
PHONE_RE = re.compile(r"\b010[-\s]?\d{3,4}[-\s]?\d{4}\b")
RRN_RE = re.compile(r"\b\d{6}-\d{7}\b")
DEMOGRAPHIC_Q_RE = re.compile(r"(성별|연령|나이|거주지|행정동|직업|학력|소득)")

# SHA-256 prefixes (lowercased UTF-8) of prohibited private tokens, stored without plaintext PII
BLOCKED_SHA256 = {
    "24bf36eb3338cf875567b7f5a608dc7577611d7224fb05f68868755f06281c5f",
    "55e0d41f3f1d73be350c4e5eb59a6e8d47b963d7f04c928b517bc8cfca94b3e5",
    "6ee91532dd11e640b7120c319c16e00df10f4d623b2c4b47e18374a5d60ec7c3",
}


class FieldStudyTests(unittest.TestCase):
    def test_ongoing_public_surveys_schema_and_coverage(self) -> None:
        path = FIELD_DIR / "ongoing_public_surveys.csv"
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(rows), 60)
        ids = [r["survey_id"] for r in rows]
        self.assertEqual(len(ids), len(set(ids)))
        pairs = [(r["institution"], r["survey_title"]) for r in rows]
        self.assertEqual(len(pairs), len(set(pairs)))
        ai_bans = sum(1 for r in rows if int(r["ai_ban_notice"]) == 1)
        self.assertGreaterEqual(ai_bans, 10)
        platforms = {r["platform"] for r in rows}
        self.assertGreaterEqual(len(platforms), 8)

    def test_closed_pb_excludes_demographics_and_sums_tallies(self) -> None:
        path = FIELD_DIR / "closed_public_surveys.csv"
        with path.open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        self.assertGreaterEqual(len(rows), 1000)
        by_q: dict[tuple[str, str, str], list[dict]] = {}
        for r in rows:
            self.assertNotIn("테스트", r["survey_title"])
            self.assertIsNone(DEMOGRAPHIC_Q_RE.search(r["question_text"]), msg=r["question_text"])
            by_q.setdefault((r["site_code"], r["survey_id"], r["question_no"]), []).append(r)
        self.assertGreaterEqual(len(by_q), 200)
        for key, opts in by_q.items():
            total = int(opts[0]["question_total_votes"])
            self.assertEqual(sum(int(o["votes"]) for o in opts), total, msg=str(key))

    def test_summary_and_reversal_monotonicity(self) -> None:
        with (FIELD_DIR / "ongoing_public_surveys.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            ongoing_n = len(list(csv.DictReader(fh)))
        with (FIELD_DIR / "platform_vulnerability_summary.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            vrows = list(csv.DictReader(fh))
        all_row = next(r for r in vrows if r["platform"] == "all")
        self.assertEqual(int(all_row["survey_count"]), ongoing_n)
        plat_sum = sum(int(r["survey_count"]) for r in vrows if r["platform"] != "all")
        self.assertEqual(plat_sum, ongoing_n)

        with (FIELD_DIR / "reversal_simulation.csv").open("r", encoding="utf-8-sig", newline="") as fh:
            rrows = list(csv.DictReader(fh))
        by_cohort: dict[str, list[dict]] = {}
        for r in rrows:
            by_cohort.setdefault(r["cohort"], []).append(r)
        self.assertIn("all_policy_questions", by_cohort)
        for cohort, items in by_cohort.items():
            items.sort(key=lambda x: int(x["contamination_rate_pct"]))
            self.assertEqual([int(x["contamination_rate_pct"]) for x in items], [1, 5, 10, 20])
            ru = [int(x["runnerup_65_flips"]) for x in items]
            o1 = [int(x["opt1_bias_65_flips"]) for x in items]
            self.assertEqual(ru, sorted(ru), msg=f"non-monotonic runnerup_65 in {cohort}")
            self.assertEqual(o1, sorted(o1), msg=f"non-monotonic opt1_65 in {cohort}")

    def test_zero_pii_in_field_and_benchmark_files(self) -> None:
        targets = (
            list(FIELD_DIR.glob("*.csv"))
            + list(FIELD_DIR.glob("*.py"))
            + list(FIELD_DIR.glob("*.md"))
            + list((REPO_ROOT / "benchmark" / "subscription").glob("*"))
            + list((REPO_ROOT / "benchmark" / "browser").glob("*"))
            + list((REPO_ROOT / "detector").glob("*"))
            + list((REPO_ROOT / "auditor").glob("*"))
            + list((REPO_ROOT / "docs").glob("*"))
            + [REPO_ROOT / "README.md", REPO_ROOT / "benchmark" / "local" / "README.md"]
        )
        for path in targets:
            if not path.is_file() or path.suffix not in {".csv", ".py", ".md", ".jsonl"}:
                continue
            text = path.read_text(encoding="utf-8-sig", errors="replace")
            self.assertIsNone(EMAIL_RE.search(text), msg=f"Email pattern in {path}")
            self.assertIsNone(PHONE_RE.search(text), msg=f"Phone pattern in {path}")
            self.assertIsNone(RRN_RE.search(text), msg=f"RRN pattern in {path}")
            for tok in re.findall(r"[\w가-힣]+", text):
                digest = hashlib.sha256(tok.lower().encode("utf-8")).hexdigest()
                self.assertNotIn(digest, BLOCKED_SHA256, msg=f"Blocked private token digest in {path}")


if __name__ == "__main__":
    unittest.main()
