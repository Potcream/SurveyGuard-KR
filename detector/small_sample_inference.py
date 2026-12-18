"""Five-guardrail syllable-structure offset & exposure-aware small-sample inference (SS-R3 / SS-R3R, stdlib only).

Implements deterministic numerical quadrature (grid Bayes over Negative Binomial and unclamped
signed log-ratio Student-t models) on the 12/17 locked-snapshot n=25 (n_indep=22) human cohort (current baseline: 2026-12-18 evening n=30, n_indep=27) without third-party
dependencies or raw PII:
  (a) Structural-zero iOS separation (kd vs comp).
  (b) Automata-derived text-complexity offset M_i(L_i, Delta_i), empirical IME cu/kd non-1:1
      calibration (eta_IME), and negative-residual (y_i - M_i < 0) unclamped sensitivity.
  (c) log(L_i) exposure scaling + 3-prior sensitivity (Weak_Flat, Moon2025_Aalto, Skeptical).
  (d) Researcher self-experiment pseudoreplication exclusion (n_all=25 -> n_indep=22).
  (e) Non-identifiable Android '잘 모름' (n=2: R20, R24) fixed mixture sensitivity grid
      pi_2beolsik in {0.2, 0.5, 0.8} without point estimation or ungrounded age priors.

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
from typing import Any

DETECTOR_DIR = Path(__file__).resolve().parent
OUT_POSTERIOR_CSV = DETECTOR_DIR / "small_sample_posterior_strata.csv"
OUT_CF_MODELS_CSV = DETECTOR_DIR / "small_sample_counterfactual_models.csv"
OUT_SENS_CSV = DETECTOR_DIR / "small_sample_prior_sensitivity.csv"
OUT_TRUNC_SENS_CSV = DETECTOR_DIR / "small_sample_offset_truncation_sensitivity.csv"
OUT_UNKNOWN_PI_CSV = DETECTOR_DIR / "small_sample_unknown_pi_grid.csv"

# ---------------------------------------------------------------------------
# Guardrail (b.1): Hangul syllable decomposition -> layout automata stroke rules
# ---------------------------------------------------------------------------
# Unicode Jamo indices: CHOSEONG (0..18), JUNGSEONG (0..20), JONGSEONG (0..27)
_CHO_2B = (1,) * 19  # Shift+consonant still emits 1 composed jamo on PC 2beolsik (1..2 on mobile shiftless)
_JUNG_2B = (
    1, 1, 1, 1, 1, 1, 1, 1, 1,
    2, 2, 2,  # ㅘ ㅙ ㅚ
    1, 1,
    2, 2, 2,  # ㅝ ㅞ ㅟ
    1, 1,
    2,        # ㅢ
    1,
)
_JONG_2B = (
    0,
    1, 1, 2, 1, 2, 2, 1, 1, 2, 2, 2, 2, 2, 2, 2,  # incl. ㄳ ㄵ ㄶ ㄺ ㄻ ㄼ ㄽ ㄾ ㄿ ㅀ
    1, 1, 2,                                      # incl. ㅄ
    1, 1, 1, 1, 1, 1, 1, 1, 1,
)

# Cheonjiin keypad multi-tap + vowel-atom counts (ㅣ · ㆍ · ㅡ; 7 consonant physical keys)
_CHO_CJI = (1, 3, 1, 1, 3, 2, 2, 1, 3, 1, 3, 1, 1, 3, 2, 2, 2, 2, 2)
_JUNG_CJI = (2, 3, 3, 4, 2, 3, 3, 4, 2, 4, 5, 3, 3, 2, 4, 5, 3, 3, 1, 2, 1)
_JONG_CJI = (
    0,
    1, 3, 2, 1, 2, 3, 1, 2, 3, 4, 3, 3, 4, 4, 4,
    2, 1, 2, 1, 3, 1, 1, 2, 2, 2, 2, 2,
)

# MoaKey single-drag CV + optional secondary vowel stroke + batchim
_MOA_SECOND_VOWEL = {3, 7, 9, 10, 14, 15}  # ㅒ ㅖ ㅘ ㅙ ㅝ ㅞ


def compute_hangul_automata_min_strokes(text: str) -> dict[str, Any]:
    """Derive exact theoretical minimum keystrokes/gestures from Hangul syllable structure."""
    L = 0
    s_2b = 0
    s_cji = 0
    s_moa = 0
    batchim_cnt = 0
    complex_vowel_cnt = 0
    compound_jong_cnt = 0

    for ch in text:
        code = ord(ch)
        if not (0xAC00 <= code <= 0xD7A3):
            continue
        idx = code - 0xAC00
        cho = (idx // 28) // 21
        jung = (idx // 28) % 21
        jong = idx % 28
        L += 1

        s_2b += _CHO_2B[cho] + _JUNG_2B[jung] + _JONG_2B[jong]
        s_cji += _CHO_CJI[cho] + _JUNG_CJI[jung] + _JONG_CJI[jong]
        s_moa += (2 if jung in _MOA_SECOND_VOWEL else 1) + _JONG_2B[jong]

        if jong > 0:
            batchim_cnt += 1
        if _JUNG_2B[jung] == 2:
            complex_vowel_cnt += 1
        if _JONG_2B[jong] == 2:
            compound_jong_cnt += 1

    if L == 0:
        return {
            "L": 0,
            "min2b": 0,
            "min_cji": 0,
            "min_moa": 0,
            "rate_2b": 0.0,
            "rate_cji": 0.0,
            "rate_moa": 0.0,
            "delta_2b": 0,
            "batchim_share": 0.0,
            "complex_vowel_share": 0.0,
            "compound_jong_share": 0.0,
        }
    return {
        "L": L,
        "min2b": s_2b,
        "min_cji": s_cji,
        "min_moa": s_moa,
        "rate_2b": round(s_2b / L, 3),
        "rate_cji": round(s_cji / L, 3),
        "rate_moa": round(s_moa / L, 3),
        "delta_2b": s_2b - 2 * L,
        "batchim_share": round(batchim_cnt / L, 3),
        "complex_vowel_share": round(complex_vowel_cnt / L, 3),
        "compound_jong_share": round(compound_jong_cnt / L, 3),
    }


# Exact locked 2026-12-17 17:53 KST Q1 numeric cohort (0 bytes of free text or raw UA).
# Zero-PII record stores syllable count L and exact 2beolsik theoretical minimum min2b (computed client-side).
LOCKED_N25_RECORDS: list[dict[str, Any]] = [
    {"obs_id": "R01", "date_kst": "2026-12-16", "os": "android", "reported_layout": "잘 모름", "effective_layout": "moakey", "age_band": "30s", "is_self": 1, "L": 7, "cu": 8, "kd": 9, "inp": 9, "min2b": 16},
    {"obs_id": "R02", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "20s", "is_self": 0, "L": 14, "cu": 0, "kd": 65, "inp": 106, "min2b": 38},
    {"obs_id": "R03", "date_kst": "2026-12-16", "os": "windows", "reported_layout": "2벌식", "effective_layout": "2beolsik", "age_band": "30s", "is_self": 0, "L": 15, "cu": 60, "kd": 65, "inp": 71, "min2b": 39},
    {"obs_id": "R04", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "30s", "is_self": 0, "L": 1, "cu": 0, "kd": 3, "inp": 5, "min2b": 3},
    {"obs_id": "R05", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "2벌식", "effective_layout": "ios_jamo_kd", "age_band": "20s", "is_self": 0, "L": 14, "cu": 0, "kd": 50, "inp": 76, "min2b": 35},
    {"obs_id": "R06", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "30s", "is_self": 0, "L": 2, "cu": 0, "kd": 14, "inp": 24, "min2b": 5},
    {"obs_id": "R07", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "나랏글", "effective_layout": "ios_jamo_kd", "age_band": "30s", "is_self": 0, "L": 13, "cu": 0, "kd": 48, "inp": 77, "min2b": 34},
    {"obs_id": "R08", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "20s", "is_self": 0, "L": 5, "cu": 0, "kd": 34, "inp": 51, "min2b": 11},
    {"obs_id": "R09", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "40s", "is_self": 0, "L": 4, "cu": 0, "kd": 11, "inp": 20, "min2b": 11},
    {"obs_id": "R10", "date_kst": "2026-12-16", "os": "windows", "reported_layout": "잘 모름", "effective_layout": "2beolsik", "age_band": "30s", "is_self": 0, "L": 18, "cu": 63, "kd": 68, "inp": 75, "min2b": 46},
    {"obs_id": "R11", "date_kst": "2026-12-16", "os": "windows", "reported_layout": "모아키", "effective_layout": "2beolsik", "age_band": "30s", "is_self": 0, "L": 12, "cu": 36, "kd": 39, "inp": 39, "min2b": 31},
    {"obs_id": "R12", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "20s", "is_self": 0, "L": 7, "cu": 0, "kd": 23, "inp": 38, "min2b": 19},
    {"obs_id": "R13", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "나랏글", "effective_layout": "ios_jamo_kd", "age_band": "20s", "is_self": 0, "L": 8, "cu": 0, "kd": 25, "inp": 44, "min2b": 19},
    {"obs_id": "R14", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "30s", "is_self": 0, "L": 14, "cu": 0, "kd": 53, "inp": 93, "min2b": 33},
    {"obs_id": "R15", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "20s", "is_self": 0, "L": 14, "cu": 0, "kd": 58, "inp": 89, "min2b": 36},
    {"obs_id": "R16", "date_kst": "2026-12-16", "os": "android", "reported_layout": "천지인", "effective_layout": "cheonjiin", "age_band": "30s", "is_self": 1, "L": 13, "cu": 43, "kd": 48, "inp": 47, "min2b": 31},
    {"obs_id": "R17", "date_kst": "2026-12-16", "os": "android", "reported_layout": "2벌식", "effective_layout": "2beolsik", "age_band": "30s", "is_self": 1, "L": 26, "cu": 69, "kd": 78, "inp": 77, "min2b": 63},
    {"obs_id": "R18", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "30s", "is_self": 0, "L": 12, "cu": 0, "kd": 50, "inp": 75, "min2b": 29},
    {"obs_id": "R19", "date_kst": "2026-12-16", "os": "ios", "reported_layout": "2벌식", "effective_layout": "ios_jamo_kd", "age_band": "20s", "is_self": 0, "L": 10, "cu": 0, "kd": 24, "inp": 42, "min2b": 22},
    {"obs_id": "R20", "date_kst": "2026-12-17", "os": "android", "reported_layout": "잘 모름", "effective_layout": "unknown_android", "age_band": "50s", "is_self": 0, "L": 12, "cu": 61, "kd": 62, "inp": 62, "min2b": 30},
    {"obs_id": "R21", "date_kst": "2026-12-17", "os": "android", "reported_layout": "천지인", "effective_layout": "cheonjiin", "age_band": "60plus", "is_self": 0, "L": 9, "cu": 68, "kd": 75, "inp": 75, "min2b": 22},
    {"obs_id": "R22", "date_kst": "2026-12-17", "os": "android", "reported_layout": "천지인", "effective_layout": "cheonjiin", "age_band": "30s", "is_self": 0, "L": 17, "cu": 69, "kd": 78, "inp": 72, "min2b": 42},
    {"obs_id": "R23", "date_kst": "2026-12-17", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "30s", "is_self": 0, "L": 15, "cu": 0, "kd": 81, "inp": 124, "min2b": 37},
    {"obs_id": "R24", "date_kst": "2026-12-17", "os": "android", "reported_layout": "잘 모름", "effective_layout": "unknown_android", "age_band": "30s", "is_self": 0, "L": 2, "cu": 7, "kd": 7, "inp": 7, "min2b": 5},
    {"obs_id": "R25", "date_kst": "2026-12-17", "os": "ios", "reported_layout": "잘 모름", "effective_layout": "ios_jamo_kd", "age_band": "30s", "is_self": 0, "L": 14, "cu": 0, "kd": 59, "inp": 95, "min2b": 35},
]

# 2026-12-18 26th real-human cohort addition (Zero-PII aggregate counts only; external independent friend-link response, Android, 30s, self-reported 2beolsik).
R26_RECORD: dict[str, Any] = {
    "obs_id": "R26",
    "date_kst": "2026-12-18",
    "os": "android",
    "reported_layout": "2벌식",
    "effective_layout": "2beolsik_qwerty",
    "age_band": "30s",
    "is_self": 0,
    "L": 11,
    "total_chars": 13,
    "cs": 20,
    "cu": 68,
    "ce": 20,
    "kd": 78,
    "inp": 77,
    "min2b": None,
}
LOCKED_N26_RECORDS: list[dict[str, Any]] = [dict(r) for r in LOCKED_N25_RECORDS] + [R26_RECORD]

# 2026-12-18 evening 27th-30th real-human cohort additions (Zero-PII aggregate counts only; external friend-link responses).
R27_RECORD: dict[str, Any] = {
    "obs_id": "R27",
    "date_kst": "2026-12-18",
    "os": "ios",
    "reported_layout": "잘 모름",
    "effective_layout": "ios_jamo_kd",
    "age_band": "20s",
    "is_self": 0,
    "L": 9,
    "total_chars": 12,
    "cs": 0,
    "cu": 0,
    "ce": 0,
    "kd": 26,
    "inp": 44,
    "min2b": None,
}
R28_RECORD: dict[str, Any] = {
    "obs_id": "R28",
    "date_kst": "2026-12-18",
    "os": "android",
    "reported_layout": "천지인",
    "effective_layout": "cheonjiin",
    "age_band": "30s",
    "is_self": 0,
    "L": 3,
    "total_chars": 3,
    "cs": 1,
    "cu": 10,
    "ce": 1,
    "kd": 10,
    "inp": 10,
    "min2b": None,
}
R29_RECORD: dict[str, Any] = {
    "obs_id": "R29",
    "date_kst": "2026-12-18",
    "os": "ios",
    "reported_layout": "2벌식",
    "effective_layout": "ios_jamo_kd",
    "age_band": "30s",
    "is_self": 0,
    "L": 15,
    "total_chars": 19,
    "cs": 0,
    "cu": 0,
    "ce": 0,
    "kd": 63,
    "inp": 98,
    "min2b": None,
}
R30_RECORD: dict[str, Any] = {
    "obs_id": "R30",
    "date_kst": "2026-12-18",
    "os": "android",
    "reported_layout": "잘 모름",
    "effective_layout": "unknown_android",
    "age_band": "30s",
    "is_self": 0,
    "L": 10,
    "total_chars": 12,
    "cs": 3,
    "cu": 23,
    "ce": 3,
    "kd": 25,
    "inp": 25,
    "min2b": None,
}
LOCKED_N30_RECORDS: list[dict[str, Any]] = [dict(r) for r in LOCKED_N26_RECORDS] + [
    R27_RECORD,
    R28_RECORD,
    R29_RECORD,
    R30_RECORD,
]

# Deprecated legacy fixed constants retained strictly as rejected counterfactual T1 benchmarks.
LEGACY_FIXED_CONSTANTS_REJECTED = {
    "ios_jamo_kd": 2.20,
    "moakey": 1.05,
    "2beolsik": 2.35,
    "cheonjiin": 3.50,
}

# Standard text-complexity benchmark (Delta/L = 0.35 -> min2b/L = 2.35) vs pure-CV (Delta/L = 0.0)
STD_COMPLEXITY_DELTA_RATIO = 0.35
UNKNOWN_PI_SENSITIVITY_GRID = (0.2, 0.5, 0.8)

PRIOR_SPECS = {
    "Weak_Flat": {"alpha_lam": 1.2, "beta_lam": 0.6, "log_r_mu": 0.7, "log_r_sd": 0.9},
    "Moon2025_Aalto_Informative": {"alpha_lam": 1.6, "beta_lam": 1.1, "log_r_mu": 0.35, "log_r_sd": 0.55},
    "Heavy_Lower_Tail_Skeptical": {"alpha_lam": 1.1, "beta_lam": 1.4, "log_r_mu": 0.15, "log_r_sd": 0.60},
}


def compute_empirical_ime_cu_kd_ratios() -> dict[str, dict[str, Any]]:
    """Quantify Guardrail (b.2): compositionupdate != keystroke 1:1 non-equivalence on LOCKED_N25_RECORDS."""
    groups = {
        "windows_2beolsik": [r for r in LOCKED_N25_RECORDS if r["os"] == "windows"],
        "android_2beolsik_self": [r for r in LOCKED_N25_RECORDS if r["os"] == "android" and r["effective_layout"] == "2beolsik"],
        "android_cheonjiin_all": [r for r in LOCKED_N25_RECORDS if r["effective_layout"] == "cheonjiin"],
        "android_moakey_self": [r for r in LOCKED_N25_RECORDS if r["effective_layout"] == "moakey"],
    }
    ratios: dict[str, dict[str, Any]] = {}
    for name, rows in groups.items():
        tot_cu = sum(r["cu"] for r in rows)
        tot_kd = sum(r["kd"] for r in rows)
        ratios[name] = {
            "n_rows": len(rows),
            "sum_cu": tot_cu,
            "sum_kd": tot_kd,
            "cu_to_kd_ratio": round(tot_cu / tot_kd, 4) if tot_kd > 0 else 1.0,
        }
    return ratios


def compute_structural_stroke_offset(stratum: str, L_syl: int, min2b: int) -> float:
    """Derive response-specific theoretical minimum stroke baseline from (L, min2b)."""
    delta = max(0, min2b - 2 * L_syl)
    if stratum in ("2beolsik", "ios_jamo_kd"):
        return float(min2b)
    if stratum == "moakey":
        return float(L_syl) + 0.75 * float(delta)
    if stratum == "cheonjiin":
        return 2.85 * float(L_syl) + 1.55 * float(delta)
    raise ValueError(f"Unknown stratum: {stratum}")


def compute_response_offset(
    stratum: str,
    L_syl: int,
    min2b: int,
    regime: str,
    eta_map: dict[str, float],
) -> float:
    """Compute M_{i, layout} under regime in {'T1_fixed_const', 'T2_struct_uncal', 'T3_struct_ime_cal'}."""
    if regime == "T1_fixed_const":
        return LEGACY_FIXED_CONSTANTS_REJECTED[stratum] * float(L_syl)
    stroke_m = compute_structural_stroke_offset(stratum, L_syl, min2b)
    if regime == "T2_struct_uncal":
        return stroke_m
    if regime in ("T3_struct_ime_cal", "T4_unclamped_signed_t"):
        if stratum == "ios_jamo_kd":
            eta = 1.0
        elif stratum == "2beolsik":
            eta = eta_map["2beolsik"]
        elif stratum == "cheonjiin":
            eta = eta_map["cheonjiin"]
        elif stratum == "moakey":
            eta = eta_map["moakey"]
        else:
            eta = 1.0
        return eta * stroke_m
    raise ValueError(f"Unknown offset regime: {regime}")


def _mean_sd(vals: list[float]) -> tuple[float, float]:
    n = len(vals)
    if not n:
        return 0.0, 0.0
    m = sum(vals) / n
    if n == 1:
        return m, 0.0
    v = sum((x - m) ** 2 for x in vals) / (n - 1)
    return m, math.sqrt(v)


def _negbin_logpmf(k: int, mu: float, r: float) -> float:
    if k < 0 or mu <= 0.0 or r <= 0.0:
        return -1e9
    return (
        math.lgamma(k + r)
        - math.lgamma(k + 1)
        - math.lgamma(r)
        + r * math.log(r / (r + mu))
        + k * math.log(mu / (r + mu))
    )


def _gamma_logpdf(x: float, alpha: float, beta: float) -> float:
    if x <= 0.0:
        return -1e9
    return alpha * math.log(beta) - math.lgamma(alpha) + (alpha - 1.0) * math.log(x) - beta * x


def _fit_offset_nb_grid_responses(
    obs_triples: list[tuple[int, int, float, float]],
    prior_name: str,
    *,
    lam_grid_n: int = 36,
    r_grid_vals: tuple[float, ...] = (0.7, 1.1, 1.6, 2.3, 3.2, 4.5, 6.5, 9.5),
) -> dict[str, Any]:
    """2D Bayesian grid quadrature using response-specific offsets M_i.

    obs_triples: list of (y_count, L_syllables, M_i_offset, weight).
    Tracks negative signed residuals d_i = y_i - round(M_i) before max(0, ...) clamping.
    """
    pr = PRIOR_SPECS[prior_name]
    lam_vals = [0.12 + 0.14 * i for i in range(lam_grid_n)]
    log_post: list[tuple[float, float, float]] = []
    max_lp = -1e18

    neg_count = 0
    min_signed_res_bp = 0.0
    for y_cnt, L_syl, m_off, w in obs_triples:
        if w <= 0.0 or L_syl <= 0:
            continue
        res_signed = float(y_cnt) - m_off
        if res_signed < 0.0:
            neg_count += 1
            min_signed_res_bp = min(min_signed_res_bp, 100.0 * res_signed / L_syl)

    for lam in lam_vals:
        lp_lam = _gamma_logpdf(lam, pr["alpha_lam"], pr["beta_lam"])
        for r in r_grid_vals:
            lp_r = -0.5 * ((math.log(r) - pr["log_r_mu"]) / pr["log_r_sd"]) ** 2
            ll = 0.0
            for y_cnt, L_syl, m_off, w in obs_triples:
                if w <= 0.0 or L_syl <= 0:
                    continue
                base = math.floor(m_off)
                excess = max(0, y_cnt - base)
                ll += w * _negbin_logpmf(excess, max(1e-4, lam * L_syl), r)
            tot = lp_lam + lp_r + ll
            log_post.append((lam, r, tot))
            if tot > max_lp:
                max_lp = tot

    weights = [math.exp(lp - max_lp) for _, _, lp in log_post]
    z = sum(weights)
    post = [(lam, r, w / z) for (lam, r, _), w in zip(log_post, weights)]

    post_lam_mean = sum(lam * w for lam, _, w in post)
    post_lam_sd = math.sqrt(max(0.0, sum(((lam - post_lam_mean) ** 2) * w for lam, _, w in post)))
    lam_marg: dict[float, float] = {}
    for lam, _, w in post:
        lam_marg[lam] = lam_marg.get(lam, 0.0) + w
    cum = 0.0
    lam_q05 = lam_vals[0]
    lam_q95 = lam_vals[-1]
    for lam in sorted(lam_marg):
        cum += lam_marg[lam]
        if cum >= 0.05 and lam_q05 == lam_vals[0]:
            lam_q05 = lam
        if cum >= 0.95:
            lam_q95 = lam
            break

    return {
        "prior": prior_name,
        "post": post,
        "post_lambda_mean": round(post_lam_mean, 4),
        "post_lambda_sd": round(post_lam_sd, 4),
        "lambda_ci90_width": round(lam_q95 - lam_q05, 4),
        "neg_residual_count": neg_count,
        "min_signed_residual_bp": round(min_signed_res_bp, 1),
    }


def _predictive_quantiles_bp(fit: dict[str, Any], L_new: int, offset_new: float) -> dict[str, float]:
    """Posterior predictive quantiles (in bp = count/L*100) for given length L_new and structural offset_new."""
    base = math.floor(offset_new)
    max_excess = max(40, int(12 * L_new))
    pmf = [0.0] * (max_excess + 1)
    for lam, r, w in fit["post"]:
        if w < 1e-6:
            continue
        mu = max(1e-4, lam * L_new)
        for e in range(max_excess + 1):
            pmf[e] += w * math.exp(_negbin_logpmf(e, mu, r))
    tot = sum(pmf)
    if tot > 0.0:
        pmf = [p / tot for p in pmf]

    def q_val(q: float) -> float:
        cdf = 0.0
        for e, p in enumerate(pmf):
            cdf += p
            if cdf >= q:
                return round(((base + e) / L_new) * 100.0, 1)
        return round(((base + max_excess) / L_new) * 100.0, 1)

    return {
        "pred_q01_bp": q_val(0.01),
        "pred_q05_bp": q_val(0.05),
        "pred_q50_bp": q_val(0.50),
        "pred_q95_bp": q_val(0.95),
    }


def _unclamped_signed_log_ratio_quantiles_bp(
    obs_triples: list[tuple[int, int, float, float]],
    L_new: int,
    offset_new: float,
    *,
    prior_mu: float = 0.12,
    prior_sd: float = 0.34,
) -> dict[str, float]:
    """Unclamped signed log-ratio u_i = log((y_i + 0.5) / (M_i + 0.5)) predictive interval.

    Never clamps y_i < M_i to zero; allows predictive lower tail below offset_new/L_new cleanly.
    """
    logs: list[float] = []
    weights: list[float] = []
    for y_cnt, L_syl, m_off, w in obs_triples:
        if w <= 0.0 or L_syl <= 0 or m_off <= 0.0:
            continue
        logs.append(math.log((float(y_cnt) + 0.5) / (m_off + 0.5)))
        weights.append(w)

    if not logs:
        mu_post = prior_mu
        sd_pred = prior_sd * math.sqrt(1.0 + 4.0 / max(1, L_new))
    else:
        wsum = sum(weights)
        # Conjugate Normal-Normal location update with finite-L exposure variance
        var_prior = prior_sd ** 2
        mean_obs = sum(u * w for u, w in zip(logs, weights)) / wsum
        var_emp = sum(w * ((u - mean_obs) ** 2) for u, w in zip(logs, weights)) / wsum
        sd_within = math.sqrt((2.0 * var_prior + wsum * var_emp) / (2.0 + wsum))
        prec_post = (1.0 / var_prior) + (wsum / (sd_within ** 2))
        mu_post = ((prior_mu / var_prior) + (wsum * mean_obs / (sd_within ** 2))) / prec_post
        sd_pred = math.sqrt((1.0 / prec_post) + (sd_within ** 2) * (1.0 + 4.0 / max(1, L_new)))

    def q_bp(t_mult: float) -> float:
        y_pred = max(0.0, (offset_new + 0.5) * math.exp(mu_post + t_mult * sd_pred) - 0.5)
        return round((y_pred / L_new) * 100.0, 1)

    return {
        "pred_q01_bp": q_bp(-2.3263),
        "pred_q05_bp": q_bp(-1.6449),
        "pred_q50_bp": q_bp(0.0),
        "pred_q95_bp": q_bp(1.6449),
    }


def _build_eta_map() -> dict[str, float]:
    ratios = compute_empirical_ime_cu_kd_ratios()
    return {
        "ios_jamo_kd": 1.0,
        "2beolsik": ratios["windows_2beolsik"]["cu_to_kd_ratio"],
        "cheonjiin": ratios["android_cheonjiin_all"]["cu_to_kd_ratio"],
        "moakey": ratios["android_moakey_self"]["cu_to_kd_ratio"],
    }


def _collect_stratum_obs(
    stratum: str,
    *,
    include_self: bool,
    pi_2beolsik_for_unknown: float | None,
    regime: str,
    eta_map: dict[str, float],
) -> list[tuple[int, int, float, float]]:
    """Collect (y, L, M_i, weight) triples for given stratum & Android '잘 모름' grid weight pi."""
    triples: list[tuple[int, int, float, float]] = []
    for r in LOCKED_N25_RECORDS:
        if not include_self and r["is_self"] == 1:
            continue
        m_i = compute_response_offset(stratum, r["L"], r["min2b"], regime, eta_map)
        if stratum == "ios_jamo_kd":
            if r["os"] == "ios":
                triples.append((r["kd"], r["L"], m_i, 1.0))
        elif stratum == "moakey":
            if r["effective_layout"] == "moakey":
                triples.append((r["cu"], r["L"], m_i, 1.0))
        elif stratum == "2beolsik":
            if r["os"] == "windows":
                # Windows PC uses physical 2벌식 even when respondent checks '잘 모름'/'모아키'
                triples.append((r["cu"], r["L"], m_i, 1.0))
            elif r["os"] == "android" and r["effective_layout"] == "2beolsik":
                triples.append((r["cu"], r["L"], m_i, 1.0))
            elif r["effective_layout"] == "unknown_android" and pi_2beolsik_for_unknown is not None:
                if pi_2beolsik_for_unknown > 0.0:
                    triples.append((r["cu"], r["L"], m_i, pi_2beolsik_for_unknown))
        elif stratum == "cheonjiin":
            if r["effective_layout"] == "cheonjiin":
                triples.append((r["cu"], r["L"], m_i, 1.0))
            elif r["effective_layout"] == "unknown_android" and pi_2beolsik_for_unknown is not None:
                pi_cji = 1.0 - pi_2beolsik_for_unknown
                if pi_cji > 0.0:
                    triples.append((r["cu"], r["L"], m_i, pi_cji))
    return triples


def build_unknown_pi_sensitivity_rows(eta_map: dict[str, float]) -> list[dict[str, Any]]:
    """Guardrail (e): fixed sensitivity grid pi_2beolsik in {0.2, 0.5, 0.8} (+ endpoints 0.0, 1.0) on Android '잘 모름'."""
    pi_grid = (0.0, 0.2, 0.5, 0.8, 1.0)
    rows: list[dict[str, Any]] = []
    for stratum in ("2beolsik", "cheonjiin"):
        temp_rows: list[dict[str, Any]] = []
        for pi_2b in pi_grid:
            obs = _collect_stratum_obs(
                stratum,
                include_self=False,
                pi_2beolsik_for_unknown=pi_2b,
                regime="T3_struct_ime_cal",
                eta_map=eta_map,
            )
            eff_n = round(sum(w for _, _, _, w in obs), 2)
            fit = _fit_offset_nb_grid_responses(obs, "Moon2025_Aalto_Informative")
            m_4 = compute_response_offset(stratum, 4, round(4 * (2.0 + STD_COMPLEXITY_DELTA_RATIO)), "T3_struct_ime_cal", eta_map)
            m_15 = compute_response_offset(stratum, 15, round(15 * (2.0 + STD_COMPLEXITY_DELTA_RATIO)), "T3_struct_ime_cal", eta_map)
            m_40 = compute_response_offset(stratum, 40, round(40 * (2.0 + STD_COMPLEXITY_DELTA_RATIO)), "T3_struct_ime_cal", eta_map)
            q4 = _predictive_quantiles_bp(fit, 4, m_4)
            q15 = _predictive_quantiles_bp(fit, 15, m_15)
            q40 = _predictive_quantiles_bp(fit, 40, m_40)
            uncl15 = _unclamped_signed_log_ratio_quantiles_bp(obs, 15, m_15)
            temp_rows.append(
                {
                    "stratum": stratum,
                    "pi_2beolsik_android_unknown": pi_2b,
                    "pi_cheonjiin_android_unknown": round(1.0 - pi_2b, 2),
                    "grid_role": "core_sensitivity_grid" if pi_2b in UNKNOWN_PI_SENSITIVITY_GRID else "endpoint_reference",
                    "effective_n": eff_n,
                    "post_excess_lambda_mean": fit["post_lambda_mean"],
                    "nb_L4_q05_bp": q4["pred_q05_bp"],
                    "nb_L15_q01_bp": q15["pred_q01_bp"],
                    "nb_L15_q05_bp": q15["pred_q05_bp"],
                    "nb_L15_q50_bp": q15["pred_q50_bp"],
                    "nb_L15_q95_bp": q15["pred_q95_bp"],
                    "nb_L40_q05_bp": q40["pred_q05_bp"],
                    "unclamped_L15_q05_bp": uncl15["pred_q05_bp"],
                    "unclamped_L15_q95_bp": uncl15["pred_q95_bp"],
                }
            )
        core = [r for r in temp_rows if r["grid_role"] == "core_sensitivity_grid"]
        q05_span = round(max(r["unclamped_L15_q05_bp"] for r in core) - min(r["unclamped_L15_q05_bp"] for r in core), 1)
        q95_span = round(max(r["nb_L15_q95_bp"] for r in core) - min(r["nb_L15_q95_bp"] for r in core), 1)
        for r in temp_rows:
            r["grid_02_08_unclamped_q05_span_bp"] = q05_span
            r["grid_02_08_nb_q95_span_bp"] = q95_span
            rows.append(r)
    return rows


def build_offset_truncation_sensitivity_rows(eta_map: dict[str, float]) -> list[dict[str, Any]]:
    """Guardrail (b.3): compare fixed vs structural vs IME-calibrated zero-clamp vs unclamped signed log-ratio."""
    rows: list[dict[str, Any]] = []
    # Include Cheonjiin (all_incl_self so R16 3.31bp is visible; and indep_only) + MoaKey (incl_self R01) + 2beolsik (indep)
    specs = [
        ("cheonjiin", True, "pure_cv_delta0", 0.0, 15),
        ("cheonjiin", True, "std_delta035", STD_COMPLEXITY_DELTA_RATIO, 15),
        ("cheonjiin", False, "pure_cv_delta0", 0.0, 15),
        ("moakey", True, "pure_cv_delta0", 0.0, 15),
        ("moakey", True, "std_delta035", STD_COMPLEXITY_DELTA_RATIO, 15),
        ("2beolsik", False, "pure_cv_delta0", 0.0, 15),
        ("2beolsik", False, "std_delta035", STD_COMPLEXITY_DELTA_RATIO, 15),
    ]
    regimes = ("T1_fixed_const", "T2_struct_uncal", "T3_struct_ime_cal", "T4_unclamped_signed_t")
    for stratum, incl_self, comp_profile, delta_ratio, L_eval in specs:
        min2b_eval = round(L_eval * (2.0 + delta_ratio))
        obs_t4 = _collect_stratum_obs(
            stratum,
            include_self=incl_self,
            pi_2beolsik_for_unknown=0.5,
            regime="T4_unclamped_signed_t",
            eta_map=eta_map,
        )
        m_eff_eval = compute_response_offset(stratum, L_eval, min2b_eval, "T3_struct_ime_cal", eta_map)
        q_t4 = _unclamped_signed_log_ratio_quantiles_bp(obs_t4, L_eval, m_eff_eval)

        for reg in regimes:
            obs = _collect_stratum_obs(
                stratum,
                include_self=incl_self,
                pi_2beolsik_for_unknown=0.5,
                regime=reg,
                eta_map=eta_map,
            )
            m_eval = compute_response_offset(stratum, L_eval, min2b_eval, reg, eta_map)
            neg_cnt = sum(1 for y, L_i, m_i, w in obs if w > 0 and (float(y) - m_i) < 0.0)
            min_res_bp = round(
                min([0.0] + [100.0 * (float(y) - m_i) / L_i for y, L_i, m_i, w in obs if w > 0]),
                1,
            )
            if reg == "T4_unclamped_signed_t":
                q = q_t4
                lam_mean = "signed_log_ratio"
            else:
                fit = _fit_offset_nb_grid_responses(obs, "Moon2025_Aalto_Informative")
                q = _predictive_quantiles_bp(fit, L_eval, m_eval)
                lam_mean = fit["post_lambda_mean"]

            rows.append(
                {
                    "stratum": stratum,
                    "include_self_exp": incl_self,
                    "complexity_profile": comp_profile,
                    "L_eval": L_eval,
                    "regime": reg,
                    "eval_offset_per_syl_bp": round((m_eval / L_eval) * 100.0, 1),
                    "neg_residual_count": neg_cnt,
                    "min_signed_residual_bp": min_res_bp,
                    "post_excess_lambda_or_model": lam_mean,
                    "L15_q01_bp": q["pred_q01_bp"],
                    "L15_q05_bp": q["pred_q05_bp"],
                    "L15_q50_bp": q["pred_q50_bp"],
                    "L15_q95_bp": q["pred_q95_bp"],
                    "q05_minus_unclamped_t4_bp": round(q["pred_q05_bp"] - q_t4["pred_q05_bp"], 1),
                }
            )
    return rows


def build_posterior_strata_and_counterfactuals() -> tuple[
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
    list[dict[str, Any]],
]:
    """Run all 5 statistical guardrails (a)-(e) and return all SS-R3/SS-R3R CSV row lists."""
    eta_map = _build_eta_map()
    unknown_pi_rows = build_unknown_pi_sensitivity_rows(eta_map)
    trunc_rows = build_offset_truncation_sensitivity_rows(eta_map)

    def eval_offsets_std(stratum: str, regime: str = "T3_struct_ime_cal") -> tuple[float, float, float]:
        return (
            compute_response_offset(stratum, 4, round(4 * (2.0 + STD_COMPLEXITY_DELTA_RATIO)), regime, eta_map),
            compute_response_offset(stratum, 15, round(15 * (2.0 + STD_COMPLEXITY_DELTA_RATIO)), regime, eta_map),
            compute_response_offset(stratum, 40, round(40 * (2.0 + STD_COMPLEXITY_DELTA_RATIO)), regime, eta_map),
        )

    posterior_rows: list[dict[str, Any]] = []
    sensitivity_rows: list[dict[str, Any]] = []

    # Neutral grid midpoint pi=0.5 (never point-estimated) vs full 2beolsik ablation pi=1.0
    configs = [
        ("ios_jamo_kd", "ios_keydown", False, 0.5, "official_indep_n15"),
        ("moakey", "non_ios_comp", False, 0.5, "official_indep_n0_prior_only"),
        ("moakey", "non_ios_comp", True, 0.5, "audit_incl_self_n1"),
        ("2beolsik", "non_ios_comp", False, 0.5, "official_indep_pi05_midpoint"),
        ("2beolsik", "non_ios_comp", False, 1.0, "ablation_unknown_as_2beolsik_pi1"),
        ("2beolsik", "non_ios_comp", True, 0.5, "audit_incl_self_pi05"),
        ("cheonjiin", "non_ios_comp", False, 0.5, "official_indep_pi05_midpoint"),
        ("cheonjiin", "non_ios_comp", True, 0.5, "audit_incl_self_pi05"),
    ]
    for stratum, metric_sys, incl_self, pi_2b, tag in configs:
        obs = _collect_stratum_obs(
            stratum,
            include_self=incl_self,
            pi_2beolsik_for_unknown=pi_2b,
            regime="T3_struct_ime_cal",
            eta_map=eta_map,
        )
        eff_n = round(sum(w for _, _, _, w in obs), 2)
        fit = _fit_offset_nb_grid_responses(obs, "Moon2025_Aalto_Informative")
        m4, m15, m40 = eval_offsets_std(stratum)
        q4 = _predictive_quantiles_bp(fit, 4, m4)
        q15 = _predictive_quantiles_bp(fit, 15, m15)
        q40 = _predictive_quantiles_bp(fit, 40, m40)
        uncl15 = _unclamped_signed_log_ratio_quantiles_bp(obs, 15, m15)
        posterior_rows.append(
            {
                "stratum": stratum,
                "metric_system": metric_sys,
                "analysis_mode": tag,
                "include_self_exp": incl_self,
                "pi_2beolsik_grid": pi_2b,
                "raw_row_count": len(obs),
                "effective_n": eff_n,
                "eta_ime_cu_kd": round(eta_map[stratum], 4),
                "std_offset_L15_bp": round((m15 / 15.0) * 100.0, 1),
                "neg_residual_count": fit["neg_residual_count"],
                "post_excess_lambda_mean": fit["post_lambda_mean"],
                "post_excess_lambda_sd": fit["post_lambda_sd"],
                "lambda_ci90_width": fit["lambda_ci90_width"],
                "nb_L4_q01_bp": q4["pred_q01_bp"],
                "nb_L4_q05_bp": q4["pred_q05_bp"],
                "nb_L15_q01_bp": q15["pred_q01_bp"],
                "nb_L15_q05_bp": q15["pred_q05_bp"],
                "nb_L15_q50_bp": q15["pred_q50_bp"],
                "nb_L15_q95_bp": q15["pred_q95_bp"],
                "nb_L40_q05_bp": q40["pred_q05_bp"],
                "unclamped_L15_q05_bp": uncl15["pred_q05_bp"],
            }
        )

    for stratum in ("ios_jamo_kd", "moakey", "2beolsik", "cheonjiin"):
        obs = _collect_stratum_obs(
            stratum,
            include_self=False,
            pi_2beolsik_for_unknown=0.5,
            regime="T3_struct_ime_cal",
            eta_map=eta_map,
        )
        m4, m15, _ = eval_offsets_std(stratum)
        for p_name in ("Weak_Flat", "Moon2025_Aalto_Informative", "Heavy_Lower_Tail_Skeptical"):
            fit = _fit_offset_nb_grid_responses(obs, p_name)
            q4 = _predictive_quantiles_bp(fit, 4, m4)
            q15 = _predictive_quantiles_bp(fit, 15, m15)
            uncl15 = _unclamped_signed_log_ratio_quantiles_bp(obs, 15, m15)
            sensitivity_rows.append(
                {
                    "stratum": stratum,
                    "prior_name": p_name,
                    "effective_n": round(sum(w for _, _, _, w in obs), 2),
                    "std_offset_L15_bp": round((m15 / 15.0) * 100.0, 1),
                    "post_excess_lambda_mean": fit["post_lambda_mean"],
                    "post_excess_lambda_sd": fit["post_lambda_sd"],
                    "nb_L4_q05_bp": q4["pred_q05_bp"],
                    "nb_L15_q01_bp": q15["pred_q01_bp"],
                    "nb_L15_q05_bp": q15["pred_q05_bp"],
                    "nb_L15_q95_bp": q15["pred_q95_bp"],
                    "unclamped_L15_q05_bp": uncl15["pred_q05_bp"],
                }
            )

    # Counterfactual comparisons (a)-(e)
    all_raw_cu_bp = [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS]
    m_all, s_all = _mean_sd(all_raw_cu_bp)

    grp_raw = {
        "moakey": [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["effective_layout"] == "moakey"],
        "2beolsik": [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["effective_layout"] == "2beolsik"],
        "cheonjiin": [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["effective_layout"] == "cheonjiin"],
    }
    mu_0 = sum(sum(v) / len(v) for v in grp_raw.values()) / len(grp_raw)
    tau2 = 110.0 ** 2
    sig2 = 140.0 ** 2
    n_moa = len(grp_raw["moakey"])
    y_moa = grp_raw["moakey"][0]
    w_shrink = (n_moa / sig2) / (n_moa / sig2 + 1.0 / tau2)
    moa_raw_pooled_mean = w_shrink * y_moa + (1.0 - w_shrink) * mu_0
    moa_offset_row = next(r for r in posterior_rows if r["stratum"] == "moakey" and r["analysis_mode"] == "audit_incl_self_n1")

    # Compare fixed constant T1 vs unclamped T4 on pure-CV Cheonjiin (incl self R16 3.31bp)
    cji_t1_pure = next(
        r for r in trunc_rows
        if r["stratum"] == "cheonjiin" and r["include_self_exp"] is True
        and r["complexity_profile"] == "pure_cv_delta0" and r["regime"] == "T1_fixed_const"
    )
    cji_t4_pure = next(
        r for r in trunc_rows
        if r["stratum"] == "cheonjiin" and r["include_self_exp"] is True
        and r["complexity_profile"] == "pure_cv_delta0" and r["regime"] == "T4_unclamped_signed_t"
    )

    andr_indep_bp = [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["os"] == "android" and r["is_self"] == 0]
    m_ai, s_ai = _mean_sd(andr_indep_bp)
    andr_all_bp = [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["os"] == "android"]
    m_aa, _ = _mean_sd(andr_all_bp)

    ios_row = next(r for r in posterior_rows if r["stratum"] == "ios_jamo_kd")
    cji_row = next(r for r in posterior_rows if r["stratum"] == "cheonjiin" and r["include_self_exp"] is False)
    pi_2b_core = [r for r in unknown_pi_rows if r["stratum"] == "2beolsik" and r["grid_role"] == "core_sensitivity_grid"]
    pi_2b_end1 = next(r for r in unknown_pi_rows if r["stratum"] == "2beolsik" and r["pi_2beolsik_android_unknown"] == 1.0)
    pi_2b_mid = next(r for r in unknown_pi_rows if r["stratum"] == "2beolsik" and r["pi_2beolsik_android_unknown"] == 0.5)
    pi_2b_low = next(r for r in unknown_pi_rows if r["stratum"] == "2beolsik" and r["pi_2beolsik_android_unknown"] == 0.2)
    pi_2b_hi = next(r for r in unknown_pi_rows if r["stratum"] == "2beolsik" and r["pi_2beolsik_android_unknown"] == 0.8)

    cf_rows = [
        {
            "counterfactual_id": "CF_SS3a_naive_pooled_ios_plus_nonios_gaussian",
            "guardrail": "(a) Structural-Zero Separation",
            "metric_target": "All n=25 raw comp_bp",
            "baseline_or_offset_val": ios_row["nb_L15_q05_bp"],
            "cf_flawed_val": round(m_all - 2.3263 * s_all, 1),
            "distortion_delta": round(m_all - 2.3263 * s_all, 1),
            "verdict": "REJECTED_NEGATIVE_SUPPORT_NONPHYSICAL",
            "evidence_note": f"Pooled comp_bp mean={m_all:.1f}, sd={s_all:.1f} -> Q01={m_all - 2.3263*s_all:.1f}bp (<0!); iOS kd preserves L15 Q05={ios_row['nb_L15_q05_bp']}bp",
        },
        {
            "counterfactual_id": "CF_SS3b_raw_partial_pooling_moakey_upward_shrinkage",
            "guardrail": "(b.1) Automata Offset vs Raw Pooling",
            "metric_target": "MoaKey R01 (114.3bp) pooled mean vs struct offset Q05",
            "baseline_or_offset_val": moa_offset_row["nb_L15_q05_bp"],
            "cf_flawed_val": round(moa_raw_pooled_mean, 1),
            "distortion_delta": round(moa_raw_pooled_mean - y_moa, 1),
            "verdict": "REJECTED_UPWARD_SHRINKAGE_CAUSES_MOAKEY_FP",
            "evidence_note": f"Raw pooling pulls MoaKey 114.3bp -> {moa_raw_pooled_mean:.1f}bp (+{moa_raw_pooled_mean - y_moa:.1f}bp); structural IME-cal Q05={moa_offset_row['nb_L15_q05_bp']}bp",
        },
        {
            "counterfactual_id": "CF_SS3b2_fixed_const_350_zero_clamp_crushes_lower_tail",
            "guardrail": "(b.2-3) Fixed 3.50 + Zero-Clamp vs T4 Unclamped",
            "metric_target": "Cheonjiin pure-CV L15 Q05 & R16 (330.8bp) residual",
            "baseline_or_offset_val": cji_t4_pure["L15_q05_bp"],
            "cf_flawed_val": cji_t1_pure["L15_q05_bp"],
            "distortion_delta": round(cji_t1_pure["L15_q05_bp"] - cji_t4_pure["L15_q05_bp"], 1),
            "verdict": "REJECTED_FIXED_CONST_AND_CLAMP_FLOOR_BIAS",
            "evidence_note": f"R16 cu/L=330.8bp < fixed 350bp (residual {cji_t1_pure['min_signed_residual_bp']}bp); zero-clamp pins Q05={cji_t1_pure['L15_q05_bp']}bp vs unclamped {cji_t4_pure['L15_q05_bp']}bp",
        },
        {
            "counterfactual_id": "CF_SS3c_homoscedastic_normal_short_L4_android",
            "guardrail": "(c) log(L_i) Exposure Count Model",
            "metric_target": "Android indep n=4 Q05 at L=4 vs homoscedastic Normal",
            "baseline_or_offset_val": cji_row["nb_L4_q05_bp"],
            "cf_flawed_val": round(m_ai - 1.6449 * s_ai * math.sqrt(1.0 + 1.0 / len(andr_indep_bp)), 1),
            "distortion_delta": round((m_ai - 1.6449 * s_ai * math.sqrt(1.25)) - cji_row["nb_L4_q05_bp"], 1),
            "verdict": "REJECTED_IGNORES_1_OVER_L_AND_ASYMMETRY",
            "evidence_note": f"Homoscedastic mean={m_ai:.1f}, sd={s_ai:.1f} -> {m_ai - 1.6449*s_ai*math.sqrt(1.25):.1f}bp ignores L=4 vs L=40 scaling",
        },
        {
            "counterfactual_id": "CF_SS3d_include_researcher_self_pseudoreplication",
            "guardrail": "(d) Pseudoreplication Exclusion",
            "metric_target": "Android mean_bp n_all=7 vs n_indep=4",
            "baseline_or_offset_val": round(m_ai, 1),
            "cf_flawed_val": round(m_aa, 1),
            "distortion_delta": round(m_aa - m_ai, 1),
            "verdict": "EXCLUDED_FROM_OFFICIAL_LIKELIHOOD_N22",
            "evidence_note": f"3 self-exp rows drag Android mean {m_ai:.1f}->{m_aa:.1f}bp ({m_aa - m_ai:.1f}bp) & mask MoaKey/Android-QWERTY n_indep=0",
        },
        {
            "counterfactual_id": "CF_SS3e_unknown_layout_pi_sensitivity_vs_determ",
            "guardrail": "(e) Android '잘 모름' Non-Identifiable pi in {0.2, 0.5, 0.8}",
            "metric_target": "2beolsik L15 Q95 shift across pi=0.2..0.8 vs pi=1.0",
            "baseline_or_offset_val": pi_2b_mid["nb_L15_q95_bp"],
            "cf_flawed_val": pi_2b_end1["nb_L15_q95_bp"],
            "distortion_delta": round(pi_2b_hi["nb_L15_q95_bp"] - pi_2b_low["nb_L15_q95_bp"], 1),
            "verdict": "REPORT_PI_GRID_02_05_08_NO_POINT_ESTIMATE",
            "evidence_note": f"n=2 (R20=508.3bp, R24=350bp L=2) leaves pi unidentifiable; pi in {{0.2,0.5,0.8}} shifts 2b L15 Q95 [{pi_2b_low['nb_L15_q95_bp']}..{pi_2b_hi['nb_L15_q95_bp']}]bp (pi=1.0: {pi_2b_end1['nb_L15_q95_bp']}bp); unclamp Q05 span {pi_2b_core[0]['grid_02_08_unclamped_q05_span_bp']}bp",
        },
    ]

    return posterior_rows, cf_rows, sensitivity_rows, trunc_rows, unknown_pi_rows


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run_ss_r3() -> dict[str, Any]:
    eta_ratios = compute_empirical_ime_cu_kd_ratios()
    posterior_rows, cf_rows, sensitivity_rows, trunc_rows, unknown_pi_rows = build_posterior_strata_and_counterfactuals()
    _write_csv(OUT_POSTERIOR_CSV, posterior_rows)
    _write_csv(OUT_CF_MODELS_CSV, cf_rows)
    _write_csv(OUT_SENS_CSV, sensitivity_rows)
    _write_csv(OUT_TRUNC_SENS_CSV, trunc_rows)
    _write_csv(OUT_UNKNOWN_PI_CSV, unknown_pi_rows)
    return {
        "eta_ratios": eta_ratios,
        "posterior_rows": posterior_rows,
        "counterfactual_rows": cf_rows,
        "sensitivity_rows": sensitivity_rows,
        "truncation_rows": trunc_rows,
        "unknown_pi_rows": unknown_pi_rows,
    }


if __name__ == "__main__":
    res = run_ss_r3()
    print("=== SS-R3R EMPIRICAL IME cu/kd NON-1:1 RATIOS ===")
    for k, v in res["eta_ratios"].items():
        print(f"  {k:24s}: cu={v['sum_cu']} / kd={v['sum_kd']} -> eta={v['cu_to_kd_ratio']}")
    print("\n=== SS-R3R AUTOMATA SYLLABLE DERIVATION EXAMPLES ===")
    for sample in ("그니시", "가나다", "김밥", "구두 사러 가니", "김치찌개랑 계란말이를 자주 먹어요", "괜찮다", "닭값"):
        print(f"  {sample}: {compute_hangul_automata_min_strokes(sample)}")
    print("\n=== SS-R3R OFFSET & TRUNCATION SENSITIVITY (Cheonjiin & MoaKey) ===")
    for r in res["truncation_rows"]:
        if r["stratum"] in ("cheonjiin", "moakey") and r["include_self_exp"] is True and r["complexity_profile"] == "pure_cv_delta0":
            print(
                f"  {r['stratum']:10s} | {r['regime']:22s} | off={r['eval_offset_per_syl_bp']:5.1f} | "
                f"neg={r['neg_residual_count']} ({r['min_signed_residual_bp']:5.1f}bp) | "
                f"L15=[{r['L15_q05_bp']:5.1f}, {r['L15_q95_bp']:5.1f}] | dQ05={r['q05_minus_unclamped_t4_bp']}"
            )
    print("\n=== SS-R3R UNKNOWN '잘 모름' PI SENSITIVITY GRID (n=2: R20, R24) ===")
    for r in res["unknown_pi_rows"]:
        print(
            f"  {r['stratum']:10s} | pi_2b={r['pi_2beolsik_android_unknown']} | neff={r['effective_n']:4.2f} | "
            f"NB L15=[{r['nb_L15_q05_bp']:5.1f}, {r['nb_L15_q95_bp']:5.1f}] | uncl_Q05={r['unclamped_L15_q05_bp']:5.1f}"
        )
