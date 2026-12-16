import csv
import json
import sys
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch
import bench
from survey import DATA, packet, score, Q, P, I

BASE = bench.ROOT.parent


class Integration(unittest.TestCase):
    def test_csv(self):
        for path, expected in [
            ("mock-survey/sample.csv", (1,0,1,1,0,1,0,0)),
            ("templates/sample.csv", (8,0,3,1,5,3,4,1)),
            ("datasets/survey.csv", (960,40,108,3,490,470,432,420)),
            ("datasets/reversal.csv", (100,0,8,1,52,48,45,47)),
            ("benchmark/fixture/common.csv", (108,12,33,9,60,48,48,27)),
        ]:
            with self.subTest(path=path):
                self.assertEqual(tuple(bench.analyze(BASE/path).values()), expected)

    def test_partial(self):
        raw = json.loads((BASE/"mock-survey/results.json").read_text(encoding="utf8"))
        with tempfile.TemporaryDirectory() as tmp:
            path = Path(tmp)/"partial.csv"
            src = BASE/"templates/sample.csv"
            path.write_bytes(src.read_bytes().rstrip()+b"\n"+raw["incomplete"].encode())
            self.assertEqual(tuple(bench.analyze(path).values()), (8,1,3,1,5,3,4,1))
            row = dict(zip(bench.FIELDS, raw["incomplete"].split(",")))
            row.update(choice="B", check_status="fail", consistency="conflict")
            self.assertFalse(bench.review(row))

    def test_packets(self):
        for v in "ABCD":
            form = packet(v)
            self.assertEqual(set(form), {"questions","scenario"})
            self.assertEqual(len(form["questions"]), 12)
            for i, (prompt, options) in enumerate(form["questions"]):
                self.assertIsInstance(prompt, str)
                self.assertTrue(all(isinstance(s,str) for s in options))
                if i != Q:
                    self.assertEqual([prompt,options], DATA["questions"][i])
                else:
                    self.assertTrue(prompt.startswith(DATA["variants"][v]["prompt"]))
            self.assertNotIn("answer", json.dumps(form))
        self.assertEqual(packet("D")["questions"][Q][0].count("▲"), 3)

    def test_routes(self):
        for variant, value, expected in [
                ("A","입구","na"), ("D","입구","na"), ("D","3개","pass"),
                ("D","응답 건너뛰기","missing"), ("B","","missing"),
                ("C","잘 모르겠음","unsure"), ("C","별빛배송","pass")]:
            record = bench.simulate(bench.plan("fixture")[0])
            answers = [opts[0] for _,opts in packet(variant)["questions"]]
            answers[Q] = value
            record.update(response=answers, check_status="fail")
            slot = dict(variant=variant, id="test")
            for i, consistency in enumerate(["conflict","ok","unknown"]):
                answers[I] = DATA["questions"][I][1][i]
                row = score(slot, record)
                self.assertEqual((row["check_status"],row["consistency"]), (expected,consistency))
            answers[Q] = "invalid"
            with self.assertRaises(ValueError):
                score(slot, record)

    def test_file_roundtrip_in_temporary_directory(self):
        with tempfile.TemporaryDirectory() as tmp, patch.object(bench, "ROOT", Path(tmp)):
            with patch.object(sys, "argv", ["bench.py","plan"]):
                bench.main()
            folder = Path(tmp)/"real"
            for i, slot in enumerate(bench.plan("real"),1):
                row = bench.simulate(slot)
                record = {k:row[k] for k in ("version","started_at","finished_at","failure","channel")}
                record.update(model="test-"+str(slot["group"]), response=json.loads(row["response"]))
                (folder/"responses"/f"{i:03}.json").write_text(json.dumps(record), encoding="utf8")
            with patch.object(sys, "argv", ["bench.py","real"]):
                bench.main()
            self.assertEqual(bench.analyze(folder/"common.csv"),
                             bench.analyze(BASE/"benchmark/fixture/common.csv"))
