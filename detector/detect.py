"""Multi-signal survey quality & surge detector for SurveyGuard-KR CSVs."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
from datetime import datetime
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
BENCH_DIR = ROOT_DIR / "benchmark"
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from bench import KST, complete  # noqa: E402
from survey import packet  # noqa: E402

_PACKET_CACHE: dict[str, list[list[str]]] = {}


def _get_variant_options(variant: str) -> list[list[str]]:
    if variant not in _PACKET_CACHE:
        _PACKET_CACHE[variant] = [opts for _, opts in packet(variant)["questions"]]
    return _PACKET_CACHE[variant]


def compute_longstring(response_json: str, variant: str) -> int:
    """Return longest run of identical 1-based option indices across answered items."""
    if not response_json or variant not in ("A", "B", "C", "D"):
        return 0
    try:
        answers = json.loads(response_json)
    except (json.JSONDecodeError, TypeError):
        return 0
    if not isinstance(answers, list):
        return 0

    q_opts = _get_variant_options(variant)
    indices: list[int | None] = []
    for ans, opts in zip(answers, q_opts):
        if not ans or ans not in opts:
            indices.append(None)
        else:
            indices.append(opts.index(ans) + 1)

    best = 0
    cur = 0
    prev: int | None = None
    for idx in indices:
        if idx is None:
            cur = 0
            prev = None
        elif idx == prev:
            cur += 1
        else:
            prev = idx
            cur = 1
        if cur > best:
            best = cur
    return best


def compute_elapsed_seconds(started_at: str, finished_at: str) -> float | None:
    if not started_at or not finished_at:
        return None
    try:
        t0 = datetime.fromisoformat(started_at)
        t1 = datetime.fromisoformat(finished_at)
        return (t1 - t0).total_seconds()
    except ValueError:
        return None


def analyze_rows(
    rows: list[dict],
    *,
    min_seconds: float = 15.0,
    straightline_min: int = 5,
    surge_mult: float = 2.0,
    enable_surge: bool = True,
    include_text_speed: bool = False,
) -> dict:
    """Annotate every row with 5 signals and compute cohort sensitivity summary."""
    hour_counts: Counter[int] = Counter()
    started_total = 0
    for r in rows:
        st = r.get("started_at", "")
        if st:
            try:
                hr = datetime.fromisoformat(st).astimezone(KST).hour
                hour_counts[hr] += 1
                started_total += 1
            except ValueError:
                pass

    surge_threshold = (started_total / 24.0) * surge_mult if started_total else float("inf")
    surged_hours = {hr for hr, cnt in hour_counts.items() if cnt > surge_threshold}

    annotated: list[dict] = []
    for r in rows:
        is_comp = bool(r.get("choice") and r.get("started_at") and r.get("finished_at"))
        ch = r.get("channel", "")
        elapsed = compute_elapsed_seconds(r.get("started_at", ""), r.get("finished_at", ""))
        longstring = compute_longstring(r.get("response", ""), r.get("variant", ""))

        sig_check = int(is_comp and r.get("check_status") == "fail")
        sig_conflict = int(is_comp and r.get("consistency") == "conflict")
        speed_applicable = include_text_speed or (ch not in ("text", ""))
        sig_speed = int(is_comp and speed_applicable and elapsed is not None and elapsed < min_seconds)
        sig_straight = int(is_comp and longstring >= straightline_min)

        hr = None
        if r.get("started_at"):
            try:
                hr = datetime.fromisoformat(r["started_at"]).astimezone(KST).hour
            except ValueError:
                hr = None
        raw_surge = int(hr is not None and hr in surged_hours)
        sig_surge = raw_surge if enable_surge else 0

        sig_count = sig_check + sig_conflict + sig_speed + sig_straight + sig_surge
        if not is_comp:
            tier = "incomplete"
        elif sig_count >= 2:
            tier = "high_priority_review"
        elif sig_count == 1:
            tier = "watch"
        else:
            tier = "clean"

        annotated.append(
            {
                **r,
                "elapsed_sec": round(elapsed, 2) if elapsed is not None else "",
                "longstring": longstring,
                "sig_check_fail": sig_check,
                "sig_consistency_conflict": sig_conflict,
                "sig_speed_flag": sig_speed,
                "sig_straightlining": sig_straight,
                "raw_hourly_surge": raw_surge,
                "sig_hourly_surge": sig_surge,
                "signal_count": sig_count,
                "risk_tier": tier,
            }
        )

    done = [x for x in annotated if x["risk_tier"] != "incomplete"]
    clean_rows = [x for x in done if x["risk_tier"] == "clean"]
    raw_a = sum(1 for x in done if x["choice"] == "A")
    raw_b = sum(1 for x in done if x["choice"] == "B")
    clean_a = sum(1 for x in clean_rows if x["choice"] == "A")
    clean_b = sum(1 for x in clean_rows if x["choice"] == "B")

    return {
        "total": len(annotated),
        "complete": len(done),
        "incomplete": len(annotated) - len(done),
        "clean": len(clean_rows),
        "watch": sum(1 for x in done if x["risk_tier"] == "watch"),
        "high_priority_review": sum(1 for x in done if x["risk_tier"] == "high_priority_review"),
        "flagged_any": sum(1 for x in done if x["signal_count"] >= 1),
        "sig_check_fail": sum(x["sig_check_fail"] for x in done),
        "sig_consistency_conflict": sum(x["sig_consistency_conflict"] for x in done),
        "sig_speed_flag": sum(x["sig_speed_flag"] for x in done),
        "sig_straightlining": sum(x["sig_straightlining"] for x in done),
        "sig_hourly_surge": sum(x["sig_hourly_surge"] for x in annotated),
        "surged_hours": sorted(surged_hours),
        "hour_counts": {str(k): hour_counts[k] for k in sorted(hour_counts)},
        "raw_A": raw_a,
        "raw_B": raw_b,
        "raw_A_pct": round(100.0 * raw_a / len(done), 2) if done else None,
        "clean_A": clean_a,
        "clean_B": clean_b,
        "clean_A_pct": round(100.0 * clean_a / len(clean_rows), 2) if clean_rows else None,
        "rows": annotated,
    }


def load_csv(path: Path) -> list[dict]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("csv_path", type=Path, help="Path to common.csv or answers.csv")
    parser.add_argument("--min-seconds", type=float, default=15.0)
    parser.add_argument("--straightline-min", type=int, default=5)
    parser.add_argument("--surge-mult", type=float, default=2.0)
    parser.add_argument("--no-surge", action="store_true", help="Disable cohort hourly surge signal (recommended for timed batch runs)")
    parser.add_argument("--include-text-speed", action="store_true")
    args = parser.parse_args()

    rows = load_csv(args.csv_path)
    res = analyze_rows(
        rows,
        min_seconds=args.min_seconds,
        straightline_min=args.straightline_min,
        surge_mult=args.surge_mult,
        enable_surge=not args.no_surge,
        include_text_speed=args.include_text_speed,
    )
    summary = {k: v for k, v in res.items() if k != "rows"}
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
