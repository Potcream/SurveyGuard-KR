"""Analyze Track B Round 5 (TB-5): mode-collapse phase transition, NFD parity, & campaign synthesis (stdlib only).

Reads existing benchmark/trackb/, benchmark/trackd/, auditor/, and mock-survey/tb* artifacts
read-only (never modifies benchmark/trackb/ or benchmark/trackd/ outputs) and writes:
- mock-survey/trackb_mode_collapse_phase.csv
- mock-survey/trackb_campaign_synthesis.csv

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import csv
from pathlib import Path
import sys
import unicodedata
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
MOCK_DIR = Path(__file__).resolve().parent
BENCH_DIR = ROOT_DIR / "benchmark"
AUDITOR_DIR = ROOT_DIR / "auditor"

for p in (str(ROOT_DIR / "detector"), str(BENCH_DIR / "trackb"), str(BENCH_DIR / "trackd")):
    if p not in sys.path:
        sys.path.insert(0, p)

from analyze_trackd import build_copytype_records, build_diverse_human_pool  # noqa: E402
from homogeneity import analyze_cohort_homogeneity  # noqa: E402

OUT_PHASE_CSV = MOCK_DIR / "trackb_mode_collapse_phase.csv"
OUT_SYNTHESIS_CSV = MOCK_DIR / "trackb_campaign_synthesis.csv"
TEXT_COLS = ("q4", "q5", "q10")


def _read_csv(path: Path) -> list[dict[str, str]]:
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _obfuscate_nfd_zw(row: dict[str, Any]) -> dict[str, Any]:
    out = dict(row)
    for c in TEXT_COLS:
        s = unicodedata.normalize("NFD", str(row.get(c) or ""))
        if len(s) >= 2:
            mid = len(s) // 2
            s = s[:mid] + "\u200b" + s[mid:]
        out[c] = s
    return out


def run_mode_collapse_phase_sweep() -> list[dict[str, Any]]:
    humans = build_diverse_human_pool()
    copytypes = build_copytype_records()

    # Deterministic pools grouped by vendor and attack condition
    claude_adv = [r for r in copytypes if r["condition"] == "dom_adversarial" and "claude" in r["vendor"]]
    gpt_adv = [r for r in copytypes if r["condition"] == "dom_adversarial" and "gpt" in r["vendor"]]
    gemini_adv = [r for r in copytypes if r["condition"] == "dom_adversarial" and "gemini" in r["vendor"]]
    mixed_adv = claude_adv[:2] + gpt_adv[:2] + gemini_adv[:1]
    paraphrase_all = [r for r in copytypes if r["condition"] == "ct_paraphrase_evasive"]

    configs: list[tuple[str, str, list[dict[str, Any]], int, int, int, float]] = []
    # 1. Human-only & cluster-size k in {2, 3, 5} phase transition (claude single-vendor mode collapse)
    for k in (2, 3, 5):
        for min_nbrs in (1, 2):
            for min_chars in (10, 15, 20):
                configs.append(
                    (
                        f"claude_adv_k{k}_n{60 + k}_mc{min_chars}_nb{min_nbrs}",
                        "single_vendor_dom_adversarial",
                        claude_adv[:k],
                        60,
                        min_chars,
                        min_nbrs,
                        0.28,
                    )
                )
    # 2. Vendor comparison at k=5, N=65, min_chars=10, min_nbrs=2
    configs.append(("gpt_adv_k5_n65_mc10_nb2", "single_vendor_dom_adversarial", gpt_adv[:5], 60, 10, 2, 0.28))
    configs.append(("gemini_adv_k5_n65_mc10_nb2", "single_vendor_dom_adversarial", gemini_adv[:5], 60, 10, 2, 0.28))
    configs.append(("mixed_3vendor_adv_k5_n65_mc10_nb2", "mixed_3vendor_dom_adversarial", mixed_adv[:5], 60, 10, 2, 0.28))
    # 3. Paraphrase ceiling across N=65..75 (k=5,15)
    configs.append(("claude_paraphrase_k5_n65_mc10_nb2", "paraphrase_evasive", [r for r in paraphrase_all if "claude" in r["vendor"]][:5], 60, 10, 2, 0.28))
    configs.append(("all_paraphrase_k15_n75_mc10_nb2", "paraphrase_evasive", paraphrase_all[:15], 60, 10, 2, 0.28))
    # 4. NFD + Zero-Width adversarial evasion vs NFC normalized homogeneity (same exact pool size N=65)
    configs.append(("claude_adv_nfd_zw_k5_n65_mc10_nb2", "nfd_zerowidth_evasion", [_obfuscate_nfd_zw(r) for r in claude_adv[:5]], 60, 10, 2, 0.28))

    out_rows: list[dict[str, Any]] = []
    for scenario_id, regime, bot_slice, human_n, min_chars, min_nbrs, thresh in configs:
        h_slice = humans[:human_n]
        pool = [dict(r) for r in h_slice] + [dict(r) for r in bot_slice]
        scored = analyze_cohort_homogeneity(
            pool,
            list(TEXT_COLS),
            jaccard_threshold=thresh,
            min_norm_chars=min_chars,
            min_neighbors=min_nbrs,
        )
        human_flags = sum(int(s["homogeneity_flagged"]) for r, s in zip(pool, scored) if int(r["is_bot"]) == 0)
        bot_flags = sum(int(s["homogeneity_flagged"]) for r, s in zip(pool, scored) if int(r["is_bot"]) == 1)
        bot_k = len(bot_slice)
        out_rows.append(
            {
                "scenario_id": scenario_id,
                "regime": regime,
                "human_n": human_n,
                "bot_k": bot_k,
                "pool_n": human_n + bot_k,
                "min_norm_chars": min_chars,
                "min_neighbors": min_nbrs,
                "jaccard_threshold": thresh,
                "human_fpr_pct": round(100.0 * human_flags / human_n, 2),
                "bot_catch_pct": round(100.0 * bot_flags / bot_k, 2) if bot_k else 0.0,
                "bot_caught_count": bot_flags,
            }
        )
    return out_rows


def build_campaign_synthesis(phase_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    tb1 = {r["bait_id"]: r for r in _read_csv(MOCK_DIR / "tb1_hardened_cua_matrix.csv")}
    tb2 = {r["cf_id"]: r for r in _read_csv(MOCK_DIR / "tb2_collateral_counterfactuals.csv")}
    tb3_plat = _read_csv(AUDITOR_DIR / "trackb_platform_matrix.csv")
    tb3_pub = _read_csv(AUDITOR_DIR / "trackb_public72_deployability.csv")
    tb4_live = {r["cohort"]: r for r in _read_csv(MOCK_DIR / "tb4_ensemble_live_summary.csv")}
    tb4_sens = {r["slice"]: r for r in _read_csv(MOCK_DIR / "tb4_sensitivity_ab_comparison.csv")}
    phase_map = {r["scenario_id"]: r for r in phase_rows}

    tier_a = sum(1 for r in tb3_pub if r["tier"] == "Tier_A_NoCode_Sanitized")
    tier_b = sum(1 for r in tb3_pub if r["tier"] == "Tier_B_Managed_Enterprise_JS")
    tier_c = sum(1 for r in tb3_pub if r["tier"] == "Tier_C_Full_Custom_DOM")

    return [
        {
            "round_id": "TB-R1",
            "focus": "Hardened CUA DOM sanitization, AXTree leak & pure vision bounds",
            "control_fpr_pct": 0.0,
            "key_metric_name": "H1..H4 sanitizer collapse / B2+B4a pure-vision survival",
            "key_metric_value": f"H1..H4={tb1['H1_aria_hidden_1px_white']['visible_dom_sanitizer_exposed_pct']}%; H3_AXTree={tb1['H3_offscreen_no_aria']['axtree_a11y_exposed_pct']}%; B2_vision={tb1['H6a_B2_bogus_premise']['llm_vision_naive_catch_pct']}%",
            "documented_limit": "H1..H4=0% under sanitizer/vision; dom_adversarial B2=0% B4a=6.67%",
        },
        {
            "round_id": "TB-R2",
            "focus": "A11y/keyboard/mobile collateral safety & 5 counterfactual rejections",
            "control_fpr_pct": float(tb2["CF_TB5_b2_polite_noun_echo_refusal"]["fixed_or_safe_fpr_pct"]),
            "key_metric_name": "B2 noun-echo & kbd (0,0) FPR reduction (trackb_45_diffs=0)",
            "key_metric_value": f"CF_TB1..5 collateral={tb2['CF_TB1_unmasked_honeypot_input']['collateral_harm_or_fpr_pct']}%->0.0%",
            "documented_limit": "CF_TB1..4 rejected; P12 full-stealth kbd+IME remains 0%",
        },
        {
            "round_id": "TB-R3",
            "focus": "15-platform & 72-survey survivability classification (Tier A/B/C)",
            "control_fpr_pct": 0.0,
            "key_metric_name": "Public-72 deployability tiers & HTML escape human leak proof",
            "key_metric_value": f"platforms={len(tb3_plat)}; public72 TierA={tier_a}/TierB={tier_b}/TierC={tier_c}",
            "documented_limit": "Tier A (80.56%) forbids raw B1 HTML; requires B2 + page-break B4a",
        },
        {
            "round_id": "TB-R4",
            "focus": "Track B + SG2.1-cand orthogonal ensemble on R2 escape boundaries",
            "control_fpr_pct": max(
                float(tb4_live[c]["orthogonal_ensemble_pct"])
                for c in (
                    "ctrl_ios_webkit_jamo_human",
                    "ctrl_android_moakey_human",
                    "ctrl_voice_0x800_delayed_chunks_human",
                    "ctrl_a11y_kbd_screenreader_human",
                )
            ),
            "key_metric_name": "SG2.1 0%-escape rescue & non-destructive A/B restoration",
            "key_metric_value": (
                f"t3b_dom={tb4_live['atk_r2_t3b_dom_naive']['orthogonal_ensemble_pct']}%; "
                f"t3b_vis={tb4_live['atk_r2_t3b_vision_sanitized']['orthogonal_ensemble_pct']}%; "
                f"t3b_adv_3g={tb4_live['atk_r2_t3b_dom_adversarial']['orthogonal_ensemble_pct']}%; "
                f"AB_A={tb4_sens['raw_all_45']['A_pct']}%->{tb4_sens['orthogonal_ensemble_review_excluded']['A_pct']}%"
            ),
            "documented_limit": "TB-P4 triple-evasion ceiling (dom_adv cross=46.67%; ct_para cross=6.67%)",
        },
        {
            "round_id": "TB-R5",
            "focus": "Short-text mode-collapse phase transition (k/N/min_chars/min_nbrs) & NFD parity",
            "control_fpr_pct": max(float(r["human_fpr_pct"]) for r in phase_rows),
            "key_metric_name": "Single-vendor cluster phase threshold & NFD+ZW normalized parity",
            "key_metric_value": (
                f"k2_nb1={phase_map['claude_adv_k2_n62_mc10_nb1']['bot_catch_pct']}%; "
                f"k3_nb2={phase_map['claude_adv_k3_n63_mc10_nb2']['bot_catch_pct']}%; "
                f"k5_nb2={phase_map['claude_adv_k5_n65_mc10_nb2']['bot_catch_pct']}%; "
                f"NFD_ZW={phase_map['claude_adv_nfd_zw_k5_n65_mc10_nb2']['bot_catch_pct']}%"
            ),
            "documented_limit": f"paraphrase_k15={phase_map['all_paraphrase_k15_n75_mc10_nb2']['bot_catch_pct']}% (TB-P5 multi-vendor & persona diversity escape)",
        },
    ]


def analyze_tb5() -> dict[str, Any]:
    phase_rows = run_mode_collapse_phase_sweep()
    synth_rows = build_campaign_synthesis(phase_rows)
    return {"phase_rows": phase_rows, "synthesis_rows": synth_rows}


def main() -> int:
    res = analyze_tb5()
    _write_csv(OUT_PHASE_CSV, res["phase_rows"])
    _write_csv(OUT_SYNTHESIS_CSV, res["synthesis_rows"])
    print(f"Wrote {len(res['phase_rows'])} phase rows -> {OUT_PHASE_CSV}")
    print(f"Wrote {len(res['synthesis_rows'])} synthesis rows -> {OUT_SYNTHESIS_CSV}")
    for r in res["synthesis_rows"]:
        print(f"  {r['round_id']}: ctrl_fpr={r['control_fpr_pct']}% | {r['key_metric_value']} | limit={r['documented_limit']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
