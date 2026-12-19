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
