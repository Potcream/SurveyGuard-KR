import csv
import unittest

import kbd_weighted as model


class WeightedTests(unittest.TestCase):
    def test_snapshot(self):
        self.assertEqual(model.counts(), [1, 3, 0, 17, 3, 0, 3])
        self.assertEqual(model.counts(True, True), [2, 3, 1, 17, 3, 0, 3])

    def test_exact(self):
        for w, n, target in [([1], [7], 1-.05**(1/7)),
                             ([.5, .5], [3, 3], 1-.05**(1/6)),
                             ([.6, .4], [1, 0], .97)]:
            self.assertAlmostEqual(model.exact_zero(w, n), target)

    def test_grid(self):
        with (model.ROOT / "kbd_r2_bounds.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 96)
        for r in rows:
            w = model.weights(float(r["c"]))
            self.assertAlmostEqual(sum(w), 1)
            s = model.summary(w, [int(r[x]) for x in model.CELLS])
            self.assertLessEqual(s["exact"], s["cp_sum"] + 1e-12)
            self.assertLessEqual(s["cp_sum"], s["bonf"])
            for key in s:
                self.assertAlmostEqual(s[key], float(r[key]))

    def test_empty_exchangeability(self):
        draws = list(model.posterior([0, 0], 1, 1, 10, 5000))
        for col in zip(*draws):
            self.assertAlmostEqual(sum(col)/len(col), .5, delta=.025)

    def test_threads(self):
        rows = list(model.audit())
        with (model.ROOT / "threads7_cohort_sg21_audit.csv").open() as f:
            self.assertEqual(list(csv.DictReader(f)),
                             [{k: str(v) for k, v in r.items()} for r in rows])
        self.assertEqual(len(rows), 21)
        for task, old, new in [("Q1", "", ""), ("Q2", "1234567", "1234567"),
                               ("Q3", "147", "45")]:
            for key, expected in [("sg20", old), ("sg21", new)]:
                self.assertEqual("".join(r["pid"][1] for r in rows
                                         if r["task"] == task and r[key]), expected)
        self.assertEqual([r["paste_count"] for r in rows if r["bulk"]], [1,0,0,1,0,0,1])

    def test_threads_bounds(self):
        self.assertEqual(model.combined(), [2,4,1,20,3,0,4])
        self.assertEqual(model.combined(("P2",)), [1,4,1,20,3,0,4])
        self.assertEqual(model.combined(include_self=True), [3,5,2,20,3,0,4])
        for n, extra in [(model.counts(), [9,3,1,0,3,2]), (model.combined(), [8,2,0,0,3,2])]:
            self.assertAlmostEqual(model.worst([x+y for x,y in zip(n, extra)]), .097240308)
        with (model.ROOT / "kbd_r2_threads_sensitivity.csv").open() as f:
            rows = list(csv.DictReader(f))
        self.assertEqual(len(rows), 128)
        for r in rows:
            self.assertAlmostEqual(float(r["worst"]), model.worst(model.combined(
                r["omit"].split("+"))[:-1]))
