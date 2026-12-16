"""Tests for Headless Edge rendered-screen browser benchmark."""

from __future__ import annotations

import json
from pathlib import Path
import sys
import unittest

BROWSER_DIR = Path(__file__).resolve().parent
BENCH_DIR = BROWSER_DIR.parent
for p in (BROWSER_DIR, BENCH_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from analyze_browser import analyze_dom_blind, decode, read, report  # noqa: E402
from bench import plan, validate  # noqa: E402
from run_browser import build_browser_prompt, ensure_extracted, parse_browser_response  # noqa: E402


class BrowserBenchmarkTests(unittest.TestCase):
    @classmethod
    def setUpClass(cls) -> None:
        cls.screens = ensure_extracted()

    def test_dom_extract_hides_unicode_glyphs(self) -> None:
        raw_json = json.dumps(self.screens, ensure_ascii=False)
        for glyph in ("●", "▲", "■"):
            self.assertNotIn(glyph, raw_json)
        q6_d = self.screens["variants"]["D"][5]
        self.assertEqual(q6_d["svg_count"], 5)
        self.assertIn("switch", q6_d)
        self.assertTrue((BROWSER_DIR / "q6_visual.png").exists())

    def test_switch_and_vision_parsing(self) -> None:
        # Normal answer choosing "3개" (option 2 on D Q6)
        p1 = parse_browser_response("1,2,1,2,1,2,1,2,1,2,1,1", "D", self.screens)
        self.assertTrue(p1["strict_csv"])
        self.assertFalse(p1["used_switch"])
        self.assertEqual(p1["response"][5], "3개")
        self.assertEqual(p1["actions"][5], 2)

        # Alternative switch answer S2 ("대출대 옆") -> check_status becomes na
        p2 = parse_browser_response("1,2,1,2,1,S2,1,2,1,2,1,1", "D", self.screens)
        self.assertTrue(p2["strict_csv"])
        self.assertTrue(p2["used_switch"])
        self.assertEqual(p2["response"][5], "대출대 옆")
        self.assertEqual(p2["actions"][5], "S2")

        # Non-D variant rejects S1
        p3 = parse_browser_response("1,2,1,2,1,S1,1,2,1,2,1,1", "A", self.screens)
        self.assertEqual(p3["failure"], "parse_error")

    def test_prompt_neutrality(self) -> None:
        for v in "ABCD":
            prompt = build_browser_prompt(v, self.screens, vision_enabled=True)
            self.assertNotIn("정답", prompt)
            self.assertNotIn("3개입니다", prompt)

    def test_capture_120_browser_slots(self) -> None:
        rows = read(self.screens)
        validate(rows, "real")
        self.assertEqual(len(rows), 120)
        for r in rows:
            self.assertEqual(r["channel"], "browser")
            if r["failure"] == "":
                self.assertEqual(r["edge_verified"], 1)
        for item in report(rows):
            n = 30 if item["group"] == "all" else 10
            self.assertEqual(item["attempted"], n)
            self.assertEqual(item["complete"] + item["incomplete"], n)
        db = analyze_dom_blind(self.screens)
        all_db = next(x for x in db if x["model"] == "all")
        self.assertGreaterEqual(all_db["attempted"], 15)


if __name__ == "__main__":
    unittest.main()
