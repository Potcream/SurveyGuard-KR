"""Evaluate Milestone 3 cognitive-trap + behavioral/device paradata detectors."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from detect import compute_longstring  # noqa: E402


def _as_int(val: object, default: int = 0) -> int:
    try:
        return int(float(val))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _as_float(val: object, default: float = 0.0) -> float:
    try:
        return float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def score_paradata_row(
    row: dict,
    *,
    min_total_ms: int = 15000,
    min_screen_floor_ms: int = 350,
    flat_cv_threshold: float = 0.08,
    flat_cv_max_ms: int = 35000,
    straightline_min: int = 5,
) -> dict:
    """Compute content, cognitive-trap, behavioral, environment, and combined flags for one row."""
    used_switch = _as_int(row.get("used_switch"))
    elapsed_ms = _as_int(row.get("elapsed_ms"))
    min_ms = _as_int(row.get("min_screen_ms"))
    cv_ms = _as_float(row.get("cv_screen_ms"))
    pointer_moves = _as_int(row.get("pointer_moves"))
    zero_clicks = _as_int(row.get("zero_coord_clicks"))
    paste_cnt = _as_int(row.get("paste_count"))
    webdriver = _as_int(row.get("webdriver"))
    ua_headless = _as_int(row.get("ua_headless"))
    dev_mismatch = _as_int(row.get("device_mismatch"))

    longstring = compute_longstring(str(row.get("response") or ""), str(row.get("variant") or "D"))
    sig_content = int(row.get("consistency") == "conflict" or longstring >= straightline_min)
    sig_trap_fail = int(row.get("check_status") == "fail")
    sig_trap_nonpass = int(row.get("check_status") in ("fail", "unsure", "missing"))
    sig_switch_audit = int(used_switch == 1 or row.get("check_status") == "na")

    sig_env = int(bool(webdriver or ua_headless or dev_mismatch))
    sig_pointer = int((pointer_moves == 0 and used_switch == 0) or zero_clicks > 0 or paste_cnt > 0)
    sig_cadence = int(
        min_ms < min_screen_floor_ms
        or elapsed_ms < min_total_ms
        or (cv_ms < flat_cv_threshold and elapsed_ms < flat_cv_max_ms)
    )
    sig_behavior_only = int(bool(sig_pointer or sig_cadence))
    sig_paradata_all = int(bool(sig_env or sig_behavior_only))
    sig_combined_all = int(bool(sig_trap_fail or sig_paradata_all))
    sig_combined_stealth = int(bool(sig_trap_fail or sig_behavior_only))

    return {
        **row,
        "longstring": longstring,
        "sig_content": sig_content,
        "sig_trap_fail": sig_trap_fail,
        "sig_trap_nonpass": sig_trap_nonpass,
        "sig_switch_audit": sig_switch_audit,
        "sig_env": sig_env,
        "sig_pointer": sig_pointer,
        "sig_cadence": sig_cadence,
        "sig_paradata_behavior_only": sig_behavior_only,
        "sig_paradata_all": sig_paradata_all,
        "sig_combined_stealth": sig_combined_stealth,
        "sig_combined_all": sig_combined_all,
    }


def summarize_paradata(rows: list[dict], group_key: str = "cohort") -> list[dict]:
    annotated = [score_paradata_row(r) for r in rows]
    groups: list[str] = []
    for r in annotated:
        g = str(r.get(group_key) or "all")
        if g not in groups:
            groups.append(g)

    out: list[dict] = []
    for g in groups:
        sub = [r for r in annotated if str(r.get(group_key) or "all") == g]
        n = len(sub)
        if not n:
            continue

        def pct(col: str) -> float:
            return round(100.0 * sum(int(r[col]) for r in sub) / n, 2)

        fail_rate = sum(int(r["sig_trap_fail"]) for r in sub) / n
        two_trap_proj = round(100.0 * (1.0 - (1.0 - fail_rate) ** 2), 2)
        out.append(
            {
                group_key: g,
                "n": n,
                "content_only_pct": pct("sig_content"),
                "cognitive_trap_fail_pct": pct("sig_trap_fail"),
                "cognitive_trap_nonpass_pct": pct("sig_trap_nonpass"),
                "two_trap_projected_pct": two_trap_proj,
                "paradata_env_pct": pct("sig_env"),
                "paradata_pointer_pct": pct("sig_pointer"),
                "paradata_cadence_pct": pct("sig_cadence"),
                "paradata_behavior_only_pct": pct("sig_paradata_behavior_only"),
                "paradata_all_pct": pct("sig_paradata_all"),
                "combined_stealth_pct": pct("sig_combined_stealth"),
                "combined_hardened_pct": pct("sig_combined_all"),
                "na_switch_audit_count": sum(int(r["sig_switch_audit"]) for r in sub),
            }
        )
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paradata_csv", type=Path)
    parser.add_argument("--group-by", default="replay_mode")
    args = parser.parse_args()
    with args.paradata_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    print(json.dumps(summarize_paradata(rows, group_key=args.group_by), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
