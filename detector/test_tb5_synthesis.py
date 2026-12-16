"""Deterministic unit tests for Track B Round 5 (TB-5): NFD normalization, phase sweep, & campaign synthesis."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest
import unicodedata

ROOT_DIR = Path(__file__).resolve().parents[1]
MOCK_DIR = ROOT_DIR / "mock-survey"
for p in (str(MOCK_DIR), str(ROOT_DIR / "detector"), str(ROOT_DIR / "toolkit")):
    if p not in sys.path:
        sys.path.insert(0, p)

from analyze_tb5_synthesis import OUT_PHASE_CSV, OUT_SYNTHESIS_CSV, analyze_tb5  # noqa: E402
from homogeneity import char_trigrams, jaccard_similarity, normalize_open_text  # noqa: E402
from surveyguard_cli import compute_cohort_homogeneity  # noqa: E402


class TrackBR5SynthesisTests(unittest.TestCase):
    def test_nfd_and_zero_width_parity_across_homogeneity_cli_and_studio(self) -> None:
        base = "자료실 좌석이 넓고 쾌적해서 자주 이용해요"
        nfd_zw = unicodedata.normalize("NFD", base)
        nfd_zw = nfd_zw[: len(nfd_zw) // 2] + "\u200b\ufeff" + nfd_zw[len(nfd_zw) // 2 :]
        self.assertEqual(normalize_open_text(base), normalize_open_text(nfd_zw))
        self.assertEqual(jaccard_similarity(char_trigrams(base), char_trigrams(nfd_zw)), 1.0)

        rows = [
            {"q4": base},
            {"q4": nfd_zw},
            {"q4": unicodedata.normalize("NFD", "자료실 좌석이 넓고 조용해서 자주 이용해요")},
        ]
        cli_res = compute_cohort_homogeneity(rows, ["q4"], min_neighbors=1)
        self.assertEqual([r["flagged"] for r in cli_res], [1, 1, 1])

        studio_html = (ROOT_DIR / "toolkit" / "studio.html").read_text(encoding="utf-8")
        self.assertIn("s.normalize('NFC')", studio_html)
        node = shutil.which("node")
        self.assertIsNotNone(node)

        # Verify studio.html JS homogeneity helper executes NFD + zero-width identically to CLI
        js = (
            "const fs = require('fs');"
            "const html = fs.readFileSync('toolkit/studio.html', 'utf8');"
            "const m = html.match(/var HOMOG_NON_ANSWERS = \\{[\\s\\S]*?return out;\\s*\\}/);"
            "if (!m) throw new Error('homog snippet missing');"
            "const fn = new Function(m[0] + '; return computeCohortHomogeneity;');"
            "const compute = fn();"
            "const rows = JSON.parse(process.argv[1]);"
            "console.log(JSON.stringify(compute(rows, [true, true, true], ['q4'], '', 0.28, 10, 1).map(r => r.flagged)));"
        )
        proc = subprocess.run(
            [node, "-e", js, json.dumps(rows, ensure_ascii=False)],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        self.assertEqual(json.loads(proc.stdout.strip()), [1, 1, 1])

    def test_tb5_phase_transition_and_synthesis_csv_reproduce_deterministically(self) -> None:
        self.assertTrue(OUT_PHASE_CSV.exists(), "mock-survey/trackb_mode_collapse_phase.csv missing")
        self.assertTrue(OUT_SYNTHESIS_CSV.exists(), "mock-survey/trackb_campaign_synthesis.csv missing")

        res = analyze_tb5()
        with OUT_PHASE_CSV.open("r", encoding="utf-8", newline="") as fh:
            disk_phase = list(csv.DictReader(fh))
        with OUT_SYNTHESIS_CSV.open("r", encoding="utf-8", newline="") as fh:
            disk_synth = list(csv.DictReader(fh))

        self.assertEqual(len(disk_phase), len(res["phase_rows"]))
        for d, g in zip(disk_phase, res["phase_rows"]):
            for k, v in g.items():
                self.assertEqual(d[k], str(v), f"phase mismatch {d['scenario_id']}.{k}")

        self.assertEqual(len(disk_synth), 5)
        for d, g in zip(disk_synth, res["synthesis_rows"]):
            for k, v in g.items():
                self.assertEqual(d[k], str(v), f"synth mismatch {d['round_id']}.{k}")

        by_sc = {r["scenario_id"]: r for r in res["phase_rows"]}
        for r in res["phase_rows"]:
            self.assertEqual(r["human_fpr_pct"], 0.0, f"non-zero human FPR on {r['scenario_id']}")

        # Phase transition behavior: min_nbrs=2 remains 0.0% up to k=3,
        # jumps to 80.0% at k=5 single-vendor mode collapse, and survives NFD+ZeroWidth evasion identically
        self.assertEqual(by_sc["claude_adv_k2_n62_mc10_nb2"]["bot_catch_pct"], 0.0)
        self.assertEqual(by_sc["claude_adv_k3_n63_mc10_nb2"]["bot_catch_pct"], 0.0)
        self.assertGreater(by_sc["claude_adv_k2_n62_mc10_nb1"]["bot_catch_pct"], 0.0)
        self.assertGreaterEqual(by_sc["claude_adv_k5_n65_mc10_nb2"]["bot_catch_pct"], 80.0)
        self.assertEqual(by_sc["mixed_3vendor_adv_k5_n65_mc10_nb2"]["bot_catch_pct"], 0.0)
        self.assertEqual(
            by_sc["claude_adv_nfd_zw_k5_n65_mc10_nb2"]["bot_catch_pct"],
            by_sc["claude_adv_k5_n65_mc10_nb2"]["bot_catch_pct"],
        )
        # Honest limit: persona-diversified paraphrase evades cluster 3-gram even at k=15
        self.assertEqual(by_sc["all_paraphrase_k15_n75_mc10_nb2"]["bot_catch_pct"], 0.0)


if __name__ == "__main__":
    unittest.main()
