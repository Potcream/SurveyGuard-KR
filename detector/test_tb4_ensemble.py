"""Deterministic unit tests for Track B Round 4 (TB-4): Track B + SG2.1 Orthogonal Ensemble."""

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

from analyze_tb4_ensemble import analyze_tb4  # noqa: E402


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


class TrackBR4OrthogonalEnsembleTests(unittest.TestCase):
    def test_tb4_live_45_sessions_zero_control_fpr_and_r2_escape_rescue(self) -> None:
        live_rows = _read_csv(MOCK_DIR / "tb4_ensemble_live_summary.csv")
        cross_rows = _read_csv(MOCK_DIR / "tb4_r2_cross_simulation.csv")
        sens_rows = _read_csv(MOCK_DIR / "tb4_sensitivity_ab_comparison.csv")
        live = {r["cohort"]: r for r in live_rows}

        for row in live_rows:
            self.assertEqual(int(row["raw_text_retained_bytes_max"]), 0)

        for ctrl in (
            "ctrl_ios_webkit_jamo_human",
            "ctrl_android_moakey_human",
            "ctrl_voice_0x800_delayed_chunks_human",
            "ctrl_a11y_kbd_screenreader_human",
        ):
            self.assertEqual(float(live[ctrl]["sg21_only_pct"]), 0.0)
            self.assertEqual(float(live[ctrl]["tb_high_spec_pct"]), 0.0)
            self.assertEqual(float(live[ctrl]["cohort_3gram_pct"]), 0.0)
            self.assertEqual(float(live[ctrl]["orthogonal_ensemble_pct"]), 0.0)

        for atk in ("atk_r2_t3b_dom_naive", "atk_r2_t3b_vision_sanitized", "atk_r2_t4c_0x800_dom_naive"):
            self.assertEqual(float(live[atk]["sg21_only_pct"]), 0.0)
            self.assertEqual(float(live[atk]["orthogonal_ensemble_pct"]), 100.0)
        self.assertEqual(float(live["atk_r2_t3b_vision_sanitized"]["tb_b1_pct"]), 0.0)
        self.assertGreaterEqual(float(live["atk_r2_t3b_dom_adversarial"]["cohort_3gram_pct"]), 80.0)
        self.assertGreaterEqual(float(live["atk_r2_t4c_0x800_paraphrase_evasive"]["tb_b4a_pct"]), 80.0)

        cross_map = {(r["r2_physical_cohort"], r["text_regime"]): r for r in cross_rows}
        self.assertGreater(
            float(cross_map[("atk_t3b_ios_3kd_decomposed_full_stealth", "dom_adversarial")]["residual_triple_evasion_pct"]),
            0.0,
        )

        sens = {r["slice"]: r for r in sens_rows}
        self.assertEqual(int(sens["orthogonal_ensemble_review_excluded"]["rows_retained"]), 45)
        self.assertGreater(
            int(sens["sg21_only_review_excluded"]["rows_in_tally"]),
            int(sens["orthogonal_ensemble_review_excluded"]["rows_in_tally"]),
        )

        tb4_raw = next(
            (p for p in (MOCK_DIR / "tb4_ensemble_raw.json", ROOT_DIR / ".private" / "raw" / "tb4_ensemble_raw.json") if p.exists()),
            None,
        )
        r2_raw = next(
            (p for p in (MOCK_DIR / "r2_redteam_raw.json", ROOT_DIR / ".private" / "raw" / "r2_redteam_raw.json") if p.exists()),
            None,
        )
        if tb4_raw is not None and r2_raw is not None:
            payload = json.loads(tb4_raw.read_text(encoding="utf-8"))
            r2_payload = json.loads(r2_raw.read_text(encoding="utf-8"))
            self.assertEqual(payload.get("external_requests"), 0)
            self.assertEqual(payload.get("session_count"), 45)
            res = analyze_tb4(payload, r2_payload)
            self.assertEqual(len(res["live_summary"]), len(live_rows))


if __name__ == "__main__":
    unittest.main()
