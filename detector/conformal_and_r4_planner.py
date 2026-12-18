"""Weighted/Mondrian conformal bounds, Wilks tolerance sample wall, and R4 collection planner (SS-R4, stdlib only).

Quantifies covariate-shift Kish effective sample size (N_eff) loss and support-zero divergence on the
12/17 locked-snapshot n=25 (n_indep=22) pilot cohort (current baseline: 2026-12-18 evening n=30, n_indep=27) against a Korean adult public-survey Age x OS benchmark, contrasts
marginal conformal p-value resolution (n>=19) against Wilks (1941) Beta(1, n) fixed-calibration conditional
95%-confidence guarantees (n>=59), and computes exact R4 cross-stratum remaining collection targets.

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
import sys
from typing import Any

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from small_sample_inference import LOCKED_N25_RECORDS, LOCKED_N26_RECORDS  # noqa: E402

OUT_SHIFT_CSV = DETECTOR_DIR / "conformal_covariate_shift_neff.csv"
OUT_WALL_CSV = DETECTOR_DIR / "conformal_sample_wall_bounds.csv"
OUT_PLAN_CSV = DETECTOR_DIR / "r4_minimum_collection_plan.csv"
OUT_LAYOUT_PRIOR_CSV = DETECTOR_DIR / "kbd_layout_prior_coverage_sensitivity.csv"

# Reference adult public-survey marginal benchmark (analytical target prior, not measured respondent census).
TARGET_OS_WEIGHTS = {
    "android": 0.52,
    "ios": 0.23,
    "windows": 0.20,
    "macos": 0.05,
}
TARGET_AGE_WEIGHTS = {
    "20s": 0.16,
    "30s": 0.18,
    "40s": 0.22,
    "50s": 0.22,
    "60plus": 0.22,
}
COARSE_AGE_MAP = {
    "20s": "20_39",
    "30s": "20_39",
    "40s": "40plus",
    "50s": "40plus",
    "60plus": "40plus",
}
WALL_NS = (1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 13, 15, 17, 18, 19, 21, 22, 23, 25, 26, 27, 29, 30, 58, 59, 60, 99, 100, 298, 299, 300)

# NIKL (2021) <표 3-16, 3-17>: N=3,514 total (PC=323, smartphone=3,176, tablet=15 -> mobile N_mob=3,191).
# Subtracting 323 desktop PC 2beolsik from 2,350 total 2beolsik yields 2,027 mobile 2beolsik (63.52%).
NIKL2021_TOTAL_N = 3514
NIKL2021_PC_N = 323
NIKL2021_MOBILE_N = 3191
NIKL2021_MOBILE_COUNTS = {
    "2beolsik_qwerty": 2027,
    "cheonjiin": 902,
    "minor_other": 262,  # naratgeul (95) + danmoeum (86) + other (81)
}
CHEONJIIN_SENSITIVITY_GRID = (round(902 / 3191, 6), 0.25, 0.30, 0.35, 0.40, 0.45)


def wilks_min_n(eps: float, delta: float) -> int:
    """Exact Wilks (1941) / Beta(1, n) tolerance sample size ceil(ln(delta) / ln(1 - eps))."""
    if not (0.0 < eps < 1.0) or not (0.0 < delta < 1.0):
        raise ValueError("eps and delta must lie in (0, 1)")
    return math.ceil(math.log(delta) / math.log(1.0 - eps))


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def build_covariate_shift_rows() -> list[dict[str, Any]]:
    """Compute fine 20-cell and coarse 8-cell Age x OS covariate-shift weights and Kish N_eff."""
    total_counts: dict[tuple[str, str], int] = {}
    indep_counts: dict[tuple[str, str], int] = {}
    for rec in LOCKED_N25_RECORDS:
        key = (rec["os"], rec["age_band"])
        total_counts[key] = total_counts.get(key, 0) + 1
        if rec["is_self"] == 0:
            indep_counts[key] = indep_counts.get(key, 0) + 1

    n_indep_total = sum(indep_counts.values())
    supported_fine_mass = sum(
        TARGET_OS_WEIGHTS[os_k] * TARGET_AGE_WEIGHTS[age_k]
        for os_k in TARGET_OS_WEIGHTS
        for age_k in TARGET_AGE_WEIGHTS
        if indep_counts.get((os_k, age_k), 0) > 0
    )

    rows: list[dict[str, Any]] = []
    fine_weights_per_person: list[float] = []
    fine_max_w = 0.0
    for os_k, p_os in TARGET_OS_WEIGHTS.items():
        for age_k, p_age in TARGET_AGE_WEIGHTS.items():
            p_target = p_os * p_age
            n_tot = total_counts.get((os_k, age_k), 0)
            n_indep = indep_counts.get((os_k, age_k), 0)
            p_sample = n_indep / n_indep_total
            if n_indep == 0:
                w_str = "INF_UNSUPPORTED"
                pmin_str = "1.0"
                support_status = "SUPPORT_ZERO_EMPTY_CELL"
            else:
                p_cond = p_target / supported_fine_mass
                w = p_cond / p_sample
                w_str = str(round(w, 4))
                # Weighted conformal minimum achievable p-value when test falls into this cell
                p_min = w / (n_indep_total + w)
                pmin_str = str(round(p_min, 4))
                support_status = "SUPPORTED"
                fine_weights_per_person.extend([w] * n_indep)
                fine_max_w = max(fine_max_w, w)
            rows.append(
                {
                    "granularity": "fine_os_x_age5",
                    "stratum_cell": f"{os_k}_x_{age_k}",
                    "data_origin": "locked_n25_vs_reference_public_survey_benchmark",
                    "target_share_pct": round(p_target * 100.0, 2),
                    "n_total_n25": n_tot,
                    "n_indep_n22": n_indep,
                    "sample_indep_share_pct": round(p_sample * 100.0, 2),
                    "support_status": support_status,
                    "importance_weight_cond": w_str,
                    "kish_neff": "na_cell_row",
                    "max_cell_weighted_p_min": pmin_str,
                    "empty_cell_target_mass_pct": round((1.0 - supported_fine_mass) * 100.0, 2),
                }
            )

    neff_fine = (sum(fine_weights_per_person) ** 2) / sum(w * w for w in fine_weights_per_person)
    rows.append(
        {
            "granularity": "summary_scheme",
            "stratum_cell": "fine_20cell_supported_only",
            "data_origin": "locked_n25_vs_reference_public_survey_benchmark",
            "target_share_pct": round(supported_fine_mass * 100.0, 2),
            "n_total_n25": len(LOCKED_N25_RECORDS),
            "n_indep_n22": n_indep_total,
            "sample_indep_share_pct": 100.0,
            "support_status": "7_OF_20_SUPPORTED_13_EMPTY",
            "importance_weight_cond": str(round(fine_max_w, 4)),
            "kish_neff": round(neff_fine, 2),
            "max_cell_weighted_p_min": round(fine_max_w / (n_indep_total + fine_max_w), 4),
            "empty_cell_target_mass_pct": round((1.0 - supported_fine_mass) * 100.0, 2),
        }
    )

    coarse_target: dict[tuple[str, str], float] = {}
    coarse_indep: dict[tuple[str, str], int] = {}
    coarse_total: dict[tuple[str, str], int] = {}
    for os_k, p_os in TARGET_OS_WEIGHTS.items():
        for age_k, p_age in TARGET_AGE_WEIGHTS.items():
            ck = (os_k, COARSE_AGE_MAP[age_k])
            coarse_target[ck] = coarse_target.get(ck, 0.0) + p_os * p_age
    for rec in LOCKED_N25_RECORDS:
        ck = (rec["os"], COARSE_AGE_MAP[rec["age_band"]])
        coarse_total[ck] = coarse_total.get(ck, 0) + 1
        if rec["is_self"] == 0:
            coarse_indep[ck] = coarse_indep.get(ck, 0) + 1

    supported_coarse_mass = sum(
        mass for ck, mass in coarse_target.items() if coarse_indep.get(ck, 0) > 0
    )
    coarse_weights: list[float] = []
    coarse_max_w = 0.0
    for ck, mass in coarse_target.items():
        n_c = coarse_indep.get(ck, 0)
        if n_c > 0:
            w = (mass / supported_coarse_mass) / (n_c / n_indep_total)
            coarse_weights.extend([w] * n_c)
            coarse_max_w = max(coarse_max_w, w)
    neff_coarse = (sum(coarse_weights) ** 2) / sum(w * w for w in coarse_weights)
    rows.append(
        {
            "granularity": "summary_scheme",
            "stratum_cell": "coarse_os_x_age40plus_supported",
            "data_origin": "locked_n25_vs_reference_public_survey_benchmark",
            "target_share_pct": round(supported_coarse_mass * 100.0, 2),
            "n_total_n25": len(LOCKED_N25_RECORDS),
            "n_indep_n22": n_indep_total,
            "sample_indep_share_pct": 100.0,
            "support_status": "5_OF_8_SUPPORTED_3_EMPTY",
            "importance_weight_cond": str(round(coarse_max_w, 4)),
            "kish_neff": round(neff_coarse, 2),
            "max_cell_weighted_p_min": round(coarse_max_w / (n_indep_total + coarse_max_w), 4),
            "empty_cell_target_mass_pct": round((1.0 - supported_coarse_mass) * 100.0, 2),
        }
    )
    return rows


def build_sample_wall_rows() -> list[dict[str, Any]]:
    """Contrast marginal conformal p_min=1/(n+1) vs Beta(1, n) Wilks conditional 95%/99% tolerance limits."""
    pilot_notes = {
        1: "Android indep per-age/layout subcell (50s, 60+, or 30s)",
        2: "Android 30s indep OR iOS streaming Q3 voice",
        3: "Windows PC indep pilot (all 30s)",
        4: "Android indep total 12/17 (R20..R22, R24)",
        5: "Android indep total 12/18 AM (+R26)",
        6: "Android indep total 2026-12-18 evening excl. R28 sensitivity",
        7: "Android total 12/17 incl. 3 self-experiments; Android indep 2026-12-18 evening (n=7)",
        8: "Android total 12/18 AM incl. 3 self-experiments",
        9: "Android total 2026-12-18 evening excl. R28 sensitivity",
        10: "Android total 2026-12-18 evening incl. 3 self-experiments",
        13: "iPhone 12/16 snapshot",
        15: "iPhone 12/17 locked (p_min=6.25% > 5%)",
        17: "iPhone 2026-12-18 evening (+R27, R29; p_min=5.56% > 5%)",
        18: "Last n failing marginal alpha=0.05 (5.26%)",
        19: "First n passing marginal alpha=0.05 (5.00%), but cond95=14.59%",
        21: "Real cohort 12/17am snapshot",
        22: "Locked 12/17 official independent n_indep=22",
        23: "Updated 12/18 AM official independent n_indep=23 (+R26)",
        25: "Locked 12/17 cumulative pilot total n=25",
        26: "Updated 12/18 AM cumulative pilot total n=26 (+R26) / indep excl. R28",
        27: "Updated 2026-12-18 evening official independent n_indep=27 (+R27..R30)",
        29: "Updated 2026-12-18 evening cumulative excl. R28 sensitivity",
        30: "Updated 2026-12-18 evening cumulative n=30 & Phase-2 revision gate (cond95=9.50%)",
        58: "Last n failing Wilks 95%-conf FPR<=5% (5.03%)",
        59: "Exact Wilks (1941) minimum n for 95%-conf FPR<=5% (4.95%)",
        60: "Rounded milestone matching 4.87% Clopper-Pearson upper",
        99: "Exact Wilks minimum n for 95%-conf FPR<=3% (2.98%)",
        100: "Rounded milestone for 3% cap (2.95%)",
        298: "Last n failing Wilks 95%-conf FPR<=1% (1.000%)",
        299: "Exact Wilks minimum n for 95%-conf FPR<=1% (0.997%)",
        300: "Rounded milestone for 1% cap (0.994%)",
    }
    n_wilks_95_5 = wilks_min_n(0.05, 0.05)
    n_wilks_95_3 = wilks_min_n(0.03, 0.05)
    n_wilks_95_1 = wilks_min_n(0.01, 0.05)
    n_wilks_99_5 = wilks_min_n(0.05, 0.01)

    rows: list[dict[str, Any]] = []
    for n in WALL_NS:
        p_min = 1.0 / (n + 1)
        fpr_u95 = 1.0 - (0.05 ** (1.0 / n))
        fpr_u99 = 1.0 - (0.01 ** (1.0 / n))
        rows.append(
            {
                "stratum_n": n,
                "mondrian_marginal_p_min": round(p_min, 5),
                "mondrian_marginal_p_min_pct": round(p_min * 100.0, 2),
                "can_reject_alpha05_marginal": p_min <= 0.05,
                "wilks_cond_fpr_95_upper_pct": round(fpr_u95 * 100.0, 3),
                "wilks_cond_fpr_99_upper_pct": round(fpr_u99 * 100.0, 3),
                "meets_wilks_95conf_fpr05": fpr_u95 <= 0.05,
                "wilks_min_n_95conf_fpr05": n_wilks_95_5,
                "wilks_min_n_95conf_fpr03": n_wilks_95_3,
                "wilks_min_n_95conf_fpr01": n_wilks_95_1,
                "wilks_min_n_99conf_fpr05": n_wilks_99_5,
                "role_note": pilot_notes.get(n, ""),
            }
        )
    return rows


# Exact R4 cross-classified priority strata combining observed n_indep/n_self with missing operational modes.
R4_STRATA_SPECS = [
    ("R4-S01", "ios_webkit", "jamo_direct", "20s_40s", "natural_open_text", 17, 0, "P1", "8x20s + 8x30s + 1x40s (+R27,R29); 42 more for Wilks n>=59"),
    ("R4-S02", "ios_webkit", "jamo_direct", "50s_60plus", "natural_open_text", 0, 0, "P0_EMPTY", "0 indep in 50s/60+; required for OS x Age deconfounding"),
    ("R4-S03", "ios_webkit", "suggestion_bar_heavy", "all_ages", "short_text_L_le_10", 0, 0, "P1_SS_P1", "0 controlled heavy-SB sessions; validate SS-P1 L<=10 floor"),
    ("R4-S04", "ios_webkit", "voice_dictation", "all_ages", "streaming_voice_q1_t4", 0, 0, "P0_EMPTY", "2 indep seen in Q3 (#7,#9 CF_LIT5) but 0 in controlled Q1/T4"),
    ("R4-S05", "android_ime", "cheonjiin", "20s_40s", "natural_open_text", 2, 1, "P1", "R22 (405.9bp) + R28 (333.3bp) indep + R16 self; need indep expansion"),
    ("R4-S06", "android_ime", "cheonjiin", "50s_60plus", "natural_open_text", 1, 0, "P1", "R21 (755.6bp) + latent R20; need confirmed Cheonjiin 50s+"),
    ("R4-S07", "android_ime", "2beolsik_qwerty", "20s_40s", "natural_open_text", 1, 1, "P1", "R26 (12/18 30s 618.2bp) first external indep Android QWERTY + R17 self; need indep expansion"),
    ("R4-S08", "android_ime", "2beolsik_qwerty", "50s_60plus", "natural_open_text", 0, 0, "P0_EMPTY", "0 indep in 50s/60+ QWERTY; needed to break Age x Layout link"),
    ("R4-S09", "android_ime", "moakey_naratgeul", "all_ages", "natural_open_text", 0, 1, "P0_EMPTY", "Only R01 self-exp (114.3bp) exists; critical lower-tail gap"),
    ("R4-S10", "android_ime", "voice_dictation_0x800", "all_ages", "voice_input", 0, 1, "P0_EMPTY", "Only 1 self-exp exists; external 0x800 Android voice unverified"),
    ("R4-S11", "windows_pc", "2beolsik", "20s_40s", "natural_open_text", 3, 0, "P1", "R03, R10, R11 (30s only); need non-30s + Wilks scaling"),
    ("R4-S12", "windows_pc", "2beolsik", "50s_60plus", "natural_open_text", 0, 0, "P0_EMPTY", "0 indep in 50s/60+ Windows PC; older-adult desktop tail missing"),
    ("R4-S13", "macos_safari", "2beolsik_webkit", "all_ages", "natural_open_text", 0, 0, "P0_EMPTY", "0 macOS Safari sessions; WebKit insertText pipeline unverified on real HW"),
    ("R4-S14", "cross_platform", "a11y_screenreader_switch", "all_ages", "nvda_voiceover_talkback", 0, 0, "P0_EMPTY", "R5/TB-R2 simulation only; 0 real assistive-tech human sessions"),
    ("R4-S15", "android_ime", "unknown_latent_layout", "all_ages", "natural_open_text", 3, 0, "P2_LATENT", "R20 (50s 508.3bp) + R24 (30s L=2 350bp) + R30 (30s 230bp); self-reported '잘 모름' needs confirmed layout"),
]


def build_r4_collection_plan_rows() -> list[dict[str, Any]]:
    """Compute cross-classified R4 remaining collection requirements per cell."""
    rows: list[dict[str, Any]] = []
    for (
        stratum_id,
        os_name,
        layout_or_channel,
        age_band,
        special_mode,
        n_indep,
        n_self,
        priority,
        note,
    ) in R4_STRATA_SPECS:
        rows.append(
            {
                "stratum_id": stratum_id,
                "os": os_name,
                "layout_or_channel": layout_or_channel,
                "age_band": age_band,
                "special_mode": special_mode,
                "n_indep_current": n_indep,
                "n_self_excluded": n_self,
                "is_empty_indep_cell": n_indep == 0,
                "priority_tier": priority,
                "min_target_confounding_id": 3,
                "add_for_confounding_id": max(0, 3 - n_indep),
                "add_for_marginal_p05_n19": max(0, 19 - n_indep),
                "add_for_revision_gate_n30": max(0, 30 - n_indep),
                "add_for_wilks95_fpr05_n59": max(0, 59 - n_indep),
                "action_status": "[HUMAN_DEVICE_ACTION_REQUIRED]",
                "diagnostic_note": note,
            }
        )
    return rows


def build_layout_prior_coverage_rows() -> list[dict[str, Any]]:
    """Compute NIKL 2021 mobile keyboard prior + 25..45% Cheonjiin sensitivity coverage & Kish N_eff (KBD-R1)."""
    # Confirmed independent counts on DOM-effective Layout x OS strata (excluding self-experiments & 2 Android '잘 모름' for confirmed counts).
    confirmed_n25 = {
        "android_x_2beolsik_qwerty": 0,
        "android_x_cheonjiin": 2,
        "android_x_minor_layouts": 0,
        "ios_webkit_x_all_layouts": 15,
        "windows_pc_x_2beolsik": 3,
        "macos_x_2beolsik": 0,
    }
    confirmed_n26 = {
        **confirmed_n25,
        "android_x_2beolsik_qwerty": 1,  # R26 (2026-12-18)
    }
    non_cji_total = NIKL2021_MOBILE_COUNTS["2beolsik_qwerty"] + NIKL2021_MOBILE_COUNTS["minor_other"]
    q_share_of_non_cji = NIKL2021_MOBILE_COUNTS["2beolsik_qwerty"] / non_cji_total
    m_share_of_non_cji = NIKL2021_MOBILE_COUNTS["minor_other"] / non_cji_total

    def _split_mobile_shares(p_cji: float) -> tuple[float, float]:
        rem = 1.0 - p_cji
        return rem * q_share_of_non_cji, rem * m_share_of_non_cji

    def _stratum_targets(p_cji: float) -> dict[str, float]:
        p_q, p_m = _split_mobile_shares(p_cji)
        return {
            "android_x_2beolsik_qwerty": TARGET_OS_WEIGHTS["android"] * p_q,
            "android_x_cheonjiin": TARGET_OS_WEIGHTS["android"] * p_cji,
            "android_x_minor_layouts": TARGET_OS_WEIGHTS["android"] * p_m,
            "ios_webkit_x_all_layouts": TARGET_OS_WEIGHTS["ios"],
            "windows_pc_x_2beolsik": TARGET_OS_WEIGHTS["windows"],
            "macos_x_2beolsik": TARGET_OS_WEIGHTS["macos"],
        }

    def _kish_neff_and_cov(targets: dict[str, float], counts: dict[str, int], *, include_unknown_split: float | None = None) -> tuple[float, float, float, float]:
        cov_ge1 = sum(targets[k] for k, n in counts.items() if n >= 1)
        cov_ge19 = sum(targets[k] for k, n in counts.items() if n >= 19)
        cov_ge59 = sum(targets[k] for k, n in counts.items() if n >= 59)

        eff_counts: dict[str, float] = {k: float(v) for k, v in counts.items()}
        if include_unknown_split is not None:
            # Allocate R20 & R24 (2 independent Android '잘 모름') by conditional mobile prior pi_q = p_q / (p_q + p_cji)
            eff_counts["android_x_2beolsik_qwerty"] += 2.0 * include_unknown_split
            eff_counts["android_x_cheonjiin"] += 2.0 * (1.0 - include_unknown_split)
        n_tot = sum(eff_counts.values())
        sum_w = 0.0
        sum_w2 = 0.0
        for k, n_val in eff_counts.items():
            if n_val <= 0.0:
                continue
            p_cond = targets[k] / cov_ge1
            p_samp = n_val / n_tot
            w = p_cond / p_samp
            sum_w += n_val * w
            sum_w2 += n_val * (w * w)
        neff = (sum_w * sum_w) / sum_w2
        return cov_ge1, cov_ge19, cov_ge59, neff

    rows: list[dict[str, Any]] = []
    # 1) Detailed per-stratum breakdown at NIKL 2021 baseline
    p_cji_base = CHEONJIIN_SENSITIVITY_GRID[0]
    p_q_base, p_m_base = _split_mobile_shares(p_cji_base)
    t_base = _stratum_targets(p_cji_base)
    cov1_n25_b, _, _, _ = _kish_neff_and_cov(t_base, confirmed_n25)
    cov1_n26_b, cov19_b, cov59_b, neff_21_b = _kish_neff_and_cov(t_base, confirmed_n26)
    pi_q_base = p_q_base / (p_q_base + p_cji_base)
    _, _, _, neff_23_b = _kish_neff_and_cov(t_base, confirmed_n26, include_unknown_split=pi_q_base)
    for cell_name, mass in t_base.items():
        rows.append(
            {
                "row_type": "stratum_detail",
                "scenario_id": "nikl2021_mobile_baseline_28_27pct",
                "mobile_cheonjiin_pct": round(p_cji_base * 100.0, 2),
                "mobile_qwerty_pct": round(p_q_base * 100.0, 2),
                "mobile_minor_pct": round(p_m_base * 100.0, 2),
                "stratum_cell": cell_name,
                "target_share_pct": round(mass * 100.0, 2),
                "n_indep_n25_confirmed": confirmed_n25[cell_name],
                "n_indep_n26_confirmed": confirmed_n26[cell_name],
                "pct_target_in_strata_ge1_n25": round(cov1_n25_b * 100.0, 2),
                "pct_target_in_strata_ge1_n26": round(cov1_n26_b * 100.0, 2),
                "pct_target_in_strata_ge19_n26": round(cov19_b * 100.0, 2),
                "pct_target_in_strata_ge59_n26": round(cov59_b * 100.0, 2),
                "kish_neff_confirmed_n21": round(neff_21_b, 2),
                "kish_neff_prior_alloc_n23": round(neff_23_b, 2),
            }
        )

    # 2) Sensitivity grid rows: NIKL 2021 baseline + Cheonjiin 25/30/35/40/45%
    for idx, p_cji in enumerate(CHEONJIIN_SENSITIVITY_GRID):
        p_q, p_m = _split_mobile_shares(p_cji)
        targets = _stratum_targets(p_cji)
        cov1_25, _, _, _ = _kish_neff_and_cov(targets, confirmed_n25)
        cov1_26, cov19_26, cov59_26, neff_21 = _kish_neff_and_cov(targets, confirmed_n26)
        pi_q = p_q / (p_q + p_cji)
        _, _, _, neff_23 = _kish_neff_and_cov(targets, confirmed_n26, include_unknown_split=pi_q)
        scen_id = "nikl2021_mobile_baseline_28_27pct" if idx == 0 else f"sensitivity_cheonjiin_{int(round(p_cji * 100))}pct"
        rows.append(
            {
                "row_type": "sensitivity_summary",
                "scenario_id": scen_id,
                "mobile_cheonjiin_pct": round(p_cji * 100.0, 2),
                "mobile_qwerty_pct": round(p_q * 100.0, 2),
                "mobile_minor_pct": round(p_m * 100.0, 2),
                "stratum_cell": "ALL_6_LAYOUT_X_OS_STRATA",
                "target_share_pct": 100.0,
                "n_indep_n25_confirmed": sum(confirmed_n25.values()),
                "n_indep_n26_confirmed": sum(confirmed_n26.values()),
                "pct_target_in_strata_ge1_n25": round(cov1_25 * 100.0, 2),
                "pct_target_in_strata_ge1_n26": round(cov1_26 * 100.0, 2),
                "pct_target_in_strata_ge19_n26": round(cov19_26 * 100.0, 2),
                "pct_target_in_strata_ge59_n26": round(cov59_26 * 100.0, 2),
                "kish_neff_confirmed_n21": round(neff_21, 2),
                "kish_neff_prior_alloc_n23": round(neff_23, 2),
            }
        )
    return rows


def run_ss4() -> dict[str, Any]:
    shift_rows = build_covariate_shift_rows()
    wall_rows = build_sample_wall_rows()
    plan_rows = build_r4_collection_plan_rows()
    layout_prior_rows = build_layout_prior_coverage_rows()
    _write_csv(OUT_SHIFT_CSV, shift_rows)
    _write_csv(OUT_WALL_CSV, wall_rows)
    _write_csv(OUT_PLAN_CSV, plan_rows)
    _write_csv(OUT_LAYOUT_PRIOR_CSV, layout_prior_rows)
    return {
        "shift_rows": shift_rows,
        "wall_rows": wall_rows,
        "plan_rows": plan_rows,
        "layout_prior_rows": layout_prior_rows,
    }


def main() -> int:
    res = run_ss4()
    print("=== SS-R4 COVARIATE SHIFT N_EFF SUMMARY ===")
    for r in res["shift_rows"]:
        if r["granularity"] == "summary_scheme":
            print(
                f"{r['stratum_cell']:34s} | mass={r['target_share_pct']:5.2f}% | "
                f"empty_mass={r['empty_cell_target_mass_pct']:5.2f}% | N_eff={r['kish_neff']} / 22 | "
                f"max_w={r['importance_weight_cond']} | p_min={r['max_cell_weighted_p_min']}"
            )
    print("\n=== KBD-R1 NIKL 2021 LAYOUT PRIOR COVERAGE & N_EFF SENSITIVITY ===")
    for r in res["layout_prior_rows"]:
        if r["row_type"] == "sensitivity_summary":
            print(
                f"{r['scenario_id']:34s} | cji={r['mobile_cheonjiin_pct']:5.2f}% qwerty={r['mobile_qwerty_pct']:5.2f}% | "
                f"cov>=1: {r['pct_target_in_strata_ge1_n25']:5.2f}%->{r['pct_target_in_strata_ge1_n26']:5.2f}% | "
                f">=19: {r['pct_target_in_strata_ge19_n26']:4.2f}% | >=59: {r['pct_target_in_strata_ge59_n26']:4.2f}% | "
                f"Neff(21)={r['kish_neff_confirmed_n21']:5.2f} / Neff(23)={r['kish_neff_prior_alloc_n23']:5.2f}"
            )
    print("\n=== SS-R4 CONFORMAL VS WILKS SAMPLE WALL ===")
    for r in res["wall_rows"]:
        if r["stratum_n"] in (4, 5, 8, 15, 19, 22, 23, 25, 26, 30, 58, 59):
            print(
                f"n={r['stratum_n']:3d} | p_min={r['mondrian_marginal_p_min_pct']:5.2f}% ({r['can_reject_alpha05_marginal']}) | "
                f"wilks95={r['wilks_cond_fpr_95_upper_pct']:6.3f}% ({r['meets_wilks_95conf_fpr05']})"
            )
    empty = [r for r in res["plan_rows"] if r["is_empty_indep_cell"]]
    print(f"\nR4 Plan strata: {len(res['plan_rows'])}, empty indep cells: {len(empty)}, LOCKED_N26={len(LOCKED_N26_RECORDS)}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
