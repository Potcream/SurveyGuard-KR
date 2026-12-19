"""FUP-R1 offline sensitivity checks. No change to production thresholds."""
import csv
from pathlib import Path
import unittest

from paradata import score_paradata_v21_candidate_row


def evaluate(row, k=2, floor=6, hold=False):
    # As in COH-R30, recompute from counts without the precomputed K=2 bit.
    paste = int(row["paste_events"]) + int(row["beforeinput_paste"])
    voice = int(row["voice_dictation_sg2"])
    features = dict(row, paste_count=paste, voice_dictation=voice, bulk_no_kd_fields=0)
    result = score_paradata_v21_candidate_row(
        features, bulk_paste_max_keydown=k, bulk_paste_min_hangul=floor)
    bulk = result["sig_bulk_paste_or_fill"]
    if hold and voice and not paste:
        return 0, 0  # hypothetical deferral of both input signals
    return bulk, int(bool(bulk or result["sig_ime_bypass_v21"]))


def groups():
    with Path(__file__).with_name("fup_synthetic.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    return {name: [r for r in rows if r["scenario_group"] == name]
            for name in sorted({r["scenario_group"] for r in rows})}


class TestOverlap(unittest.TestCase):
    def test_paired_observations(self):
        data = groups()
        self.assertEqual(len(data["agent"]), 24)
        for a, b in zip(data["agent"], data["voice_proxy"], strict=True):
            for key in a.keys() - {"scenario_group", "scenario_id"}:
                self.assertEqual(a[key], b[key], key)
        for args, expected in [((), 18), ((1,), 12), ((0,), 6), ((2, 15), 9)]:
            self.assertEqual(sum(evaluate(r, *args)[0] for r in data["agent"]), expected)
        for name in ["typing", "edit"]:
            self.assertFalse(any(evaluate(r)[0] for r in data[name]))
        for name in ["ctrl_v", "long_press"]:
            self.assertEqual(evaluate(data[name][0], 0, 15, True)[0], 1)


if __name__ == "__main__":
    for name, rows in groups().items():
        print(name, len(rows), [tuple(map(sum, zip(*(evaluate(r, *args) for r in rows))))
                                for args in [(), (1,), (0,), (2, 6, True), (2, 15)]])
    unittest.main()
