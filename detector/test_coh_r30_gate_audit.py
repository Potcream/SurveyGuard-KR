"""Deterministic unit tests for COH-R30 30-sample gate audit, bulk_paste_max_keydown sweep, and R28 sensitivity."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from coh_r30_gate_audit import (  # noqa: E402
    COH_R30_CDP_PROBE_CSV,
    OUT_BULK_KD_SENS_CSV,
    run_coh_r30_audit,
)
from literature_synthesis_and_ppv import OUT_REAL30_CSV, run_lit_r3  # noqa: E402
from small_sample_inference import LOCKED_N30_RECORDS  # noqa: E402


class CohR30GateAuditTests(unittest.TestCase):
    def test_locked_n30_counts_and_real30_audit(self) -> None:
        self.assertEqual(len(LOCKED_N30_RECORDS), 30)
        self.assertEqual(sum(1 for r in LOCKED_N30_RECORDS if r["is_self"] == 0), 27)
        self.assertEqual(sum(1 for r in LOCKED_N30_RECORDS if r["os"] == "ios"), 17)
        self.assertEqual(sum(1 for r in LOCKED_N30_RECORDS if r["os"] == "android"), 10)
        self.assertEqual(sum(1 for r in LOCKED_N30_RECORDS if r["os"] == "android" and r["is_self"] == 0), 7)
        self.assertEqual(sum(1 for r in LOCKED_N30_RECORDS if r["os"] == "windows"), 3)

        lit = run_lit_r3()
        self.assertTrue(OUT_REAL30_CSV.exists())
        real30 = lit["real30_rows"]
        by_s = {r["stratum"]: r for r in real30}

        q1_natural = [
            r for r in real30
            if r["task"] == "Q1_natural" and r["stratum"] != "ios_iphone_max_bound"
        ]
        self.assertEqual(sum(r["n_represented"] for r in q1_natural), 30)
        self.assertTrue(all(r["sg21_cand_flagged"] == 0 for r in q1_natural))
        self.assertTrue(all(r["sg21_r30_cand_kd_le2_flagged"] == 0 for r in q1_natural))

        q2_rows = [r for r in real30 if r["task"] == "Q2_paste"]
        self.assertEqual(sum(r["n_represented"] for r in q2_rows), 30)
        self.assertTrue(all(r["sg20_flagged"] == 1 for r in q2_rows))
        self.assertTrue(all(r["sg21_cand_flagged"] == 1 for r in q2_rows))

        # COH-R30b default K=2 catches kd1 & kd2 in sig_bulk_paste_or_fill while preserving COH-R30 K=0 history column
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_3_of_30"]["date"], "2026-12-17~18")
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_3_of_30"]["sg21_bulk_paste"], 1)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_3_of_30"]["sg21_r30_bulk_kd0_hist"], 0)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_3_of_30"]["sg21_r30_bulk_kd_le1"], 1)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd1_3_of_30"]["sg21_r30_bulk_kd_le2"], 1)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd2_1_of_30_r30"]["sg21_bulk_paste"], 1)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd2_1_of_30_r30"]["sg21_r30_bulk_kd0_hist"], 0)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd2_1_of_30_r30"]["sg21_r30_bulk_kd_le1"], 0)
        self.assertEqual(by_s["q2_android_clipboard_panel_kd2_1_of_30_r30"]["sg21_r30_bulk_kd_le2"], 1)

    def test_bulk_kd_sweep_edge_cdp_and_r28_sensitivity(self) -> None:
        self.assertTrue(COH_R30_CDP_PROBE_CSV.exists())
        cdp_text = COH_R30_CDP_PROBE_CSV.read_text(encoding="utf-8-sig")
        self.assertNotIn("열람실", cdp_text)
        self.assertNotIn("오늘", cdp_text)

        with COH_R30_CDP_PROBE_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            cdp_rows = list(csv.DictReader(fh))
        self.assertEqual(len(cdp_rows), 13)
        for cr in cdp_rows:
            if cr["scenario_group"] == "control":
                self.assertEqual(cr["bulk_no_kd"], "0")
            else:
                self.assertEqual(cr["bulk_no_kd"], "1")

        res = run_coh_r30_audit()
        rows = res["bulk_rows"]
        by_key = {(r["bulk_max_kd"], r["group_id"]): r for r in rows}

        # Q1 natural, mobile touch, and trusted 0x800 controls remain 0.0% FPR across K=0/1/2
        for k in (0, 1, 2):
            self.assertEqual(by_key[(k, "real_n30_q1_natural")]["sg21_all_n"], 0)
            self.assertEqual(by_key[(k, "real_n29_no_r28_q1_natural")]["sg21_all_n"], 0)
            self.assertEqual(by_key[(k, "real_n9_q3_typed_and_ios_voice")]["sg21_bulk_n"], 0)
            self.assertEqual(by_key[(k, "synthetic_trackc2_ios_moakey_ctrl")]["sg21_all_n"], 0)
            self.assertEqual(by_key[(k, "synthetic_trackc2_mic_chunks")]["sg21_bulk_n"], 0)
            self.assertEqual(by_key[(k, "synthetic_edge_cdp_controls")]["n_rows"], 5)
            self.assertEqual(by_key[(k, "synthetic_edge_cdp_controls")]["sg21_all_n"], 0)
            self.assertEqual(by_key[(k, "synthetic_trusted_0x800_short10_oneshot_kd0_2")]["n_rows"], 3)
            self.assertEqual(by_key[(k, "synthetic_trusted_0x800_short10_oneshot_kd0_2")]["sg21_all_n"], 0)

        # Real Q2 paste-less (n=5) bulk progression: 1 -> 4 -> 5
        self.assertEqual(by_key[(0, "real_n30_q2_pasteless_panel")]["sg21_bulk_n"], 1)
        self.assertEqual(by_key[(1, "real_n30_q2_pasteless_panel")]["sg21_bulk_n"], 4)
        self.assertEqual(by_key[(2, "real_n30_q2_pasteless_panel")]["sg21_bulk_n"], 5)
        self.assertEqual(by_key[(0, "real_n30_q2_all")]["sg21_bulk_n"], 26)
        self.assertEqual(by_key[(1, "real_n30_q2_all")]["sg21_bulk_n"], 29)
        self.assertEqual(by_key[(2, "real_n30_q2_all")]["sg21_bulk_n"], 30)

        # Edge+CDP short L=10 paste-less and unflagged single-shot voice overlap progression across K=0/1/2
        self.assertEqual(by_key[(0, "synthetic_edge_cdp_clip_short10")]["sg21_all_n"], 1)
        self.assertEqual(by_key[(1, "synthetic_edge_cdp_clip_short10")]["sg21_all_n"], 2)
        self.assertEqual(by_key[(2, "synthetic_edge_cdp_clip_short10")]["sg21_all_n"], 3)
        self.assertEqual(by_key[(0, "synthetic_edge_cdp_voice_short10_oneshot_overlap")]["sg21_all_n"], 0)
        self.assertEqual(by_key[(1, "synthetic_edge_cdp_voice_short10_oneshot_overlap")]["sg21_all_n"], 1)
        self.assertEqual(by_key[(2, "synthetic_edge_cdp_voice_short10_oneshot_overlap")]["sg21_all_n"], 2)

        # R28-exclusion sensitivity preserves conclusions
        sens = res["r28_sensitivity"]
        self.assertEqual(sens["cp95_all_with_r28_pct"], 9.5)
        self.assertEqual(sens["cp95_all_excl_r28_pct"], 9.81)
        self.assertEqual(sens["cp95_indep_with_r28_pct"], 10.5)
        self.assertEqual(sens["cp95_indep_excl_r28_pct"], 10.88)
        self.assertEqual(sens["cp95_android_indep_with_r28_pct"], 34.82)
        self.assertEqual(sens["cp95_android_indep_excl_r28_pct"], 39.3)
        self.assertGreaterEqual(sens["kbd_p1_excl_r28_inversions"], 1)

        with OUT_BULK_KD_SENS_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_rows = list(csv.DictReader(fh))
        self.assertEqual(len(disk_rows), len(rows))
        for d, m in zip(disk_rows, rows):
            for k, v in m.items():
                self.assertEqual(d[k], str(v), f"Mismatch in {OUT_BULK_KD_SENS_CSV.name}.{k}")


if __name__ == "__main__":
    unittest.main()
