"""Analyze Round 5 (R5) M6 §4-1.3 keyboard-only & screen-reader (0,0) activation results (stdlib only).

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR / "detector") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "detector"))

from paradata import score_paradata_v2_row, score_paradata_v21_candidate_row  # noqa: E402

DEFAULT_RAW_JSON = Path(__file__).resolve().parent / "r5_a11y_raw.json"
DEFAULT_SUMMARY_CSV = Path(__file__).resolve().parent / "r5_a11y_summary.csv"


def analyze_r5_payload(raw_payload: dict[str, Any]) -> dict[str, Any]:
    sessions = list(raw_payload.get("sessions") or [])
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in sessions:
        grouped[str(row["cohort"])].append(row)

    summary_rows: list[dict[str, Any]] = []
    for cohort, sub in grouped.items():
        n = len(sub)
        v20 = [score_paradata_v2_row(r) for r in sub]
        v21 = [score_paradata_v21_candidate_row(r) for r in sub]

        def pct_sub(key: str) -> float:
            return round(100.0 * sum(1 for r in sub if int(r.get(key, 0)) > 0) / n, 2)

        def pct_sc(items: list[dict[str, Any]], key: str) -> float:
            return round(100.0 * sum(int(x[key]) for x in items) / n, 2)

        summary_rows.append(
            {
                "cohort": cohort,
                "role": str(sub[0].get("role") or ""),
                "n": n,
                "used_switch_pct": pct_sub("used_switch"),
                "kbd_session_pct": pct_sub("kbd_session"),
                "trusted_kbd_clicks_med": round(float(statistics.median(int(r["trusted_kbd_clicks"]) for r in sub)), 2),
                "legacy_zero_coord_pct": pct_sub("legacy_zero_coord_clicks"),
                "r5_zero_coord_pct": pct_sub("zero_coord_clicks"),
                "legacy_sg2_fpr_or_catch_pct": pct_sub("legacy_sg2_flagged"),
                "r5_sg20_behavior_pct": pct_sc(v20, "sig_sg2_behavior"),
                "r5_sg21_cand_behavior_pct": pct_sc(v21, "sig_sg21_behavior"),
            }
        )

    return {"session_count": len(sessions), "summary_rows": summary_rows}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Analyze R5 keyboard/screen-reader accessibility calibration results")
    ap.add_argument("--raw-json", type=Path, default=DEFAULT_RAW_JSON)
    ap.add_argument("--summary-csv", type=Path, default=DEFAULT_SUMMARY_CSV)
    args = ap.parse_args(argv)

    raw_payload = json.loads(args.raw_json.read_text(encoding="utf-8"))
    res = analyze_r5_payload(raw_payload)
    rows = res["summary_rows"]
    if rows:
        with args.summary_csv.open("w", encoding="utf-8", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
            w.writeheader()
            w.writerows(rows)
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
