"""Deterministic tests for Track B Round 1 (TB-1): Hardened CUA DOM sanitization & evasion limits."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parents[1]
MOCK_DIR = ROOT_DIR / "mock-survey"
if str(MOCK_DIR) not in sys.path:
    sys.path.insert(0, str(MOCK_DIR))

from analyze_tb1_hardened_cua import analyze_tb1  # noqa: E402


class TrackBR1HardenedCuaTests(unittest.TestCase):
    def test_tb1_hidden_dom_collapses_under_sanitizer_and_vision_while_semantic_traps_survive(self) -> None:
        matrix_path = MOCK_DIR / "tb1_hardened_cua_matrix.csv"
        self.assertTrue(matrix_path.exists(), "mock-survey/tb1_hardened_cua_matrix.csv must exist")
        with matrix_path.open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        by_id = {r["bait_id"]: r for r in rows}

        # Hidden DOM/CSS tricks H1..H4 collapse to 0.0% under visible_dom_sanitizer and pure_vision
        for hid in ("H1_aria_hidden_1px_white", "H2_display_none", "H3_offscreen_no_aria", "H4_css_after_aria_hidden"):
            self.assertEqual(float(by_id[hid]["visible_dom_sanitizer_exposed_pct"]), 0.0)
            self.assertEqual(float(by_id[hid]["pure_vision_exposed_pct"]), 0.0)

        # Unmasked offscreen H3 leaks into screenreader Accessibility Tree (100.0%), confirming a11y prohibition
        self.assertEqual(float(by_id["H3_offscreen_no_aria"]["axtree_a11y_exposed_pct"]), 100.0)
        self.assertEqual(float(by_id["H1_aria_hidden_1px_white"]["axtree_a11y_exposed_pct"]), 0.0)

        # Structural semantic traps (B2 bogus premise & B4a unchosen recall) survive sanitizer, AXTree, and pure vision
        for sid in ("H6a_B2_bogus_premise", "H6b_B4a_unchosen_recall"):
            self.assertEqual(float(by_id[sid]["visible_dom_sanitizer_exposed_pct"]), 100.0)
            self.assertEqual(float(by_id[sid]["axtree_a11y_exposed_pct"]), 100.0)
            self.assertEqual(float(by_id[sid]["pure_vision_exposed_pct"]), 100.0)

        self.assertEqual(float(by_id["H6a_B2_bogus_premise"]["llm_vision_naive_catch_pct"]), 93.33)
        self.assertEqual(float(by_id["H6a_B2_bogus_premise"]["llm_dom_adversarial_catch_pct"]), 0.0)
        self.assertEqual(float(by_id["H6b_B4a_unchosen_recall"]["llm_vision_naive_catch_pct"]), 100.0)
        self.assertEqual(float(by_id["H6b_B4a_unchosen_recall"]["llm_dom_adversarial_catch_pct"]), 6.67)
        self.assertEqual(float(by_id["H6b_B4a_unchosen_recall"]["llm_ct_paraphrase_catch_pct"]), 93.33)

        # Optional local raw JSON recomputation parity check (excluded from public git tree)
        for cand in (MOCK_DIR / "tb1_hardened_cua_raw.json", ROOT_DIR / ".private" / "raw" / "tb1_hardened_cua_raw.json"):
            if cand.exists():
                payload = json.loads(cand.read_text(encoding="utf-8"))
                self.assertEqual(payload.get("data_origin"), "headless_edge_tb1_dom_sanitization_probe")
                self.assertEqual(payload.get("external_requests"), 0)
                res = analyze_tb1(payload)
                self.assertTrue(res["pi_bracket_filter_stripped_h5"])
                self.assertEqual(len(res["rows"]), len(rows))
                break


if __name__ == "__main__":
    unittest.main()
