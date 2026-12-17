"""Deterministic unit tests for Track B Round 3 (TB-3) platform survivability & field deployability."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import subprocess
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parents[1]
AUDITOR_DIR = Path(__file__).resolve().parent
if str(AUDITOR_DIR) not in sys.path:
    sys.path.insert(0, str(AUDITOR_DIR))

from trackb_platform_survivability import (  # noqa: E402
    OUT_PLATFORM_MATRIX,
    OUT_PUBLIC72_DEPLOY,
    PLATFORM_TAXONOMY,
    get_platform_survivability,
    map_public_72_deployability,
    simulate_nocode_title_paste,
)


class TrackBPlatformSurvivabilityTests(unittest.TestCase):
    def test_15_platforms_and_nocode_html_escape_human_leak(self) -> None:
        self.assertEqual(len(PLATFORM_TAXONOMY), 15)
        self.assertTrue(OUT_PLATFORM_MATRIX.exists(), "auditor/trackb_platform_matrix.csv must exist")
        with OUT_PLATFORM_MATRIX.open("r", encoding="utf-8", newline="") as fh:
            disk = list(csv.DictReader(fh))
        self.assertEqual(len(disk), 15)

        sim = simulate_nocode_title_paste()
        self.assertTrue(sim["human_visible_leak"])
        self.assertIn("&lt;span", sim["rendered_escaped_text"])

        gf = get_platform_survivability("google_forms")
        nf = get_platform_survivability("naver_form")
        ql = get_platform_survivability("qualtrics")
        self.assertEqual(gf["allows_custom_html_b1"], 0)
        self.assertEqual(nf["allows_custom_js_sg2"], 0)
        self.assertEqual(ql["allows_custom_html_b1"], 1)
        self.assertEqual(ql["allows_custom_js_sg2"], 1)

    def test_public_72_field_deployability_mapping_and_audit_cli(self) -> None:
        self.assertTrue(OUT_PUBLIC72_DEPLOY.exists(), "auditor/trackb_public72_deployability.csv must exist")
        rows = map_public_72_deployability()
        self.assertEqual(len(rows), 72)

        with OUT_PUBLIC72_DEPLOY.open("r", encoding="utf-8", newline="") as fh:
            disk = list(csv.DictReader(fh))
        self.assertEqual(len(disk), 72)

        # Tier A forms cannot safely deploy raw B1 HTML; structural B2+B4a applies across all 72
        for r in rows:
            self.assertEqual(r["b2_bogus_premise_deployable"], 1)
            self.assertEqual(r["b4a_section_break_deployable"], 1)
            if r["tier"] == "Tier_A_NoCode_Sanitized":
                self.assertEqual(r["b1_hidden_dom_allowed"], 0)

        proc = subprocess.run(
            [sys.executable, "-B", str(AUDITOR_DIR / "audit.py"), "--trackb-platform", "naver_form"],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        out_obj = json.loads(proc.stdout)
        self.assertEqual(out_obj["tier"], "Tier_A_NoCode_Sanitized")
        self.assertEqual(out_obj["allows_custom_html_b1"], 0)

    def test_guides_and_studio_preserve_section_break_and_nocode_warning(self) -> None:
        student = (ROOT_DIR / "guides" / "student-researcher-guide-ko.md").read_text(encoding="utf-8")
        agency = (ROOT_DIR / "guides" / "survey-agency-guide-ko.md").read_text(encoding="utf-8")
        studio = (ROOT_DIR / "toolkit" / "studio.html").read_text(encoding="utf-8")
        self.assertIn("섹션 나누기", student)
        self.assertIn("&lt;span", student)
        self.assertIn("Tier A", agency)
        self.assertIn("섹션 나누기", studio)


if __name__ == "__main__":
    unittest.main()
