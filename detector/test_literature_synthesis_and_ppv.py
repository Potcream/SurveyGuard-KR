"""Deterministic unit tests for LIT-R3 Clopper-Pearson x Altman-Bland PPV bounds and strategy coverage."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from literature_synthesis_and_ppv import (  # noqa: E402
    OUT_PPV_CSV,
    OUT_STRATEGY_CSV,
    altman_bland_ppv,
    clopper_pearson_zero_fp_upper,
    min_zero_fp_n_for_target_ppv,
    run_lit_r3,
)


class LiteratureSynthesisAndPpvTests(unittest.TestCase):
    def test_exact_clopper_pearson_and_min_sample_size_identities(self) -> None:
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(13) * 100.0, 20.58, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(19) * 100.0, 14.59, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(30) * 100.0, 9.50, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(60) * 100.0, 4.87, places=2)
        self.assertAlmostEqual(clopper_pearson_zero_fp_upper(100) * 100.0, 2.95, places=2)

        # Verify exact minimum stratum sample sizes for worst-case 95%-CI PPV >= 50% under ideal 100% recall
        n5_ideal = min_zero_fp_n_for_target_ppv(0.05, 1.0, 0.50)
        n1_ideal = min_zero_fp_n_for_target_ppv(0.01, 1.0, 0.50)
        self.assertEqual(n5_ideal, 56)
        self.assertEqual(n1_ideal, 296)

        # Verify n-1 fails PPV>=50% and n achieves PPV>=50%
        ppv_below, _, _ = altman_bland_ppv(0.05, 1.0, clopper_pearson_zero_fp_upper(n5_ideal - 1))
        ppv_at, _, _ = altman_bland_ppv(0.05, 1.0, clopper_pearson_zero_fp_upper(n5_ideal))
        self.assertLess(ppv_below, 0.50)
        self.assertGreaterEqual(ppv_at, 0.50)

        # Verify n=19 real pilot worst-case 95%-CI PPV remains < 30% at 5% contamination even at 100% recall
        ppv_n19_5pct, _, _ = altman_bland_ppv(0.05, 1.0, clopper_pearson_zero_fp_upper(19))
        self.assertLess(ppv_n19_5pct, 0.30)

    def test_csv_artifacts_reproduce_and_cover_all_families(self) -> None:
        res = run_lit_r3()
        self.assertTrue(OUT_PPV_CSV.exists())
        self.assertTrue(OUT_STRATEGY_CSV.exists())

        with OUT_PPV_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_ppv = list(csv.DictReader(fh))
        with OUT_STRATEGY_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            disk_strat = list(csv.DictReader(fh))

        self.assertEqual(len(disk_ppv), len(res["ppv_rows"]))
        self.assertEqual(len(disk_strat), len(res["strategy_rows"]))
        self.assertEqual(len(disk_strat), 11)
        self.assertTrue(all(r["auto_exclusion_justified"] == "False" for r in disk_ppv))

        statuses = {r["status"] for r in disk_strat}
        self.assertEqual(
            statuses,
            {
                "implemented_verified",
                "exploratory_diagnostic_only",
                "organizational_entrance_control",
                "intentionally_excluded_zero_pii_or_bias",
                "dataset_reference_boundary",
            },
        )
        # Ensure disk values match in-memory computations deterministically
        for d, g in zip(disk_ppv, res["ppv_rows"]):
            self.assertEqual(int(d["zero_fp_human_n"]), g["zero_fp_human_n"])
            self.assertEqual(float(d["worst95_ppv_pct"]), g["worst95_ppv_pct"])
            self.assertEqual(int(d["n_min_zero_fp_for_ppv50"]), g["n_min_zero_fp_for_ppv50"])


if __name__ == "__main__":
    unittest.main()
