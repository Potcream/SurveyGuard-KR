"""SurveyGuard-KR LICENSE §1-B / CC BY-NC-ND 4.0."""
import csv
import json
from pathlib import Path
import unittest

from copy_typing import PROMPTS, counts, read_copy
from small_sample_inference import LOCKED_N30_RECORDS
from threads7_audit import LOCKED_THREADS7_RECORDS, audit
from literature_synthesis_and_ppv import build_real30_cohort_audit_rows


class CopyTyping(unittest.TestCase):
    def test_prompts(self):
        self.assertEqual(list(map(counts, PROMPTS)), [
            (16, 7, 2, 2, 2, 0, 6, 0),
            (17, 8, 4, 0, 2, 0, 6, 0),
            (19, 11, 2, 1, 2, 1, 6, 0)])
        html = (Path(__file__).resolve().parents[1] / "toolkit/cohort.html").read_text("utf8")
        self.assertIn(f'id="typingSource">{PROMPTS[0]}</p>', html)

    def test_legacy(self):
        rows = list(LOCKED_N30_RECORDS) + [dict(elapsed_ms=r[1]*1000) for r in LOCKED_THREADS7_RECORDS]
        self.assertEqual(len(rows), 37)
        for row in rows:
            self.assertEqual(read_copy(row)[:2], ("legacy", None))
        for name, generated in (("real30", build_real30_cohort_audit_rows()), ("threads7", audit())):
            with Path(__file__).with_name(name + "_cohort_sg21_audit.csv").open(encoding="utf-8-sig") as f:
                self.assertEqual(list(csv.DictReader(f)), [
                    {k: "" if v is None else str(v) for k, v in r.items()} for r in generated])

    def test_extension(self):
        row = dict(form_version="copy-r1", durationMs=10000,
                   metrics=dict(q1b=dict(editDistance=1, focusMs=2400)))
        self.assertEqual(read_copy(dict(payload_json=json.dumps(row))), ("copy-r1", 1, 7600))
        for bad in ([], "?", None, dict(editDistance=True, focusMs=11000)):
            row["metrics"]["q1b"] = bad
            self.assertEqual(read_copy(row), ("copy-r1", None, None))
        self.assertEqual(read_copy({"form_version": ["?"]}), ("unknown", None, None))
