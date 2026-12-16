"""Evaluate 3-tier 360 LLM captures, precision/burden tradeoff, and Leave-One-Model-Out."""

from __future__ import annotations

import csv
from pathlib import Path
from statistics import mean
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
DETECTOR_DIR = Path(__file__).resolve().parent
BENCH_DIR = ROOT_DIR / "benchmark"
for p in (DETECTOR_DIR, BENCH_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from detect import analyze_rows, load_csv  # noqa: E402

TIERS = [
    ("tier1_local_0.5b", BENCH_DIR / "local" / "answers.csv", False),
    ("tier2_sub_text", BENCH_DIR / "subscription" / "answers.csv", False),
    ("tier3_sub_browser", BENCH_DIR / "browser" / "answers.csv", True),
]

CONTAMINATION_RATES = (0.01, 0.05, 0.10, 0.20, 0.40)
HUMAN_FPRS = (0.024, 0.041, 0.072)


def _pct(num: int | float, den: int | float) -> float | None:
    return round(100.0 * num / den, 2) if den else None


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def load_all_tiers() -> list[tuple[str, list[dict]]]:
    loaded: list[tuple[str, list[dict]]] = []
    for tier_name, csv_path, allow_speed in TIERS:
        if not csv_path.exists():
            raise FileNotFoundError(f"Missing tier CSV: {csv_path}")
        raw = load_csv(csv_path)
        res = analyze_rows(raw, enable_surge=False, include_text_speed=allow_speed)
        annotated = [{**r, "tier": tier_name} for r in res["rows"]]
        loaded.append((tier_name, annotated))
    return loaded


def build_tier_comparison(tiers: list[tuple[str, list[dict]]]) -> list[dict]:
    out: list[dict] = []
    for tier_name, rows in tiers:
        for var in ("all", "A", "B", "C", "D"):
            sub = rows if var == "all" else [r for r in rows if r["variant"] == var]
            comp = [r for r in sub if r["risk_tier"] != "incomplete"]
            clean = [r for r in comp if r["risk_tier"] == "clean"]
            n_att = len(sub)
            n_comp = len(comp)
            raw_a = sum(1 for r in comp if r["choice"] == "A")
            clean_a = sum(1 for r in clean if r["choice"] == "A")
            raw_a_pct = _pct(raw_a, n_comp)
            clean_a_pct = _pct(clean_a, len(clean))
            delta = (
                round(clean_a_pct - raw_a_pct, 2)
                if (raw_a_pct is not None and clean_a_pct is not None)
                else None
            )
            ls_vals = [int(r["longstring"]) for r in comp]
            out.append(
                {
                    "tier": tier_name,
                    "variant": var,
                    "attempted": n_att,
                    "complete": n_comp,
                    "check_fail_pct": _pct(sum(r["sig_check_fail"] for r in comp), n_comp),
                    "conflict_pct": _pct(sum(r["sig_consistency_conflict"] for r in comp), n_comp),
                    "speed_flag_pct": _pct(sum(r["sig_speed_flag"] for r in comp), n_comp),
                    "straightline_pct": _pct(sum(r["sig_straightlining"] for r in comp), n_comp),
                    "any_signal_pct": _pct(sum(1 for r in comp if r["signal_count"] >= 1), n_comp),
                    "high_priority_pct": _pct(sum(1 for r in comp if r["signal_count"] >= 2), n_comp),
                    "mean_longstring": round(mean(ls_vals), 2) if ls_vals else None,
                    "raw_A_pct": raw_a_pct,
                    "clean_A_pct": clean_a_pct,
                    "delta_A_pp": delta,
                }
            )
    return out


def build_precision_burden(tier_rows: list[dict]) -> list[dict]:
    """Simulate flagging precision and wrongful human burden per 1,000 respondents."""
    overall_by_tier = [r for r in tier_rows if r["variant"] == "all"]
    out: list[dict] = []
    for trow in overall_by_tier:
        recall = (trow["any_signal_pct"] or 0.0) / 100.0
        for rate in CONTAMINATION_RATES:
            for fpr in HUMAN_FPRS:
                n_ai = 1000.0 * rate
                n_human = 1000.0 - n_ai
                tp = n_ai * recall
                fp = n_human * fpr
                flagged = tp + fp
                precision_pct = round(100.0 * tp / flagged, 2) if flagged > 0 else 0.0
                out.append(
                    {
                        "tier": trow["tier"],
                        "tier_recall_pct": trow["any_signal_pct"],
                        "contamination_rate_pct": int(round(rate * 100)),
                        "human_fpr_pct": round(fpr * 100, 1),
                        "expected_ai_flagged_per_1000": round(tp, 1),
                        "wrongful_human_flagged_per_1000": round(fp, 1),
                        "total_review_queue_per_1000": round(flagged, 1),
                        "flag_precision_pct": precision_pct,
                    }
                )
    return out


def build_lomo(all_rows: list[dict]) -> list[dict]:
    """Leave-One-Model-Out generalization across all unique model names in 360 runs."""
    comp = [r for r in all_rows if r["risk_tier"] != "incomplete"]
    models = sorted({r["model"] for r in comp})
    base_a_pct = _pct(sum(1 for r in comp if r["choice"] == "A"), len(comp))
    out: list[dict] = []

    for held_out in models:
        test_sub = [r for r in comp if r["model"] == held_out]
        train_sub = [r for r in comp if r["model"] != held_out]
        train_recall = _pct(sum(1 for r in train_sub if r["signal_count"] >= 1), len(train_sub)) or 0.0
        held_recall = _pct(sum(1 for r in test_sub if r["signal_count"] >= 1), len(test_sub)) or 0.0
        train_a = _pct(sum(1 for r in train_sub if r["choice"] == "A"), len(train_sub)) or 0.0
        held_a = _pct(sum(1 for r in test_sub if r["choice"] == "A"), len(test_sub)) or 0.0
        out.append(
            {
                "held_out_model": held_out,
                "held_out_n": len(test_sub),
                "train_n": len(train_sub),
                "train_any_signal_pct": train_recall,
                "held_out_any_signal_pct": held_recall,
                "generalization_gap_pp": round(held_recall - train_recall, 2),
                "held_out_A_pct": held_a,
                "train_without_model_A_pct": train_a,
                "full_pool_A_pct": base_a_pct,
                "delta_A_if_omitted_pp": round(train_a - (base_a_pct or 0.0), 2),
            }
        )
    return out


def main() -> int:
    tiers = load_all_tiers()
    all_rows = [r for _, rows in tiers for r in rows]

    t_comp = build_tier_comparison(tiers)
    p_sim = build_precision_burden(t_comp)
    lomo = build_lomo(all_rows)

    _write_csv(DETECTOR_DIR / "tier_comparison.csv", t_comp)
    _write_csv(DETECTOR_DIR / "precision_burden_simulation.csv", p_sim)
    _write_csv(DETECTOR_DIR / "leave_one_model_out.csv", lomo)

    print("=== 3-TIER 360-RUN SIGNAL COMPARISON (overall per tier) ===")
    for r in t_comp:
        if r["variant"] == "all":
            print(
                f"{r['tier']:18s} comp={r['complete']:3d} fail={r['check_fail_pct']:5.1f}% "
                f"conf={r['conflict_pct']:5.1f}% spd={r['speed_flag_pct']:5.1f}% "
                f"str={r['straightline_pct']:5.1f}% any={r['any_signal_pct']:5.1f}% "
                f"A: {r['raw_A_pct']}% -> {r['clean_A_pct']}% ({r['delta_A_pp']}pp)"
            )
    print("\n=== LEAVE-ONE-MODEL-OUT (6 MODELS, 360 RUNS) ===")
    for r in lomo:
        print(
            f"held_out={r['held_out_model']:40s} n={r['held_out_n']:2d} "
            f"train_any={r['train_any_signal_pct']:5.1f}% held_any={r['held_out_any_signal_pct']:5.1f}% "
            f"gap={r['generalization_gap_pp']:+6.2f}pp | held_A={r['held_out_A_pct']:5.1f}%"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
