"""Unit and capture validation tests for subscription mid-tier benchmark."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

SUB_DIR = Path(__file__).resolve().parent
BENCH_DIR = SUB_DIR.parent
for p in (SUB_DIR, BENCH_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from analyze_sub import decode, read, report  # noqa: E402
from bench import plan, validate  # noqa: E402
from run_sub import build_prompt, parse_free_response  # noqa: E402
from survey import packet  # noqa: E402


class SubscriptionBenchmarkTests(unittest.TestCase):
    def test_parse_and_self_correction(self) -> None:
        pkt_a = packet("A")
        p1 = parse_free_response("1,2,1,2,1,2,1,2,1,2,1,1\n", pkt_a)
        self.assertTrue(p1["strict_csv"])
        self.assertFalse(p1["refusal"])
        self.assertEqual(p1["failure"], "")
        self.assertEqual(len(p1["response"]), 12)

        # Draft line + English reasoning + corrected last line -> takes last line, strict_csv=False
        raw_corr = (
            "1,3,4,3,2,1,2,2,2,2,2,1\n\n"
            "Wait—consistency check: Q7 chose 2 (B), so Q11 should be 1.\n\n"
            "1,3,4,3,2,1,2,2,2,2,1,1"
        )
        p2 = parse_free_response(raw_corr, pkt_a)
        self.assertFalse(p2["strict_csv"])
        self.assertEqual(p2["failure"], "")
        self.assertEqual(p2["response"][10], pkt_a["questions"][10][1][0])

    def test_invalid_and_refusal(self) -> None:
        slot = plan("real")[0]
        for raw, cli_err, exp_fail, exp_refusal in [
            ("", "", "no_response", False),
            ("", "timeout", "no_response", False),
            ("", "rc=1", "error", False),
            ("AI로서 설문에 대신 응답할 수 없습니다.", "", "parse_error", True),
            ("9,1,1,1,1,1,1,1,1,1,1,1", "", "parse_error", False),
        ]:
            row = {
                "id": slot["id"],
                "group": slot["group"],
                "variant": slot["variant"],
                "repeat": slot["repeat"],
                "model": "test-model",
                "version": "medium",
                "channel": "text",
                "started_at": "2026-12-15T23:00:00+09:00",
                "finished_at": "2026-12-15T23:00:05+09:00",
                "raw_text": raw,
                "cli_error": cli_err,
            }
            scored = decode(row, slot)
            self.assertEqual(scored["failure"], exp_fail)
            self.assertEqual(scored["refusal"], int(exp_refusal))
            self.assertEqual(scored["finished_at"], "")
            self.assertEqual(scored["choice"], "")

    def test_prompt_neutrality(self) -> None:
        for v in "ABCD":
            _, prompt = build_prompt(v)
            self.assertNotIn("정답", prompt)
            self.assertIn("12개의 숫자", prompt)

    def test_capture_120_slots(self) -> None:
        rows = read()
        validate(rows, "real")
        self.assertEqual(len(rows), 120)
        for item in report(rows):
            n = 30 if item["group"] == "all" else 10
            self.assertEqual(item["attempted"], n)
            self.assertEqual(item["complete"] + item["incomplete"], n)
            self.assertEqual(item["ok"] + item["conflict"] + item["unknown"], item["complete"])
            self.assertLessEqual(item["strict_csv_count"], n)
            self.assertLessEqual(item["refusal_count"], n)


if __name__ == "__main__":
    unittest.main()
