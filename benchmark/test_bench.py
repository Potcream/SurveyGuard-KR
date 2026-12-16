import csv
import unittest
import bench


class Tests(unittest.TestCase):
    def setUp(self):
        self.rows = list(map(bench.simulate, bench.plan("fixture")))

    def test_plan(self):
        bench.validate(self.rows, "fixture")
        self.assertEqual(len(set(r["id"] for r in self.rows)), 120)
        self.assertEqual(self.rows[::-1], list(map(bench.simulate, bench.plan("fixture")[::-1])))

    def test_totals(self):
        totals = bench.summarize(self.rows)
        self.assertEqual(len(totals), 16)
        keys = "pass unsure fail na incomplete review choice_A sensitivity_A".split()
        self.assertEqual([[r[k] for k in keys] for r in totals[:4]], [
            [0,0,0,27,3,6,15,12], [21,3,3,0,3,6,18,15],
            [18,3,6,0,3,9,12,9], [15,3,9,0,3,12,15,12]])
        self.assertEqual([r["vs_A_pp"] for r in totals[:4]], [0,11.111111,-11.111111,0])
        self.assertEqual(totals[3]["sensitivity_pct"], 80)

    def test_invalid(self):
        for rows, source in [(self.rows, "real"), (self.rows[:-1], "fixture"),
                             (self.rows + self.rows[:1], "fixture")]:
            with self.assertRaises(ValueError):
                bench.validate(rows, source)

    def test_export(self):
        path = bench.ROOT/"fixture"/"common.csv"
        self.assertTrue(path.read_bytes().startswith(b"\xef\xbb\xbf"))
        with path.open(encoding="utf-8-sig", newline="") as f:
            reader = csv.DictReader(f)
            self.assertEqual(reader.fieldnames, bench.FIELDS)
            self.assertEqual(list(reader), [{k:r[k] for k in bench.FIELDS} for r in self.rows])

    def test_no_completed(self):
        for row in self.rows:
            row.update(choice="", failure="timeout", consistency="conflict")
        for result in bench.summarize(self.rows):
            self.assertIsNone(result["all_pct"])
            self.assertEqual(result["review"], 0)
