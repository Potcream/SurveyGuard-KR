"""Deterministic unit tests for KBD-R1 zero-raw-text layout inference falsification (KBD-P1)."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from kbd_layout_inference import (  # noqa: E402
    CDP_PROBE_CSV,
    OUT_INFERENCE_CSV,
    run_kbd_layout_inference,
)


class KbdLayoutInferenceTests(unittest.TestCase):
    def test_h_kbd1c_falsified_by_automata_overlap_ios_zero_and_n30_inversion(self) -> None:
        rows = run_kbd_layout_inference()
        self.assertTrue(OUT_INFERENCE_CSV.exists())
        self.assertTrue(CDP_PROBE_CSV.exists())

        by_id = {r["item_id"]: r for r in rows}
        auto_gate = by_id["automata_2b_vs_cji_interval_overlap"]
        self.assertGreaterEqual(float(auto_gate["overlap_pct_or_status"]), 10.0)

        verdict = by_id["H_KBD1c_overall_verdict_REJECTED_KBD_P1"]
        self.assertIn("REJECTED", str(verdict["overlap_pct_or_status"]))
        self.assertIn("R26=618.2", str(verdict["metric_2b_or_cu_bp"]))
        self.assertIn("inv=2", str(verdict["overlap_pct_or_status"]))

        ios_desc = by_id["real_ios_all_layouts_n17"]
        self.assertEqual(ios_desc["n_records"], 17)
        self.assertTrue(str(ios_desc["metric_2b_or_cu_bp"]).startswith("0.0..0.0"))
        self.assertEqual(by_id["real_non_ios_confirmed_cheonjiin_n4"]["n_records"], 4)
        self.assertEqual(by_id["real_android_unknown_layout_n3"]["n_records"], 3)

        with OUT_INFERENCE_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_rows = list(csv.DictReader(fh))
        self.assertEqual(len(disk_rows), len(rows))
        for d, m in zip(disk_rows, rows):
            for k, v in m.items():
                self.assertEqual(d[k], str(v), f"Mismatch on {k}")

    def test_zero_raw_hangul_text_columns_in_kbd_outputs(self) -> None:
        for csv_path in (OUT_INFERENCE_CSV, CDP_PROBE_CSV):
            text = csv_path.read_text(encoding="utf-8-sig")
            self.assertNotIn("오늘날씨", text)
            self.assertNotIn("김치찌개", text)
            self.assertNotIn("도서관열람실", text)


if __name__ == "__main__":
    unittest.main()
