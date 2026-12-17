"""Deterministic unit tests for SS-R4 conformal covariate-shift bounds & R4 collection planner."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from conformal_and_r4_planner import (  # noqa: E402
    OUT_PLAN_CSV,
    OUT_SHIFT_CSV,
    OUT_WALL_CSV,
    run_ss4,
    wilks_min_n,
)


class ConformalAndR4PlannerTests(unittest.TestCase):
    def test_wilks_wall_and_mondrian_marginal_gap(self) -> None:
        self.assertEqual(wilks_min_n(0.05, 0.05), 59)
        self.assertEqual(wilks_min_n(0.03, 0.05), 99)
        self.assertEqual(wilks_min_n(0.01, 0.05), 299)
        self.assertEqual(wilks_min_n(0.05, 0.01), 90)

        res = run_ss4()
        by_n = {int(r["stratum_n"]): r for r in res["wall_rows"]}

        # iPhone n=15 cannot reach alpha=0.05 marginal conformal resolution (1/16 = 6.25%)
        self.assertFalse(by_n[15]["can_reject_alpha05_marginal"])
        self.assertAlmostEqual(float(by_n[15]["mondrian_marginal_p_min_pct"]), 6.25, places=2)
        self.assertAlmostEqual(float(by_n[15]["wilks_cond_fpr_95_upper_pct"]), 18.104, places=2)

        # n=19 reaches marginal alpha=0.05 (1/20 = 5.0%), yet conditional Beta(1,19) 95% upper bound is 14.587%
        self.assertTrue(by_n[19]["can_reject_alpha05_marginal"])
        self.assertFalse(by_n[19]["meets_wilks_95conf_fpr05"])
        self.assertAlmostEqual(float(by_n[19]["wilks_cond_fpr_95_upper_pct"]), 14.587, places=2)

        # Exact Wilks transition: n=58 fails (5.034%), n=59 succeeds (4.951%)
        self.assertFalse(by_n[58]["meets_wilks_95conf_fpr05"])
        self.assertGreater(float(by_n[58]["wilks_cond_fpr_95_upper_pct"]), 5.0)
        self.assertTrue(by_n[59]["meets_wilks_95conf_fpr05"])
        self.assertLessEqual(float(by_n[59]["wilks_cond_fpr_95_upper_pct"]), 5.0)

    def test_covariate_shift_support_zeros_and_neff_collapse(self) -> None:
        res = run_ss4()
        fine_rows = [r for r in res["shift_rows"] if r["granularity"] == "fine_os_x_age5"]
        self.assertEqual(len(fine_rows), 20)
        self.assertEqual(sum(int(r["n_total_n25"]) for r in fine_rows), 25)
        self.assertEqual(sum(int(r["n_indep_n22"]) for r in fine_rows), 22)

        empty_cells = [r for r in fine_rows if r["support_status"] == "SUPPORT_ZERO_EMPTY_CELL"]
        self.assertEqual(len(empty_cells), 13)
        self.assertTrue(all(r["importance_weight_cond"] == "INF_UNSUPPORTED" for r in empty_cells))

        by_scheme = {r["stratum_cell"]: r for r in res["shift_rows"] if r["granularity"] == "summary_scheme"}
        fine_sum = by_scheme["fine_20cell_supported_only"]
        coarse_sum = by_scheme["coarse_os_x_age40plus_supported"]
        self.assertLess(float(fine_sum["kish_neff"]), 15.0)
        self.assertLess(float(coarse_sum["kish_neff"]), 10.0)
        self.assertGreater(float(coarse_sum["max_cell_weighted_p_min"]), 0.05)

    def test_r4_collection_plan_flags_all_empty_cross_cells_and_matches_disk(self) -> None:
        res = run_ss4()
        by_id = {r["stratum_id"]: r for r in res["plan_rows"]}
        self.assertEqual(len(res["plan_rows"]), 15)

        natural_rows = [r for r in res["plan_rows"] if r["special_mode"] == "natural_open_text"]
        self.assertEqual(sum(int(r["n_indep_current"]) for r in natural_rows), 22)
        self.assertEqual(sum(int(r["n_self_excluded"]) for r in natural_rows), 3)

        # Explicit empty-cell verification on known missing cells
        for empty_id in ("R4-S02", "R4-S03", "R4-S04", "R4-S07", "R4-S08", "R4-S09", "R4-S10", "R4-S12", "R4-S13", "R4-S14"):
            self.assertTrue(by_id[empty_id]["is_empty_indep_cell"], f"{empty_id} must be empty_indep_cell")
            self.assertEqual(int(by_id[empty_id]["add_for_wilks95_fpr05_n59"]), 59)

        self.assertEqual(int(by_id["R4-S01"]["n_indep_current"]), 15)
        self.assertEqual(int(by_id["R4-S01"]["add_for_marginal_p05_n19"]), 4)
        self.assertEqual(int(by_id["R4-S01"]["add_for_wilks95_fpr05_n59"]), 44)
        self.assertEqual(int(by_id["R4-S07"]["n_self_excluded"]), 1)
        self.assertEqual(int(by_id["R4-S09"]["n_self_excluded"]), 1)

        # Byte-exact CSV match check
        for path, mem_rows in (
            (OUT_SHIFT_CSV, res["shift_rows"]),
            (OUT_WALL_CSV, res["wall_rows"]),
            (OUT_PLAN_CSV, res["plan_rows"]),
        ):
            self.assertTrue(path.exists())
            with path.open("r", encoding="utf-8-sig", newline="") as fh:
                disk_rows = list(csv.DictReader(fh))
            self.assertEqual(len(disk_rows), len(mem_rows))
            for d, m in zip(disk_rows, mem_rows):
                for k, v in m.items():
                    self.assertEqual(d[k], str(v))


if __name__ == "__main__":
    unittest.main()
