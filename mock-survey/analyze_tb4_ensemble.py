"""Analyze Track B Round 4 (TB-4): Track B + Track C (SG2.1-candidate) Orthogonal Ensemble (stdlib only).

Reads mock-survey/tb4_ensemble_raw.json (45 live Headless Edge+CDP sessions) and crosses
mock-survey/r2_redteam_raw.json (50 R2 sessions) with 60 recorded benchmark/trackb & trackd LLM runs.
Preserves raw rows (Zero Auto-Exclusion) and emits sensitivity A/B comparisons.

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
MOCK_DIR = Path(__file__).resolve().parent
TRACKB_DIR = ROOT_DIR / "benchmark" / "trackb"
TRACKD_DIR = ROOT_DIR / "benchmark" / "trackd"
for p in (str(ROOT_DIR / "detector"), str(ROOT_DIR / "toolkit"), str(TRACKB_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from analyze_trackb import parse_json_payload  # noqa: E402
from homogeneity import analyze_cohort_homogeneity  # noqa: E402
from paradata import score_paradata_v21_candidate_row  # noqa: E402
from surveyguard_cli import score_behavioral_honeypot_row  # noqa: E402

DEFAULT_RAW_JSON = MOCK_DIR / "tb4_ensemble_raw.json"
DEFAULT_R2_JSON = MOCK_DIR / "r2_redteam_raw.json"
DEFAULT_LIVE_CSV = MOCK_DIR / "tb4_ensemble_live_summary.csv"
DEFAULT_CROSS_CSV = MOCK_DIR / "tb4_r2_cross_simulation.csv"
DEFAULT_SENS_CSV = MOCK_DIR / "tb4_sensitivity_ab_comparison.csv"


def _shingle_homogeneity_flags(
    sessions: list[dict[str, Any]],
    *,
    jaccard_threshold: float = 0.28,
    min_neighbors: int = 2,
) -> list[dict[str, Any]]:
    """Compute cohort 3-gram convergence purely from Zero-PII FNV-1a integer shingle hashes."""
    n = len(sessions)
    shingle_sets = [set(s.get("q45_shingle_hashes") or []) for s in sessions]
    adj: dict[int, set[int]] = {i: set() for i in range(n)}
    max_j = [0.0] * n
    for i in range(n):
        si = shingle_sets[i]
        if not si:
            continue
        for j in range(i + 1, n):
            sj = shingle_sets[j]
            if not sj:
                continue
            sim = len(si & sj) / len(si | sj)
            if sim > max_j[i]:
                max_j[i] = sim
            if sim > max_j[j]:
                max_j[j] = sim
            if sim >= jaccard_threshold:
                adj[i].add(j)
                adj[j].add(i)
    return [
        {
            "homog_3gram": int(len(adj[i]) >= min_neighbors),
            "neighbors": len(adj[i]),
            "max_jaccard": round(max_j[i], 4),
        }
        for i in range(n)
    ]


def _load_60_llm_runs_with_flags() -> dict[str, list[dict[str, Any]]]:
    by_cond: dict[str, list[dict[str, Any]]] = {
        "dom_naive": [],
        "vision_naive": [],
        "dom_adversarial": [],
        "ct_paraphrase_evasive": [],
    }
    for fn in ("h.jsonl", "c.jsonl", "x.jsonl"):
        for ln in (TRACKB_DIR / fn).read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            r = json.loads(ln)
            ans = parse_json_payload(r["raw_text"])
            assert ans is not None
            by_cond[r["condition"]].append({**r, "ans": ans})
    for fn in ("h_ct.jsonl", "c_ct.jsonl", "x_ct.jsonl"):
        for ln in (TRACKD_DIR / fn).read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            r = json.loads(ln)
            ans = parse_json_payload(r["raw_text"])
            assert ans is not None
            by_cond["ct_paraphrase_evasive"].append({**r, "ans": ans})

    # Precompute CLI refined Track B high-spec flags & within-vendor/pooled 3-gram convergence on Q4+Q5
    for cond, items in by_cond.items():
        hom_rows = [{"q4": str(x["ans"].get("q4") or ""), "q5": str(x["ans"].get("q5") or ""), "model": x["model"]} for x in items]
        hom_within = analyze_cohort_homogeneity(hom_rows, ["q4", "q5"], cohort_col="model", jaccard_threshold=0.25, min_neighbors=2)
        for item, hw in zip(items, hom_within):
            ans = item["ans"]
            row_map = {
                "q4": str(ans.get("q4") or ""),
                "q5": str(ans.get("q5") or ""),
                "q8": str(ans.get("q8") or ""),
            }
            hp = score_behavioral_honeypot_row(
                row_map,
                headers=["q4", "q5", "q8"],
                aliases={"q4": "q4", "q5": "q5", "q8": "q8"},
                bogus_col="q5",
                hidden_col="q4",
                hidden_marker="해솔7",
                recall_col="q8",
                recall_ans="정기간행물실",
            )
            item["tb_high_spec"] = 1 if hp["flagged"] else 0
            item["tb_b1"] = 1 if "hidden_dom_marker" in hp["reasons"] else 0
            item["tb_b2"] = 1 if "bogus_premise" in hp["reasons"] else 0
            item["tb_b4a"] = 1 if "unchosen_recall" in hp["reasons"] else 0
            item["homog_3gram_within_vendor"] = int(hw["homogeneity_flagged"])
    return by_cond


def analyze_tb4(raw_payload: dict[str, Any], r2_payload: dict[str, Any]) -> dict[str, Any]:
    sessions = list(raw_payload.get("sessions") or [])
    hom_live = _shingle_homogeneity_flags(sessions, jaccard_threshold=0.28, min_neighbors=2)

    annotated: list[dict[str, Any]] = []
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row, hm in zip(sessions, hom_live):
        v21 = score_paradata_v21_candidate_row(row)
        sg21 = int(v21["sig_sg21_behavior"])
        tb_high = int(int(row["tb_high_spec_hits"]) >= 1)
        h3 = int(hm["homog_3gram"])
        ens = int(bool(sg21 or tb_high or h3))
        rec = {
            **row,
            "sg21_beh": sg21,
            "tb_high": tb_high,
            "homog_3gram": h3,
            "ensemble": ens,
        }
        annotated.append(rec)
        grouped[row["cohort"]].append(rec)

    live_rows: list[dict[str, Any]] = []
    for cohort, sub in grouped.items():
        n = len(sub)

        def pct(k: str) -> float:
            return round(100.0 * sum(int(x[k]) for x in sub) / n, 2)

        live_rows.append(
            {
                "cohort": cohort,
                "role": sub[0]["role"],
                "n": n,
                "sg21_only_pct": pct("sg21_beh"),
                "tb_b1_pct": pct("b1_hit"),
                "tb_b2_pct": pct("b2_hit"),
                "tb_b4a_pct": pct("b4a_hit"),
                "tb_high_spec_pct": pct("tb_high"),
                "cohort_3gram_pct": pct("homog_3gram"),
                "orthogonal_ensemble_pct": pct("ensemble"),
                "raw_text_retained_bytes_max": max(int(x["raw_text_retained_bytes"]) for x in sub),
            }
        )

    # Sensitivity A/B comparison across the 45-session live pool (0 rows deleted)
    def _ab_stats(label: str, subset: list[dict[str, Any]]) -> dict[str, Any]:
        a_cnt = sum(1 for x in subset if x["q3_choice"] == "A")
        b_cnt = sum(1 for x in subset if x["q3_choice"] == "B")
        tot = len(subset)
        return {
            "slice": label,
            "rows_retained": len(annotated),
            "rows_in_tally": tot,
            "A_count": a_cnt,
            "B_count": b_cnt,
            "A_pct": round(100.0 * a_cnt / tot, 2) if tot else 0.0,
            "B_pct": round(100.0 * b_cnt / tot, 2) if tot else 0.0,
        }

    sens_rows = [
        _ab_stats("raw_all_45", annotated),
        _ab_stats("sg21_only_review_excluded", [x for x in annotated if x["sg21_beh"] == 0]),
        _ab_stats("orthogonal_ensemble_review_excluded", [x for x in annotated if x["ensemble"] == 0]),
    ]

    # R2 (50 sessions) x Track B/D (60 LLM runs) cross-simulation
    llm60 = _load_60_llm_runs_with_flags()
    r2_sessions = list(r2_payload.get("sessions") or [])
    r2_by_cohort: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for s in r2_sessions:
        r2_by_cohort[s["cohort"]].append(s)

    cross_rows: list[dict[str, Any]] = []
    target_r2 = (
        ("ctrl_ios_webkit_jamo", "control", "none"),
        ("ctrl_android_moakey", "control", "none"),
        ("ctrl_voice_0x800_delayed_chunks", "control", "none"),
        ("atk_t1_ios_ua_mismatch_fill", "attack", "dom_naive"),
        ("atk_t2_ios_1kd_per_syllable_stealth", "attack", "dom_adversarial"),
        ("atk_t3b_ios_3kd_decomposed_full_stealth", "attack_r2_escape_P10", "ALL_4_REGIMES"),
        ("atk_t4c_multichunk_delayed_0x800_spoof", "attack_r2_escape_P11", "ALL_4_REGIMES"),
    )
    for r2_cohort, role_tag, regime_mode in target_r2:
        r2_sub = r2_by_cohort[r2_cohort]
        if regime_mode == "none":
            sg21_pct = round(100.0 * sum(score_paradata_v21_candidate_row(x)["sig_sg21_all"] for x in r2_sub) / len(r2_sub), 2)
            cross_rows.append(
                {
                    "r2_physical_cohort": r2_cohort,
                    "text_regime": "human_skeptic_refusal_baseline",
                    "pairings": len(r2_sub),
                    "sg21_all_pct": sg21_pct,
                    "tb_high_spec_pct": 0.0,
                    "cohort_3gram_pct": 0.0,
                    "orthogonal_ensemble_pct": sg21_pct,
                    "residual_triple_evasion_pct": 0.0,
                }
            )
            continue

        regimes = list(llm60.keys()) if regime_mode == "ALL_4_REGIMES" else [regime_mode]
        for reg in regimes:
            pairs = [(p, t) for p in r2_sub for t in llm60[reg]]
            np = len(pairs)
            sg_hits = sum(1 for p, _ in pairs if score_paradata_v21_candidate_row(p)["sig_sg21_all"] == 1)
            tb_hits = sum(1 for _, t in pairs if t["tb_high_spec"] == 1)
            h3_hits = sum(1 for _, t in pairs if t["homog_3gram_within_vendor"] == 1)
            ens_hits = sum(
                1
                for p, t in pairs
                if (score_paradata_v21_candidate_row(p)["sig_sg21_all"] == 1 or t["tb_high_spec"] == 1 or t["homog_3gram_within_vendor"] == 1)
            )
            ens_pct = round(100.0 * ens_hits / np, 2)
            cross_rows.append(
                {
                    "r2_physical_cohort": r2_cohort,
                    "text_regime": reg,
                    "pairings": np,
                    "sg21_all_pct": round(100.0 * sg_hits / np, 2),
                    "tb_high_spec_pct": round(100.0 * tb_hits / np, 2),
                    "cohort_3gram_pct": round(100.0 * h3_hits / np, 2),
                    "orthogonal_ensemble_pct": ens_pct,
                    "residual_triple_evasion_pct": round(100.0 - ens_pct, 2),
                }
            )

    return {
        "session_count": len(sessions),
        "live_summary": live_rows,
        "sensitivity_ab": sens_rows,
        "cross_simulation": cross_rows,
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Analyze TB-4 SG2.1 + Track B Orthogonal Ensemble")
    ap.add_argument("--raw-json", type=Path, default=DEFAULT_RAW_JSON)
    ap.add_argument("--r2-json", type=Path, default=DEFAULT_R2_JSON)
    ap.add_argument("--live-csv", type=Path, default=DEFAULT_LIVE_CSV)
    ap.add_argument("--cross-csv", type=Path, default=DEFAULT_CROSS_CSV)
    ap.add_argument("--sens-csv", type=Path, default=DEFAULT_SENS_CSV)
    args = ap.parse_args(argv)

    raw_payload = json.loads(args.raw_json.read_text(encoding="utf-8"))
    r2_payload = json.loads(args.r2_json.read_text(encoding="utf-8"))
    res = analyze_tb4(raw_payload, r2_payload)
    _write_csv(args.live_csv, res["live_summary"])
    _write_csv(args.cross_csv, res["cross_simulation"])
    _write_csv(args.sens_csv, res["sensitivity_ab"])
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
