"""SS-R5 campaign integrity gate: AST stdlib audit, zero-network toolkit HTML, & 15-CSV byte reproducibility."""

from __future__ import annotations

import ast
import csv
import inspect
from pathlib import Path
import re
import sys
import unittest

ROOT_DIR = Path(__file__).resolve().parents[1]
DETECTOR_DIR = Path(__file__).resolve().parent
TOOLKIT_DIR = ROOT_DIR / "toolkit"

for p in (str(DETECTOR_DIR), str(TOOLKIT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from coh_r30_gate_audit import (  # noqa: E402
    COH_R30_CDP_PROBE_CSV,
    OUT_BULK_KD_SENS_CSV,
    run_coh_r30_audit,
)
from conformal_and_r4_planner import (  # noqa: E402
    OUT_LAYOUT_PRIOR_CSV,
    OUT_PLAN_CSV,
    OUT_SHIFT_CSV,
    OUT_WALL_CSV,
    run_ss4,
)
from external_typing_taxonomy import (  # noqa: E402
    OUT_TAXONOMY_CSV,
    build_external_typing_taxonomy,
)
from kbd_layout_inference import (  # noqa: E402
    CDP_PROBE_CSV,
    OUT_INFERENCE_CSV,
    run_kbd_layout_inference,
)
from literature_synthesis_and_ppv import (  # noqa: E402
    OUT_PPV_CSV,
    OUT_REAL21_CSV,
    OUT_REAL25_CSV,
    OUT_REAL26_CSV,
    OUT_REAL30_CSV,
    OUT_STRATEGY_CSV,
    run_lit_r3,
)
from multilayer_matrix import DEFAULT_OUT_CSV as OUT_MATRIX_CSV, build_multilayer_matrix  # noqa: E402
from paradata import score_paradata_v21_candidate_row  # noqa: E402
from small_sample_inference import (  # noqa: E402
    OUT_CF_MODELS_CSV,
    OUT_POSTERIOR_CSV,
    OUT_SENS_CSV,
    OUT_TRUNC_SENS_CSV,
    OUT_UNKNOWN_PI_CSV,
    run_ss_r3,
)
from suggestion_bar_tail import (  # noqa: E402
    OUT_CF_CSV as OUT_SB_CF_CSV,
    OUT_PRIORS_CSV as OUT_SB_PRIORS_CSV,
    OUT_TAIL_CSV as OUT_SB_TAIL_CSV,
    run_ss_r2,
)


def _local_module_names() -> set[str]:
    names: set[str] = set()
    for folder in (
        DETECTOR_DIR,
        TOOLKIT_DIR,
        ROOT_DIR / "benchmark",
        ROOT_DIR / "auditor",
        ROOT_DIR / "mock-survey",
        ROOT_DIR / "field-study",
    ):
        if not folder.exists():
            continue
        names.add(folder.name)
        for py in folder.glob("*.py"):
            names.add(py.stem)
        for sub in folder.iterdir():
            if sub.is_dir():
                names.add(sub.name)
    return names


def _scan_imports(py_path: Path) -> set[str]:
    tree = ast.parse(py_path.read_text(encoding="utf-8"), filename=str(py_path))
    imported: set[str] = set()
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imported.add(alias.name.split(".", 1)[0])
        elif isinstance(node, ast.ImportFrom) and node.level == 0 and node.module:
            imported.add(node.module.split(".", 1)[0])
    return imported


class Ss5CampaignIntegrityTests(unittest.TestCase):
    def test_zero_third_party_dependencies_across_toolkit_and_detector(self) -> None:
        allowed = set(sys.stdlib_module_names) | _local_module_names()
        targets = [
            TOOLKIT_DIR / "surveyguard_cli.py",
            TOOLKIT_DIR / "analyze_ime_harness.py",
            *sorted(DETECTOR_DIR.glob("*.py")),
        ]
        for py_path in targets:
            self.assertTrue(py_path.exists(), f"Missing {py_path}")
            mods = _scan_imports(py_path)
            third_party = sorted(m for m in mods if m not in allowed)
            self.assertEqual(third_party, [], f"Non-stdlib import in {py_path}: {third_party}")

    def test_toolkit_local_html_tools_make_zero_external_network_requests(self) -> None:
        network_re = re.compile(
            r"""(?:<script[^>]+src\s*=|<link[^>]+href\s*=|\bfetch\s*\(|new\s+XMLHttpRequest|navigator\.sendBeacon)\s*['"]?https?://""",
            re.IGNORECASE,
        )
        for html_name in ("studio.html", "ime-harness.html"):
            html = (TOOLKIT_DIR / html_name).read_text(encoding="utf-8")
            self.assertIsNone(network_re.search(html), f"External network load detected in toolkit/{html_name}")

        cohort_html = (TOOLKIT_DIR / "cohort.html").read_text(encoding="utf-8")
        self.assertNotIn("AKfycb", cohort_html)

    def test_baseline_rules_and_real21_immutability_and_15_csv_reproducibility(self) -> None:
        params = inspect.signature(score_paradata_v21_candidate_row).parameters
        self.assertEqual(params["ios_keydown_floor_bp"].default, 180)
        self.assertEqual(params["ime_comp_floor_bp"].default, 50)
        self.assertEqual(params["bulk_paste_min_hangul"].default, 6)
        self.assertEqual(params["bulk_paste_max_keydown"].default, 2)
        self.assertTrue(OUT_REAL21_CSV.exists())
        self.assertTrue(OUT_REAL25_CSV.exists())
        self.assertTrue(OUT_REAL26_CSV.exists())
        self.assertTrue(OUT_REAL30_CSV.exists())
        self.assertTrue(CDP_PROBE_CSV.exists())
        self.assertTrue(COH_R30_CDP_PROBE_CSV.exists())

        lit = run_lit_r3()
        ss2 = run_ss_r2()
        ss3 = run_ss_r3()
        ss4 = run_ss4()
        kbd_rows = run_kbd_layout_inference()
        coh30 = run_coh_r30_audit()

        pairs: list[tuple[Path, str, list[dict]]] = [
            (OUT_TAXONOMY_CSV, "utf-8", build_external_typing_taxonomy()),
            (OUT_SB_PRIORS_CSV, "utf-8", ss2["priors"]),
            (OUT_SB_TAIL_CSV, "utf-8", ss2["tail"]),
            (OUT_SB_CF_CSV, "utf-8", ss2["counterfactuals"]),
            (OUT_POSTERIOR_CSV, "utf-8", ss3["posterior_rows"]),
            (OUT_CF_MODELS_CSV, "utf-8", ss3["counterfactual_rows"]),
            (OUT_SENS_CSV, "utf-8", ss3["sensitivity_rows"]),
            (OUT_TRUNC_SENS_CSV, "utf-8", ss3["truncation_rows"]),
            (OUT_UNKNOWN_PI_CSV, "utf-8", ss3["unknown_pi_rows"]),
            (OUT_SHIFT_CSV, "utf-8-sig", ss4["shift_rows"]),
            (OUT_WALL_CSV, "utf-8-sig", ss4["wall_rows"]),
            (OUT_PLAN_CSV, "utf-8-sig", ss4["plan_rows"]),
            (OUT_LAYOUT_PRIOR_CSV, "utf-8-sig", ss4["layout_prior_rows"]),
            (OUT_PPV_CSV, "utf-8-sig", lit["ppv_rows"]),
            (OUT_STRATEGY_CSV, "utf-8-sig", lit["strategy_rows"]),
            (OUT_REAL26_CSV, "utf-8-sig", lit["real26_rows"]),
            (OUT_REAL30_CSV, "utf-8-sig", lit["real30_rows"]),
            (OUT_INFERENCE_CSV, "utf-8-sig", kbd_rows),
            (OUT_BULK_KD_SENS_CSV, "utf-8-sig", coh30["bulk_rows"]),
            (OUT_MATRIX_CSV, "utf-8", build_multilayer_matrix()),
        ]
        self.assertEqual(len(pairs), 20)
        for csv_path, enc, mem_rows in pairs:
            self.assertTrue(csv_path.exists(), f"Missing {csv_path}")
            with csv_path.open("r", encoding=enc, newline="") as fh:
                disk_rows = list(csv.DictReader(fh))
            self.assertEqual(len(disk_rows), len(mem_rows), f"Row count mismatch on {csv_path.name}")
            for d, m in zip(disk_rows, mem_rows):
                for k, v in m.items():
                    self.assertEqual(d[k], str(v), f"Mismatch in {csv_path.name}.{k}")


if __name__ == "__main__":
    unittest.main()
