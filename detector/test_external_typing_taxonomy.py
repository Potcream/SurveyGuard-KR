"""Deterministic tests for SS-R1 external typing observation-layer taxonomy."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from external_typing_taxonomy import (  # noqa: E402
    OUT_TAXONOMY_CSV,
    build_external_typing_taxonomy,
    compute_locked_n25_censoring_examples,
    write_external_typing_taxonomy,
)


class ExternalTypingTaxonomyTests(unittest.TestCase):
    def test_taxonomy_csv_matches_generator_and_excludes_static_typo_pairs(self) -> None:
        gen = build_external_typing_taxonomy()
        if not OUT_TAXONOMY_CSV.exists():
            write_external_typing_taxonomy()
        with OUT_TAXONOMY_CSV.open("r", encoding="utf-8", newline="") as fh:
            disk = list(csv.DictReader(fh))
        self.assertEqual(len(disk), 6)
        self.assertEqual(len(gen), 6)
        for d, g in zip(disk, gen):
            for k, v in g.items():
                self.assertEqual(d[k], str(v))

        by_id = {r["source_id"]: r for r in gen}
        self.assertTrue(by_id["surveyguard_web_dom_n25"]["captures_dom_ime_composition"])
        self.assertFalse(by_id["moon2025_android_custom_ime_app"]["captures_dom_ime_composition"])
        self.assertTrue(by_id["aalto_ite_mobile_web_labeled"]["captures_suggestion_bar"])
        self.assertEqual(
            by_id["aihub_71560_static_postsubmit_pairs"]["defense_inference_role"],
            "excluded_from_defense_inference_redteam_typo_only",
        )
        self.assertIn("in_flight_backspace_censoring", by_id["aihub_71560_static_postsubmit_pairs"]["censoring_or_privacy_blocker"])

    def test_locked_n25_live_dom_inflation_demonstrates_post_submit_censoring(self) -> None:
        censor = compute_locked_n25_censoring_examples()
        by_id = {c["record_id"]: c for c in censor}
        self.assertTrue(all(c["post_submit_edit_distance"] == 0 for c in censor))
        self.assertGreaterEqual(by_id["R21_android_60plus_q1"]["live_dom_to_min2b_ratio"], 3.0)
        self.assertGreaterEqual(by_id["R24_android_30s_q3_edit"]["live_dom_to_min2b_ratio"], 3.0)


if __name__ == "__main__":
    unittest.main()
