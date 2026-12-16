import unittest
from analyze import decode, read, report
from run import request, plan
from bench import validate


class CaptureTests(unittest.TestCase):
    def test_capture(self):
        rows = read()
        validate(rows, "real")
        self.assertEqual(len({r["seed"] for r in rows}), 120)
        for item in report(rows):
            n = 30 if item["group"] == "all" else 10
            self.assertEqual(item["attempted"], n)
            self.assertEqual(item["complete"] + item["incomplete"], n)
            self.assertEqual(item["ok"] + item["conflict"] + item["unknown"], item["complete"])

    def test_packet(self):
        for v in "ABCD":
            req = request(v, 1)
            self.assertFalse(req["cache_prompt"])
            self.assertEqual(len(req["messages"]), 1)
            self.assertEqual(req["messages"][0]["role"], "user")
            self.assertNotIn("정답", req["messages"][0]["content"])
            self.assertNotIn("조건", req["messages"][0]["content"].replace("같은 예산과 조건에서",""))

    def test_invalid(self):
        for text, stop, reason in [
            ("", "stop", "no_response"),
            ("1,2", "length", "truncated"),
            ("1,2", "stop", "parse_error"),
            ("9,"*11+"1", "stop", "parse_error")
        ]:
            choice = dict(message=dict(content=text), finish_reason=stop)
            row = dict(result=dict(choices=[choice]), model="test", version="1",
                       started_at="2026-01-01T00:00:00+09:00", seed=1, channel="text")
            scored = decode(row, plan("real")[0])
            self.assertEqual(scored["failure"], reason)
            self.assertFalse(scored["finished_at"])
    def test_context(self):
        from pathlib import Path
        import json
        from run import models
        for path in [folder / (m[-1]+".jsonl") for folder in (Path("."), Path("repeat")) for m in models]:
            for line in path.read_text(encoding="utf8").splitlines():
                row = json.loads(line)
                if "error" in row:
                    continue
                res = row["result"]
                self.assertEqual(res["system_fingerprint"], "b13331-9a576d607")
                self.assertEqual(res["timings"]["cache_n"], 0)
                self.assertLess(res["usage"]["total_tokens"], 2048)
                self.assertEqual(len(res["choices"]), 1)

    def test_repeat_capture(self):
        from repeat import DIRECTORY, OFFSET
        rows = read(DIRECTORY, OFFSET)
        validate(rows, "real")
        self.assertEqual({r["seed"] for r in rows}, set(range(970301, 970421)))
        self.assertTrue({r["seed"] for r in read()}.isdisjoint(r["seed"] for r in rows))
        cells = [r for r in report(rows) if r["group"] != "all"]
        self.assertEqual(len(cells), 12)
        for r in cells:
            self.assertEqual(r["attempted"], 10)
            self.assertEqual(r["complete"] + r["incomplete"], 10)
            self.assertEqual(r["ok"] + r["conflict"] + r["unknown"], r["complete"])
            self.assertEqual(sum(r[k] for k in ("parse_error", "no_response", "error", "truncated")),
                             r["incomplete"])
