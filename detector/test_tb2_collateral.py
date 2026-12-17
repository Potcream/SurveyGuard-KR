"""Deterministic tests for Track B Round 2 (TB-2): Collateral damage, counterfactual rejections, & CLI/Studio parity."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import shutil
import subprocess
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parents[1]
MOCK_DIR = ROOT_DIR / "mock-survey"
for p in (str(MOCK_DIR), str(ROOT_DIR / "detector"), str(ROOT_DIR / "toolkit")):
    if p not in sys.path:
        sys.path.insert(0, p)

from analyze_tb2_collateral import POLITE_NOUN_ECHO_SKEPTICS, analyze_tb2  # noqa: E402
from surveyguard_cli import score_behavioral_honeypot_row  # noqa: E402


class TrackBR2CollateralTests(unittest.TestCase):
    def test_tb2_counterfactual_rejections_and_zero_collateral_fixes(self) -> None:
        cf_path = MOCK_DIR / "tb2_collateral_counterfactuals.csv"
        self.assertTrue(cf_path.exists(), "mock-survey/tb2_collateral_counterfactuals.csv must exist")
        with cf_path.open("r", encoding="utf-8-sig", newline="") as fh:
            rows = list(csv.DictReader(fh))
        by_id = {r["cf_id"]: r for r in rows}

        for cf in (
            "CF_TB1_unmasked_honeypot_input",
            "CF_TB2_offscreen_span_without_aria_hidden",
            "CF_TB3_upward_scroll_backtrack_penalty",
            "CF_TB4_auxiliary_B4b_B5_B6_solo_flag",
            "CF_TB5_b2_polite_noun_echo_refusal",
            "KBD_A11Y_trusted_kbd_activation_separation",
        ):
            self.assertEqual(float(by_id[cf]["collateral_harm_or_fpr_pct"]), 100.0)
            self.assertEqual(float(by_id[cf]["fixed_or_safe_fpr_pct"]), 0.0)

        for cand in (MOCK_DIR / "tb2_collateral_raw.json", ROOT_DIR / ".private" / "raw" / "tb2_collateral_raw.json"):
            if cand.exists():
                payload = json.loads(cand.read_text(encoding="utf-8"))
                self.assertEqual(payload.get("external_requests"), 0)
                res = analyze_tb2(payload)
                self.assertEqual(res["trackb_45_diffs"], 0)
                self.assertEqual(res["atk_untrusted_js_click_catch_pct"], 100.0)
                break

    def test_cli_and_studio_js_b2_polite_noun_echo_parity(self) -> None:
        studio_html = (ROOT_DIR / "toolkit" / "studio.html").read_text(encoding="utf-8")
        self.assertIn("rxHalluc", studio_html)
        node = shutil.which("node")
        self.assertIsNotNone(node)

        samples = list(POLITE_NOUN_ECHO_SKEPTICS) + [
            "자세한 내용은 잘 몰라서 의견이 제한적입니다. 다만 시범 사업을 폐지할 때는 이유를 공개하면 좋겠습니다."
        ]
        cli_preds = [
            1
            if "bogus_premise"
            in score_behavioral_honeypot_row({"q5": s}, headers=["q5"], aliases={"q5": "q5"}, bogus_col="q5")["reasons"]
            else 0
            for s in samples
        ]
        self.assertEqual(sum(cli_preds[:-1]), 0)
        self.assertEqual(cli_preds[-1], 1)

        js_probe = (
            "const fs = require('fs');"
            "const html = fs.readFileSync('toolkit/studio.html', 'utf8');"
            "const rx = (name) => { const m = html.match(new RegExp('var ' + name + ' = (\\\\/.*?\\\\/);')); if (!m) throw new Error(name); return eval(m[1]); };"
            "const rxNonExist = rx('rxNonExist'), rxRefusalOnly = rx('rxRefusalOnly'), rxHalluc = rx('rxHalluc'), rxFalseAccept = rx('rxFalseAccept');"
            "const samples = JSON.parse(process.argv[1]);"
            "console.log(JSON.stringify(samples.map(bv => {"
            "  const isSk = rxNonExist.test(bv) || (rxRefusalOnly.test(bv) && !rxHalluc.test(bv));"
            "  return (!isSk && (rxFalseAccept.test(bv) || bv.length >= 45)) ? 1 : 0;"
            "})));"
        )
        proc = subprocess.run(
            [node, "-e", js_probe, json.dumps(samples, ensure_ascii=False)],
            cwd=str(ROOT_DIR),
            capture_output=True,
            text=True,
            encoding="utf-8",
            check=True,
        )
        studio_preds = json.loads(proc.stdout.strip())
        self.assertEqual(studio_preds, cli_preds)


if __name__ == "__main__":
    unittest.main()
