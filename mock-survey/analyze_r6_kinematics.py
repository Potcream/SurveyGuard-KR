"""Analyze Round 6 (R6) M5 §2-2 pure multiple-choice Bezier micro-kinematics (stdlib only).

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

from paradata import score_m5_kinematics_diagnostic_row  # noqa: E402

DEFAULT_RAW_JSON = Path(__file__).resolve().parent / "r6_kinematics_raw.json"
DEFAULT_SUMMARY_CSV = Path(__file__).resolve().parent / "r6_kinematics_summary.csv"


def analyze_r6_payload(raw_payload: dict[str, Any]) -> dict[str, Any]:
    sessions = list(raw_payload.get("sessions") or [])
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in sessions:
        grouped[str(row["cohort"])].append(row)

    summary_rows: list[dict[str, Any]] = []
    for cohort, sub in grouped.items():
        n = len(sub)
        scored_pre32 = [score_m5_kinematics_diagnostic_row(r, tail_share_floor=0.32) for r in sub]
        scored_mid42 = [score_m5_kinematics_diagnostic_row(r, tail_share_floor=0.42) for r in sub]
        scored = [score_m5_kinematics_diagnostic_row(r) for r in sub]

        def pct(items: list[dict[str, Any]], key: str) -> float:
            return round(100.0 * sum(int(x[key]) for x in items) / n, 2)

        summary_rows.append(
            {
                "cohort": cohort,
                "role": str(sub[0].get("role") or ""),
                "n": n,
                "mean_centroid_px_med": round(float(statistics.median(float(r["mean_centroid_px"]) for r in sub)), 2),
                "hover_ms_med": round(float(statistics.median(float(r["hover_ms_med"]) for r in sub)), 1),
                "move_dt_cv_med": round(float(statistics.median(float(r["move_dt_cv"]) for r in sub)), 4),
                "fitts_tail_share_med": round(float(statistics.median(float(r["fitts_tail_time_share"]) for r in sub)), 4),
                "click_norm_spread_med": round(float(statistics.median(float(r["click_norm_spread"]) for r in sub)), 4),
                "sg20_centroid_pct": pct(scored, "sig_centroid_lock"),
                "sg20_behavior_pct": pct(scored, "sig_sg2_behavior"),
                "diag_uniform_dt_pct": pct(scored, "diag_uniform_dt"),
                "diag_non_fitts_pre32_pct": pct(scored_pre32, "diag_non_fitts_tail"),
                "diag_non_fitts_mid42_pct": pct(scored_mid42, "diag_non_fitts_tail"),
                "diag_non_fitts_tail_pct": pct(scored, "diag_non_fitts_tail"),
                "diag_m5_uniform_kinematics_pct": pct(scored, "diag_m5_uniform_kinematics"),
            }
        )

    return {"session_count": len(sessions), "summary_rows": summary_rows}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Analyze R6 M5 pure-choice micro-kinematics probe results")
    ap.add_argument("--raw-json", type=Path, default=DEFAULT_RAW_JSON)
    ap.add_argument("--summary-csv", type=Path, default=DEFAULT_SUMMARY_CSV)
    args = ap.parse_args(argv)

    raw_payload = json.loads(args.raw_json.read_text(encoding="utf-8"))
    res = analyze_r6_payload(raw_payload)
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
