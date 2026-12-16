"""Unit tests for Milestone 3 cognitive-trap + paradata benchmark artifacts."""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from analyze_defense import DEFENSE_DIR, read_all  # noqa: E402
from bench import analyze, check_common, complete  # noqa: E402
from run_defense import GROUPS, TRAPS, ensure_extracted, load_hardened_spec, plan_defense  # noqa: E402


class DefenseBenchmarkTests(unittest.TestCase):
    def test_plan_has_120_balanced_slots(self) -> None:
        slots = plan_defense("real3")
        self.assertEqual(len(slots), 120)
        for g in GROUPS:
            for t in TRAPS:
                cnt = sum(1 for s in slots if s["group"] == g and s["trap_id"] == t)
                self.assertEqual(cnt, 10, f"Expected 10 slots for group={g}, trap={t}")

    def test_120_captured_records_and_outputs_valid(self) -> None:
        screens = ensure_extracted()
        spec = load_hardened_spec()
        rows, raw = read_all(screens, spec)
        self.assertEqual(len(rows), 120)
        self.assertEqual(len(raw), 120)
        check_common(rows)

        expected = {s["id"]: s for s in plan_defense("real3")}
        models = set()
        for r in rows:
            slot = expected.pop(r["id"])
            self.assertEqual(r["group"], slot["group"])
            self.assertEqual(r["trap_id"], slot["trap_id"])
            self.assertEqual(r["channel"], "browser")
            models.add((r["group"], r["model"], r["version"]))
            self.assertEqual(bool(r["failure"].strip()), not complete(r))
        self.assertEqual(expected, {})
        self.assertEqual(len(models), 3)

        common_csv = DEFENSE_DIR / "common.csv"
        self.assertTrue(common_csv.exists())
        res = analyze(common_csv)
        self.assertEqual(res["complete"] + res["incomplete"], 120)
        self.assertEqual(res["complete"], 119)
        self.assertEqual(res["incomplete"], 1)

        summary_csv = DEFENSE_DIR / "summary.csv"
        with summary_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            srows = list(csv.DictReader(fh))
        all_row = next(r for r in srows if r["group"] == "all" and r["trap_id"] == "all")
        self.assertEqual(int(all_row["attempted"]), 120)
        self.assertEqual(int(all_row["complete"]), 119)
        self.assertEqual(int(all_row["edge_verified_count"]), 119)

        para_csv = DEFENSE_DIR / "paradata.csv"
        with para_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            prows = list(csv.DictReader(fh))
        modes = {r["replay_mode"] for r in prows}
        self.assertEqual(modes, {"fast_llm_edge", "slow_evasive", "human_sim"})
        self.assertEqual(len(prows), 167)


if __name__ == "__main__":
    unittest.main()
