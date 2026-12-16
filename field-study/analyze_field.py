"""Analyze ongoing public-sector survey vulnerabilities and closed municipal vote reversal risk."""

from __future__ import annotations

from collections import Counter, defaultdict
import csv
from pathlib import Path

FIELD_DIR = Path(__file__).resolve().parent
ONGOING_CSV = FIELD_DIR / "ongoing_public_surveys.csv"
CLOSED_CSV = FIELD_DIR / "closed_public_surveys.csv"
VULN_CSV = FIELD_DIR / "platform_vulnerability_summary.csv"
REVERSAL_CSV = FIELD_DIR / "reversal_simulation.csv"

STRONG_AUTH_GATES = {"gov_unified_login", "portal_or_sns_login", "sms_or_sns_auth"}
CONCENTRATION_RATIO = 0.65
RATES = (0.01, 0.05, 0.10, 0.20)

VULN_FIELDS = [
    "platform",
    "survey_count",
    "ai_ban_count",
    "ai_ban_pct",
    "weak_or_no_auth_count",
    "weak_or_no_auth_pct",
    "first_come_count",
    "repeat_or_screener_flaw_count",
    "attention_check_count",
    "missing_attention_check_pct",
    "avg_flaws_per_survey",
]

REV_FIELDS = [
    "cohort",
    "contamination_rate_pct",
    "question_count",
    "baseline_ties",
    "opt1_bias_65_flips",
    "opt1_bias_65_flip_pct",
    "runnerup_65_flips",
    "runnerup_65_flip_pct",
]


def _pct(num: int, den: int) -> float:
    return round(100.0 * num / den, 2) if den else 0.0


def build_platform_vulnerability(ongoing_rows: list[dict]) -> list[dict]:
    by_plat: dict[str, list[dict]] = defaultdict(list)
    for row in ongoing_rows:
        by_plat[row["platform"]].append(row)

    ordered = sorted(by_plat.items(), key=lambda kv: (-len(kv[1]), kv[0]))
    groups = [("all", ongoing_rows), *ordered]
    out: list[dict] = []

    for plat, subset in groups:
        n = len(subset)
        ai_ban = sum(1 for r in subset if int(r["ai_ban_notice"]) == 1)
        weak_auth = sum(1 for r in subset if r["auth_gate"] not in STRONG_AUTH_GATES)
        first_come = sum(1 for r in subset if r["incentive_type"] == "first_come")
        repeat_or_sq = sum(
            1
            for r in subset
            if any(
                tag in r["design_flaws"]
                for tag in ("repeat_submit_not_blocked", "no_login_duplicate", "reentry_after_sq_fail")
            )
        )
        attn = sum(1 for r in subset if int(r["attention_check_present"]) == 1)
        total_flaws = sum(len([t for t in r["design_flaws"].split(";") if t.strip()]) for r in subset)
        out.append(
            {
                "platform": plat,
                "survey_count": n,
                "ai_ban_count": ai_ban,
                "ai_ban_pct": _pct(ai_ban, n),
                "weak_or_no_auth_count": weak_auth,
                "weak_or_no_auth_pct": _pct(weak_auth, n),
                "first_come_count": first_come,
                "repeat_or_screener_flaw_count": repeat_or_sq,
                "attention_check_count": attn,
                "missing_attention_check_pct": _pct(n - attn, n),
                "avg_flaws_per_survey": round(total_flaws / n, 2) if n else 0.0,
            }
        )
    return out


def simulate_reversals(closed_rows: list[dict]) -> list[dict]:
    questions: dict[tuple[str, str, int], list[dict]] = defaultdict(list)
    for r in closed_rows:
        questions[(r["site_code"], r["survey_id"], int(r["question_no"]))].append(r)

    q_items = list(questions.values())
    cohorts = {
        "all_policy_questions": q_items,
        "small_sample_n_le_50": [opts for opts in q_items if int(opts[0]["question_total_votes"]) <= 50],
        "tight_margin_le_10pct": [opts for opts in q_items if float(opts[0]["margin_to_second_pct"]) <= 10.0],
    }

    out: list[dict] = []
    for cohort_name, cohort_qs in cohorts.items():
        q_count = len(cohort_qs)
        ties = sum(1 for opts in cohort_qs if int(opts[0]["margin_to_second_votes"]) == 0)
        for rate in RATES:
            opt1_flips = 0
            runnerup_flips = 0
            for opts in cohort_qs:
                n_votes = int(opts[0]["question_total_votes"])
                k_injected = n_votes * rate / (1.0 - rate)
                k_primary = CONCENTRATION_RATIO * k_injected
                k_secondary = (1.0 - CONCENTRATION_RATIO) * k_injected

                ranked = sorted(opts, key=lambda o: (-int(o["votes"]), int(o["option_index"])))
                top_v = float(ranked[0]["votes"])
                second_v = float(ranked[1]["votes"])

                # Scenario 1: ~65% position bias on Option 1 vs incumbent leader
                opt1 = next((o for o in opts if int(o["option_index"]) == 1), None)
                if opt1 is not None and float(opt1["votes"]) < top_v:
                    if float(opt1["votes"]) + k_primary > top_v:
                        opt1_flips += 1

                # Scenario 2: ~65% concentrated contamination favoring runner-up vs 35% on leader
                if second_v + k_primary > top_v + k_secondary:
                    runnerup_flips += 1

            out.append(
                {
                    "cohort": cohort_name,
                    "contamination_rate_pct": int(round(rate * 100)),
                    "question_count": q_count,
                    "baseline_ties": ties,
                    "opt1_bias_65_flips": opt1_flips,
                    "opt1_bias_65_flip_pct": _pct(opt1_flips, q_count),
                    "runnerup_65_flips": runnerup_flips,
                    "runnerup_65_flip_pct": _pct(runnerup_flips, q_count),
                }
            )
    return out


def write_csv(path: Path, rows: list[dict], fields: list[str]) -> None:
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=fields)
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    with ONGOING_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        ongoing_rows = list(csv.DictReader(fh))
    with CLOSED_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        closed_rows = list(csv.DictReader(fh))

    vuln_rows = build_platform_vulnerability(ongoing_rows)
    rev_rows = simulate_reversals(closed_rows)
    write_csv(VULN_CSV, vuln_rows, VULN_FIELDS)
    write_csv(REVERSAL_CSV, rev_rows, REV_FIELDS)

    print("=== PLATFORM VULNERABILITY SUMMARY ===")
    for r in vuln_rows:
        print(
            f"{r['platform']:14s} n={r['survey_count']:2d} ai_ban={r['ai_ban_count']:2d}({r['ai_ban_pct']:5.1f}%) "
            f"weak_auth={r['weak_or_no_auth_count']:2d}({r['weak_or_no_auth_pct']:5.1f}%) "
            f"first_come={r['first_come_count']:2d} repeat/sq={r['repeat_or_screener_flaw_count']:2d} "
            f"no_attn={r['missing_attention_check_pct']:5.1f}%"
        )
    print("\n=== REVERSAL SIMULATION ===")
    for r in rev_rows:
        print(
            f"{r['cohort']:22s} @{r['contamination_rate_pct']:2d}%: "
            f"opt1_65={r['opt1_bias_65_flips']:3d}/{r['question_count']} ({r['opt1_bias_65_flip_pct']:5.2f}%) | "
            f"runnerup_65={r['runnerup_65_flips']:3d}/{r['question_count']} ({r['runnerup_65_flip_pct']:5.2f}%)"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
