"""Five-guardrail offset-decomposed & exposure-aware small-sample inference (SS-R3, stdlib only).

Implements deterministic numerical quadrature (grid Bayes over Negative Binomial and Shifted Log-Normal
models) on the locked n=25 (n_indep=22) human cohort without third-party dependencies or raw PII.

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

# Zero-typo mechanical minimum per Hangul syllable for each layout automata
LAYOUT_OFFSETS = {
    "ios_jamo_kd": 2.20,   # iOS WebKit keydown density floor (no composition events)
    "moakey": 1.05,        # Gesture single-stroke CV + batchim
    "2beolsik": 2.35,      # Standard Korean 2-set jamo composition updates/syllable
    "cheonjiin": 3.50,     # Vowel dot/line + consonant multi-tap composition updates/syllable
}

# Exact locked 2026-12-17 17:53 KST Q1 numeric cohort (0 bytes of free text or raw UA).
# Tuple fields:
# (obs_id, date_kst, os, reported_layout, effective_self_layout, age_band, is_self, q1_L, q1_cu, q1_kd, q1_inp, q1_min2b)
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

PRIOR_SPECS = {
    "Weak_Flat": {"alpha_lam": 1.2, "beta_lam": 0.6, "log_r_mu": 0.7, "log_r_sd": 0.9},
    "Moon2025_Aalto_Informative": {"alpha_lam": 1.6, "beta_lam": 1.1, "log_r_mu": 0.35, "log_r_sd": 0.55},
    "Heavy_Lower_Tail_Skeptical": {"alpha_lam": 1.1, "beta_lam": 1.4, "log_r_mu": 0.15, "log_r_sd": 0.60},
}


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


def _fit_offset_nb_grid(
    obs_pairs: list[tuple[int, int, float]],
    offset_rate: float,
    prior_name: str,
    *,
    lam_grid_n: int = 36,
    r_grid_vals: tuple[float, ...] = (0.7, 1.1, 1.6, 2.3, 3.2, 4.5, 6.5, 9.5),
) -> dict[str, Any]:
    """2D Bayesian grid quadrature over excess rate lambda (per syllable) and NB dispersion r.

    obs_pairs: list of (y_count, L_syllables, weight) where excess e_i = max(0, y_count - floor(offset_rate * L_i)).
    """
    pr = PRIOR_SPECS[prior_name]
    lam_vals = [0.12 + 0.14 * i for i in range(lam_grid_n)]  # 0.12 .. 5.02 excess strokes/syllable
    log_post: list[tuple[float, float, float]] = []
    max_lp = -1e18

    for lam in lam_vals:
        lp_lam = _gamma_logpdf(lam, pr["alpha_lam"], pr["beta_lam"])
        for r in r_grid_vals:
            lp_r = -0.5 * ((math.log(r) - pr["log_r_mu"]) / pr["log_r_sd"]) ** 2
            ll = 0.0
            for y_cnt, L_syl, w in obs_pairs:
                if w <= 0.0 or L_syl <= 0:
                    continue
                base = math.floor(offset_rate * L_syl)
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
    # Marginal CI on lambda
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
        "offset_rate": offset_rate,
        "prior": prior_name,
        "post": post,
        "post_lambda_mean": round(post_lam_mean, 4),
        "post_lambda_sd": round(post_lam_sd, 4),
        "lambda_ci90_width": round(lam_q95 - lam_q05, 4),
    }


def _predictive_quantiles_bp(fit: dict[str, Any], L_new: int) -> dict[str, float]:
    """Compute exact posterior predictive CDF & quantiles (in bp = count/L*100) for new length L_new."""
    base = math.floor(fit["offset_rate"] * L_new)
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


def _shifted_lognormal_quantiles_bp(obs_pairs: list[tuple[int, int, float]], offset_rate: float, L_new: int) -> dict[str, float]:
    """Compare exposure-adjusted shifted log-normal model on excess rate per syllable."""
    rates = []
    weights = []
    for y_cnt, L_syl, w in obs_pairs:
        if w <= 0.0 or L_syl <= 0:
            continue
        excess = max(0.25, float(y_cnt) - offset_rate * L_syl)
        rates.append(math.log(excess / L_syl))
        weights.append(w)
    if not rates:
        mu = math.log(0.45)
        sd = 0.65
    else:
        wsum = sum(weights)
        mu = sum(r * w for r, w in zip(rates, weights)) / wsum
        # Empirical Bayes shrinkage toward weakly informative excess log-sd=0.65 + finite-L scaling
        var_emp = sum(w * ((r - mu) ** 2) for r, w in zip(rates, weights)) / max(1e-6, wsum)
        sd = math.sqrt((2.0 * (0.65 ** 2) + wsum * var_emp) / (2.0 + wsum)) * math.sqrt(1.0 + 3.0 / max(1, L_new))

    def z_q(z: float) -> float:
        exc_rate = math.exp(mu + z * sd)
        return round((offset_rate + exc_rate) * 100.0, 1)

    return {"pred_q01_bp": z_q(-2.3263), "pred_q05_bp": z_q(-1.6449), "pred_q50_bp": z_q(0.0), "pred_q95_bp": z_q(1.6449)}


def compute_unknown_layout_mixture_posteriors() -> list[dict[str, Any]]:
    """Evaluate Guardrail (e): R20 (50s 508.3bp) and R24 (30s 350.0bp) under 2beolsik + cheonjiin mixture."""
    # Fit baseline clean likelihoods from clear PC 2beolsik (R03, R11) and independent Cheonjiin (R21, R22)
    obs_2b = [(r["cu"], r["L"], 1.0) for r in LOCKED_N25_RECORDS if r["is_self"] == 0 and r["reported_layout"] == "2벌식" and r["os"] != "ios"]
    obs_cji = [(r["cu"], r["L"], 1.0) for r in LOCKED_N25_RECORDS if r["is_self"] == 0 and r["reported_layout"] == "천지인"]
    fit_2b = _fit_offset_nb_grid(obs_2b, LAYOUT_OFFSETS["2beolsik"], "Moon2025_Aalto_Informative")
    fit_cji = _fit_offset_nb_grid(obs_cji, LAYOUT_OFFSETS["cheonjiin"], "Moon2025_Aalto_Informative")

    def marg_likelihood(fit: dict[str, Any], y: int, L: int) -> float:
        base = math.floor(fit["offset_rate"] * L)
        excess = max(0, y - base)
        acc = 0.0
        for lam, r, w in fit["post"]:
            acc += w * math.exp(_negbin_logpmf(excess, max(1e-4, lam * L), r))
        return max(1e-12, acc)

    targets = [
        ("R20_android_50s_unknown_508bp", next(r for r in LOCKED_N25_RECORDS if r["obs_id"] == "R20"), 0.35),
        ("R24_android_30s_unknown_350bp", next(r for r in LOCKED_N25_RECORDS if r["obs_id"] == "R24"), 0.65),
        ("R10_windows_30s_unknown_350bp", next(r for r in LOCKED_N25_RECORDS if r["obs_id"] == "R10"), 0.90),
    ]
    out = []
    for label, row, prior_2b in targets:
        l_2b = marg_likelihood(fit_2b, row["cu"], row["L"])
        l_cji = marg_likelihood(fit_cji, row["cu"], row["L"])
        num_2b = prior_2b * l_2b
        num_cji = (1.0 - prior_2b) * l_cji
        post_2b = num_2b / (num_2b + num_cji)
        out.append(
            {
                "case_id": label,
                "os": row["os"],
                "age_band": row["age_band"],
                "L": row["L"],
                "cu": row["cu"],
                "cu_bp": round(100.0 * row["cu"] / row["L"], 1),
                "prior_p_2beolsik": prior_2b,
                "post_p_2beolsik": round(post_2b, 4),
                "post_p_cheonjiin": round(1.0 - post_2b, 4),
            }
        )
    return out


def build_posterior_strata_and_counterfactuals() -> tuple[list[dict[str, Any]], list[dict[str, Any]], list[dict[str, Any]]]:
    """Run all 5 statistical guardrails (a)-(e) and return (posterior_rows, cf_rows, sensitivity_rows)."""
    mix_info = {m["case_id"]: m for m in compute_unknown_layout_mixture_posteriors()}
    p_r20_2b = mix_info["R20_android_50s_unknown_508bp"]["post_p_2beolsik"]
    p_r24_2b = mix_info["R24_android_30s_unknown_350bp"]["post_p_2beolsik"]
    p_r10_2b = mix_info["R10_windows_30s_unknown_350bp"]["post_p_2beolsik"]

    def get_obs(stratum: str, include_self: bool, use_mixture: bool) -> list[tuple[int, int, float]]:
        pairs: list[tuple[int, int, float]] = []
        for r in LOCKED_N25_RECORDS:
            if not include_self and r["is_self"] == 1:
                continue
            if stratum == "ios_jamo_kd":
                if r["os"] == "ios":
                    pairs.append((r["kd"], r["L"], 1.0))
            elif stratum == "moakey":
                if r["effective_layout"] == "moakey":
                    pairs.append((r["cu"], r["L"], 1.0))
            elif stratum == "2beolsik":
                if r["os"] == "windows":
                    w = p_r10_2b if (use_mixture and r["reported_layout"] == "잘 모름") else 1.0
                    pairs.append((r["cu"], r["L"], w))
                elif r["os"] == "android" and r["effective_layout"] == "2beolsik":
                    pairs.append((r["cu"], r["L"], 1.0))
                elif r["os"] == "android" and r["reported_layout"] == "잘 모름":
                    if r["obs_id"] == "R20":
                        pairs.append((r["cu"], r["L"], p_r20_2b if use_mixture else 1.0))
                    elif r["obs_id"] == "R24":
                        pairs.append((r["cu"], r["L"], p_r24_2b if use_mixture else 1.0))
            elif stratum == "cheonjiin":
                if r["effective_layout"] == "cheonjiin":
                    pairs.append((r["cu"], r["L"], 1.0))
                elif use_mixture and r["obs_id"] == "R20":
                    pairs.append((r["cu"], r["L"], 1.0 - p_r20_2b))
                elif use_mixture and r["obs_id"] == "R24":
                    pairs.append((r["cu"], r["L"], 1.0 - p_r24_2b))
        return pairs

    posterior_rows: list[dict[str, Any]] = []
    sensitivity_rows: list[dict[str, Any]] = []

    configs = [
        ("ios_jamo_kd", "ios_keydown", False, True, "official_indep_n15"),
        ("moakey", "non_ios_comp", False, True, "official_indep_n0_prior_only"),
        ("moakey", "non_ios_comp", True, True, "audit_incl_self_n1"),
        ("2beolsik", "non_ios_comp", False, True, "official_indep_latent_mix"),
        ("2beolsik", "non_ios_comp", False, False, "determ_unknown_as_2beolsik_ablation"),
        ("2beolsik", "non_ios_comp", True, True, "audit_incl_self"),
        ("cheonjiin", "non_ios_comp", False, True, "official_indep_latent_mix"),
        ("cheonjiin", "non_ios_comp", True, True, "audit_incl_self"),
    ]
    for stratum, metric_sys, incl_self, use_mix, tag in configs:
        obs = get_obs(stratum, incl_self, use_mix)
        eff_n = round(sum(w for _, _, w in obs), 2)
        fit = _fit_offset_nb_grid(obs, LAYOUT_OFFSETS[stratum], "Moon2025_Aalto_Informative")
        q4 = _predictive_quantiles_bp(fit, 4)
        q15 = _predictive_quantiles_bp(fit, 15)
        q40 = _predictive_quantiles_bp(fit, 40)
        sln15 = _shifted_lognormal_quantiles_bp(obs, LAYOUT_OFFSETS[stratum], 15)
        posterior_rows.append(
            {
                "stratum": stratum,
                "metric_system": metric_sys,
                "analysis_mode": tag,
                "include_self_exp": incl_self,
                "use_unknown_mixture": use_mix,
                "raw_row_count": len(obs),
                "effective_n": eff_n,
                "mechanical_offset_bp": round(LAYOUT_OFFSETS[stratum] * 100.0, 1),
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
                "shifted_ln_L15_q05_bp": sln15["pred_q05_bp"],
            }
        )

    for stratum in ("ios_jamo_kd", "moakey", "2beolsik", "cheonjiin"):
        obs = get_obs(stratum, False, True)
        for p_name in ("Weak_Flat", "Moon2025_Aalto_Informative", "Heavy_Lower_Tail_Skeptical"):
            fit = _fit_offset_nb_grid(obs, LAYOUT_OFFSETS[stratum], p_name)
            q4 = _predictive_quantiles_bp(fit, 4)
            q15 = _predictive_quantiles_bp(fit, 15)
            sensitivity_rows.append(
                {
                    "stratum": stratum,
                    "prior_name": p_name,
                    "effective_n": round(sum(w for _, _, w in obs), 2),
                    "mechanical_offset_bp": round(LAYOUT_OFFSETS[stratum] * 100.0, 1),
                    "post_excess_lambda_mean": fit["post_lambda_mean"],
                    "post_excess_lambda_sd": fit["post_lambda_sd"],
                    "nb_L4_q05_bp": q4["pred_q05_bp"],
                    "nb_L15_q01_bp": q15["pred_q01_bp"],
                    "nb_L15_q05_bp": q15["pred_q05_bp"],
                    "nb_L15_q95_bp": q15["pred_q95_bp"],
                }
            )

    # Counterfactual comparisons for Guardrails (a)-(e)
    # (a) CF_SS3a: naive pooled cu/L Gaussian across all n=25
    all_raw_cu_bp = [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS]
    m_all, s_all = _mean_sd(all_raw_cu_bp)

    # (b) CF_SS3b: raw un-offset hierarchical partial pooling across 3 non-iOS layouts (audit sample including R01 moakey n=1)
    grp_raw = {
        "moakey": [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["effective_layout"] == "moakey"],
        "2beolsik": [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["effective_layout"] == "2beolsik"],
        "cheonjiin": [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["effective_layout"] == "cheonjiin"],
    }
    mu_0 = sum(sum(v) / len(v) for v in grp_raw.values()) / len(grp_raw)
    # Classic empirical Bayes James-Stein / normal-normal shrinkage: within SD s_w ~ 140 bp, between tau ~ 110 bp
    tau2 = 110.0 ** 2
    sig2 = 140.0 ** 2
    n_moa = len(grp_raw["moakey"])
    y_moa = grp_raw["moakey"][0]
    w_shrink = (n_moa / sig2) / (n_moa / sig2 + 1.0 / tau2)
    moa_raw_pooled_mean = w_shrink * y_moa + (1.0 - w_shrink) * mu_0
    moa_raw_pooled_q05 = moa_raw_pooled_mean - 1.6449 * math.sqrt(sig2 + (1.0 / (n_moa / sig2 + 1.0 / tau2)))
    moa_offset_row = next(r for r in posterior_rows if r["stratum"] == "moakey" and r["analysis_mode"] == "audit_incl_self_n1")

    # (c) CF_SS3c: Homoscedastic normal ratio on Android indep (n=4) vs Offset NB
    andr_indep_bp = [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["os"] == "android" and r["is_self"] == 0]
    m_ai, s_ai = _mean_sd(andr_indep_bp)

    # (d) Pseudoreplication: Android n_all=7 vs n_indep=4
    andr_all_bp = [100.0 * r["cu"] / r["L"] for r in LOCKED_N25_RECORDS if r["os"] == "android"]
    m_aa, s_aa = _mean_sd(andr_all_bp)

    cf_rows = [
        {
            "counterfactual_id": "CF_SS3a_naive_pooled_ios_plus_nonios_gaussian",
            "guardrail": "(a) Structural-Zero Separation",
            "metric_target": "All n=25 raw comp_bp",
            "baseline_or_offset_val": round(next(r["nb_L15_q05_bp"] for r in posterior_rows if r["stratum"] == "ios_jamo_kd"), 1),
            "cf_flawed_val": round(m_all - 2.3263 * s_all, 1),
            "distortion_delta": round((m_all - 2.3263 * s_all), 1),
            "verdict": "REJECTED_NEGATIVE_SUPPORT_NONPHYSICAL",
            "evidence_note": f"Pooled raw comp_bp mean={m_all:.1f}, sd={s_all:.1f} -> Q01={m_all - 2.3263*s_all:.1f}bp (<0!); iOS kd sep preserves positive L15 Q05={next(r['nb_L15_q05_bp'] for r in posterior_rows if r['stratum'] == 'ios_jamo_kd'):.1f}bp",
        },
        {
            "counterfactual_id": "CF_SS3b_raw_partial_pooling_moakey_upward_shrinkage",
            "guardrail": "(b) Mechanical Offset m_layout",
            "metric_target": "MoaKey R01 (114.3bp) posterior mean vs Q05",
            "baseline_or_offset_val": moa_offset_row["nb_L15_q05_bp"],
            "cf_flawed_val": round(moa_raw_pooled_mean, 1),
            "distortion_delta": round(moa_raw_pooled_mean - y_moa, 1),
            "verdict": "REJECTED_UPWARD_SHRINKAGE_CAUSES_MOAKEY_FP",
            "evidence_note": f"Raw pooling pulls MoaKey 114.3bp -> {moa_raw_pooled_mean:.1f}bp (+{moa_raw_pooled_mean - y_moa:.1f}bp; raw Q05={moa_raw_pooled_q05:.1f}); offset NB preserves L15 Q05={moa_offset_row['nb_L15_q05_bp']}bp",
        },
        {
            "counterfactual_id": "CF_SS3c_homoscedastic_normal_short_L4_android",
            "guardrail": "(c) log(L_i) Exposure Count Model",
            "metric_target": "Android indep n=4 Q05 at L=4 vs L=40",
            "baseline_or_offset_val": next(r["nb_L4_q05_bp"] for r in posterior_rows if r["stratum"] == "cheonjiin" and r["include_self_exp"] is False),
            "cf_flawed_val": round(m_ai - 1.6449 * s_ai * math.sqrt(1.0 + 1.0 / len(andr_indep_bp)), 1),
            "distortion_delta": round((m_ai - 1.6449 * s_ai * math.sqrt(1.25)) - next(r["nb_L4_q05_bp"] for r in posterior_rows if r["stratum"] == "cheonjiin" and r["include_self_exp"] is False), 1),
            "verdict": "REJECTED_IGNORES_1_OVER_L_AND_ASYMMETRY",
            "evidence_note": f"Android indep mean={m_ai:.1f}, sd={s_ai:.1f} ignores L=4 vs L=40 exposure widening and over-compresses lower bound to {m_ai - 1.6449*s_ai*math.sqrt(1.25):.1f}bp",
        },
        {
            "counterfactual_id": "CF_SS3d_include_researcher_self_pseudoreplication",
            "guardrail": "(d) Pseudoreplication Exclusion",
            "metric_target": "Android mean_bp n_all=7 vs n_indep=4",
            "baseline_or_offset_val": round(m_ai, 1),
            "cf_flawed_val": round(m_aa, 1),
            "distortion_delta": round(m_aa - m_ai, 1),
            "verdict": "EXCLUDED_FROM_OFFICIAL_LIKELIHOOD_N22",
            "evidence_note": f"3 self-exp rows (114.3, 265.4, 330.8) drag Android mean {m_ai:.1f}->{m_aa:.1f}bp ({m_aa-m_ai:.1f}bp bias) and fake MoaKey/Android-QWERTY indep coverage",
        },
        {
            "counterfactual_id": "CF_SS3e_unknown_layout_deterministic_2beolsik",
            "guardrail": "(e) '잘 모름' Latent Mixture",
            "metric_target": "2beolsik post_lambda_mean & L15_Q95",
            "baseline_or_offset_val": next(r["post_excess_lambda_mean"] for r in posterior_rows if r["analysis_mode"] == "official_indep_latent_mix" and r["stratum"] == "2beolsik"),
            "cf_flawed_val": next(r["post_excess_lambda_mean"] for r in posterior_rows if r["analysis_mode"] == "determ_unknown_as_2beolsik_ablation"),
            "distortion_delta": round(next(r["post_excess_lambda_mean"] for r in posterior_rows if r["analysis_mode"] == "determ_unknown_as_2beolsik_ablation") - next(r["post_excess_lambda_mean"] for r in posterior_rows if r["analysis_mode"] == "official_indep_latent_mix" and r["stratum"] == "2beolsik"), 4),
            "verdict": "USE_LATENT_MIXTURE_FOR_UNKNOWN_LAYOUT",
            "evidence_note": f"P(천지인|R20_50s_508bp)={1.0 - p_r20_2b:.3f} vs P(천지인|R24_30s_350bp)={1.0 - p_r24_2b:.3f}; determ pi=1 contaminates 2beolsik excess rate",
        },
    ]

    return posterior_rows, cf_rows, sensitivity_rows


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run_ss_r3() -> dict[str, Any]:
    posterior_rows, cf_rows, sensitivity_rows = build_posterior_strata_and_counterfactuals()
    mix_rows = compute_unknown_layout_mixture_posteriors()
    _write_csv(OUT_POSTERIOR_CSV, posterior_rows)
    _write_csv(OUT_CF_MODELS_CSV, cf_rows)
    _write_csv(OUT_SENS_CSV, sensitivity_rows)
    return {
        "posterior_rows": posterior_rows,
        "counterfactual_rows": cf_rows,
        "sensitivity_rows": sensitivity_rows,
        "mixture_rows": mix_rows,
    }


if __name__ == "__main__":
    res = run_ss_r3()
    print("=== SS-R3 LOCKED n=25 (n_indep=22) POSTERIOR STRATA ===")
    for r in res["posterior_rows"]:
        print(
            f"{r['stratum']:11s} | {r['analysis_mode']:34s} | neff={r['effective_n']:5.2f} | "
            f"lam={r['post_excess_lambda_mean']:.3f}+-{r['post_excess_lambda_sd']:.3f} | "
            f"L4_Q05={r['nb_L4_q05_bp']:5.1f} L15=[{r['nb_L15_q05_bp']:5.1f}, {r['nb_L15_q95_bp']:5.1f}]"
        )
    print("\n=== SS-R3 UNKNOWN LAYOUT MIXTURE POSTERIORS ===")
    for m in res["mixture_rows"]:
        print(m)
    print("\n=== SS-R3 COUNTERFACTUALS (a)-(e) ===")
    for c in res["counterfactual_rows"]:
        print(f"{c['counterfactual_id']}: {c['verdict']} | delta={c['distortion_delta']} | {c['evidence_note']}")
