"""Aalto Web-Typing (Typing37K / ITE) suggestion-bar lower-tail stress & SG2.1 counterfactuals (SS-R2, stdlib only).

Uses published and notebook-verified aggregate statistics from:
- Leino, Laine, Kurimo, & Oulasvirta (2024), Zenodo doi:10.5281/zenodo.12528163
  (github.com/aalto-speech/ite-typing-dataset notebooks/typing_data_results.ipynb)
- Palin, Feit, Kim, Kristensson, & Oulasvirta (2019), MobileHCI doi:10.1145/3338286.3340120

Quantifies how Suggestion-Bar (prediction) usage shifts mobile browser keydown density (kd_bp)
downward on short Korean answers (4 <= L <= 10) vs longer answers (L >= 15), alongside the 12/17 locked-snapshot
n=25 (current baseline: 12/18 n=26) real lower-tail anchors and Track C-2 CUA keydown-spoofing bounds.

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
import random
import sys
from typing import Any

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from paradata import score_paradata_v21_candidate_row  # noqa: E402

OUT_PRIORS_CSV = DETECTOR_DIR / "aalto_ite_empirical_priors.csv"
OUT_TAIL_CSV = DETECTOR_DIR / "suggestion_bar_kspc_tail_grid.csv"
OUT_CF_CSV = DETECTOR_DIR / "suggestion_bar_sg21_counterfactuals.csv"

SEED = 20261217
N_MC = 4000

# Exact notebook outputs verified in aalto-speech/ite-typing-dataset/notebooks/typing_data_results.ipynb
AALTO_ITE_PRIORS: list[dict[str, Any]] = [
    {"metric_id": "ite_sample_en_filtered", "subset": "mobile_native_en", "value": 24750.0, "std_or_note": "raw=46755", "source_ref": "Leino et al. (2024) Cell 6"},
    {"metric_id": "ite_sample_fi_filtered", "subset": "mobile_native_fi", "value": 8481.0, "std_or_note": "raw=8661", "source_ref": "Leino et al. (2024) Cell 6"},
    {"metric_id": "typing37k_mean_wpm", "subset": "english_web_volunteers_37370", "value": 36.2, "std_or_note": "uncorrected_err_pct=2.34; pred_wpm_corr_neg", "source_ref": "Palin et al. (2019) MobileHCI"},
    {"metric_id": "kspc_none_mean", "subset": "en_no_ite", "value": 1.1386, "std_or_note": "sd=0.1029", "source_ref": "Leino et al. (2024) Cell 103"},
    {"metric_id": "kspc_ac_only_mean", "subset": "en_autocorrect_only", "value": 1.1150, "std_or_note": "sd=0.0836", "source_ref": "Leino et al. (2024) Cell 103"},
    {"metric_id": "kspc_pred_only_mean", "subset": "en_suggestion_bar_only", "value": 1.0989, "std_or_note": "sd=0.1022", "source_ref": "Leino et al. (2024) Cell 103"},
    {"metric_id": "kspc_both_mean", "subset": "en_sb_plus_ac", "value": 1.0734, "std_or_note": "lowest_kspc_regime", "source_ref": "Leino et al. (2024) Cell 103"},
    {"metric_id": "corr_prediction_kspc_en_both", "subset": "en_both_users", "value": -0.5582, "std_or_note": "all_en=-0.4571 (Cell 29/33)", "source_ref": "Leino et al. (2024) Cell 33"},
    {"metric_id": "corr_age_prediction_en", "subset": "en_all_mobile", "value": 0.2049, "std_or_note": "fi=+0.1385 (Cell 30); older users rely more on SB", "source_ref": "Leino et al. (2024) Cell 29"},
    {"metric_id": "sb_user_share_iphone_en", "subset": "en_iphone_mobile", "value": 0.5644, "std_or_note": "median_ppw=0.0243; both_mean=0.0547", "source_ref": "Leino et al. (2024) Cells 51,69,73"},
    {"metric_id": "sb_user_share_android_en", "subset": "en_android_mobile", "value": 0.7582, "std_or_note": "median_ppw=0.0459; sd=0.0830; both_mean=0.1129", "source_ref": "Leino et al. (2024) Cells 50,69,73"},
    {"metric_id": "sb_word_saved_chars_iphone", "subset": "en_iphone_pred_words", "value": 3.1602, "std_or_note": "mean_word_len=6.9547 -> 45.44pct_saved", "source_ref": "Leino et al. (2024) Cells 90,112"},
    {"metric_id": "sb_word_saved_chars_android", "subset": "en_android_pred_words", "value": 2.7921, "std_or_note": "mean_word_len=6.9547 -> 40.15pct_saved", "source_ref": "Leino et al. (2024) Cells 90,112"},
]

# Real 12/17 locked-snapshot n=25 (current baseline: 12/18 n=26) lower-tail human anchors + Track C-2 spoofed CUA contrast
REAL_LOWER_ANCHORS = [
    {
        "anchor_id": "R24_android_30s_unknown_L2_kd7",
        "os": "android",
        "role": "real_indep_human_lower_anchor",
        "ua_ios_webkit": 0,
        "touch_session": 1,
        "hangul_cnt": 2,
        "ime_comp_bp": 350,
        "keydown_total": 7,
        "keydown_per_syl_bp": 350,
        "input_events": 7,
        "note": "30대 독립 안드로이드 단답 L=2, kd=7; hangul_cnt>=4 게이트로 자동 보호",
    },
    {
        "anchor_id": "R01_android_moakey_self_L7_kd9",
        "os": "android",
        "role": "real_self_human_lower_anchor",
        "ua_ios_webkit": 0,
        "touch_session": 1,
        "hangul_cnt": 7,
        "ime_comp_bp": 114,
        "keydown_total": 9,
        "keydown_per_syl_bp": 129,
        "input_events": 9,
        "note": "안드로이드 모아키(L=7, kd=9->129bp); ime_comp_bp=114>=50이라 0% 오탐",
    },
    {
        "anchor_id": "R19_ios_20s_2beolsik_L10_kd24",
        "os": "ios",
        "role": "real_indep_human_lower_anchor",
        "ua_ios_webkit": 1,
        "touch_session": 1,
        "hangul_cnt": 0 + 10,
        "ime_comp_bp": 0,
        "keydown_total": 24,
        "keydown_per_syl_bp": 240,
        "input_events": 42,
        "note": "iOS 20대 2벌식 무오타 하한 실측 240.0bp (250bp 상향 시 오탐!)",
    },
    {
        "anchor_id": "R09_ios_40s_unknown_L4_kd11",
        "os": "ios",
        "role": "real_indep_human_lower_anchor",
        "ua_ios_webkit": 1,
        "touch_session": 1,
        "hangul_cnt": 4,
        "ime_comp_bp": 0,
        "keydown_total": 11,
        "keydown_per_syl_bp": 275,
        "input_events": 20,
        "note": "iOS 40대 잘 모름 L=4 단답(kd=11, 275.0bp)",
    },
    {
        "anchor_id": "TC2_cua_spoofed_keydown_char",
        "os": "ios_spoof_cua",
        "role": "attack_trackc2_spoof",
        "ua_ios_webkit": 1,
        "touch_session": 1,
        "hangul_cnt": 15,
        "ime_comp_bp": 0,
        "keydown_total": 19,
        "keydown_per_syl_bp": 128,
        "input_events": 30,
        "note": "Track C-2 1키/음절 스푸핑 공격 평균(128.0bp); 100bp로 완화 시 우회 허용!",
    },
]

REGIMES = [
    {"regime": "R0_no_sb", "sb_prob_word": 0.0, "savings_share": 0.0, "desc": "추천단어 바 미사용 (직접 자모 타건 기준선)"},
    {"regime": "R1_aalto_ios_typical", "sb_prob_word": 0.055, "savings_share": 0.454, "desc": "Aalto ITE iOS 사용자 평균 (PPW=0.055, 어절 45.4% 절감)"},
    {"regime": "R2_aalto_android_upper", "sb_prob_word": 0.140, "savings_share": 0.402, "desc": "Aalto Android 활성군 (PPW=0.140, 어절 40.2% 절감)"},
    {"regime": "R3_heavy_sb_prefix_tap", "sb_prob_word": 0.450, "savings_share": 0.550, "desc": "한국어 단문 고빈도 SB 탭 스트레스 (앞 1~2자모 후 어절 칩 탭)"},
]

SYLLABLE_LENGTHS = (2, 4, 6, 8, 10, 15, 25, 40)


def _quantile(sorted_vals: list[float], q: float) -> float:
    if not sorted_vals:
        return 0.0
    pos = q * (len(sorted_vals) - 1)
    lo = int(math.floor(pos))
    hi = min(len(sorted_vals) - 1, lo + 1)
    frac = pos - lo
    return sorted_vals[lo] * (1.0 - frac) + sorted_vals[hi] * frac


def _score_ios_kd(hangul_cnt: int, kd_bp: float, kd_total: int, input_events: int, ios_floor_bp: int) -> int:
    row = {
        "variant": "D",
        "check_status": "pass",
        "consistency": "ok",
        "used_switch": 0,
        "touch_session": 1,
        "kbd_session": 0,
        "voice_dictation": 0,
        "ua_ios_webkit": 1,
        "elapsed_ms": 22000,
        "min_screen_ms": 2100,
        "cv_screen_ms": 0.25,
        "pointer_moves": 0,
        "trusted_clicks": 5,
        "zero_coord_clicks": 0,
        "webdriver": 0,
        "ua_headless": 0,
        "device_mismatch": 0,
        "hover_ms_med": 0,
        "mean_centroid_px": 8.5,
        "hangul_cnt": hangul_cnt,
        "ime_comp_bp": 0,
        "keydown_total": kd_total,
        "keydown_per_syl_bp": int(round(kd_bp)),
        "input_events": input_events,
        "bulk_no_kd_fields": 0,
        "paste_count": 0,
        "response": "[]",
    }
    return int(score_paradata_v21_candidate_row(row, ime_comp_floor_bp=50, ios_keydown_floor_bp=ios_floor_bp)["sig_sg21_all"])


def simulate_suggestion_bar_grid(*, ios_floor_bp: int = 180, n_mc: int = N_MC, seed: int = SEED) -> list[dict[str, Any]]:
    """Simulate iOS Korean WebKit kd_bp lower tail under Aalto ITE & heavy Suggestion Bar regimes."""
    rng = random.Random(seed)
    rows: list[dict[str, Any]] = []

    # Calibration anchored to real n=15 iOS (12/17 snapshot, unchanged at 12/18) min-to-median human jamo density:
    # Base log-normal strokes/syllable median ~3.45, SD(log)=0.20 (1st pct ~2.17 = 217 bp) before SB taps.
    base_mu = math.log(3.45)
    base_sigma = 0.20

    for reg in REGIMES:
        p_sb = reg["sb_prob_word"]
        save = reg["savings_share"]
        for L in SYLLABLE_LENGTHS:
            # Korean eojeols average ~2.5 syllables per word (L=2 -> 1 word, L=6 -> ~2 words, L=15 -> ~6 words)
            n_words = max(1, int(round(L / 2.5)))
            syl_per_word = L / n_words
            kd_bps: list[float] = []
            flags_180 = 0
            flags_250 = 0
            flags_100 = 0
            for _ in range(n_mc):
                total_kd = 0.0
                for _w in range(n_words):
                    base_per_syl = max(2.20, rng.lognormvariate(base_mu, base_sigma))
                    if rng.random() < p_sb:
                        # Suggestion-Bar tap skips remaining jamos of multi-syllable word
                        word_kd = syl_per_word * base_per_syl * (1.0 - save)
                    else:
                        word_kd = syl_per_word * base_per_syl
                    total_kd += word_kd
                kd_int = max(1, int(round(total_kd)))
                kd_bp = (kd_int / L) * 100.0
                kd_bps.append(kd_bp)
                if L >= 4:
                    if kd_bp < ios_floor_bp:
                        flags_180 += 1
                    if kd_bp < 250:
                        flags_250 += 1
                    if kd_bp < 100:
                        flags_100 += 1
            kd_bps.sort()
            rows.append(
                {
                    "regime": reg["regime"],
                    "sb_prob_word": p_sb,
                    "savings_share": save,
                    "hangul_syllables": L,
                    "n_words_est": n_words,
                    "kd_bp_q01": round(_quantile(kd_bps, 0.01), 1),
                    "kd_bp_q05": round(_quantile(kd_bps, 0.05), 1),
                    "kd_bp_q10": round(_quantile(kd_bps, 0.10), 1),
                    "kd_bp_median": round(_quantile(kd_bps, 0.50), 1),
                    "sg21_ios_fpr_180bp_pct": round(100.0 * flags_180 / n_mc, 2),
                    "cf_ss2a_250bp_fpr_pct": round(100.0 * flags_250 / n_mc, 2),
                    "cf_ss2b_100bp_fpr_pct": round(100.0 * flags_100 / n_mc, 2),
                }
            )
    return rows


def build_counterfactual_summary(tail_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Audit CF_SS2a (250bp), CF_SS2b (100bp), and CF_SS2c (180bp baseline) across anchors & SB stress."""
    by_key = {(r["regime"], r["hangul_syllables"]): r for r in tail_rows}
    configs = [
        ("CF_SS2c_SG21_baseline_180bp", 180, "RETAIN_AS_NON_DESTRUCTIVE_CANDIDATE"),
        ("CF_SS2a_tighten_250bp", 250, "REJECTED_BREAKS_REAL_IOS_MIN_AND_AALTO_SB"),
        ("CF_SS2b_relax_100bp", 100, "REJECTED_LOSES_100PCT_CUA_KEYDOWN_SPOOF_CATCH"),
    ]
    out: list[dict[str, Any]] = []
    for cf_id, floor_bp, verdict in configs:
        # Score real human anchors with exact scorer (Android rows keep actual ime_comp_bp, iOS rows vary floor)
        human_fp = 0
        for a in REAL_LOWER_ANCHORS:
            if a["role"] == "attack_trackc2_spoof":
                continue
            row = {
                "variant": "D",
                "check_status": "pass",
                "consistency": "ok",
                "used_switch": 0,
                "touch_session": a["touch_session"],
                "kbd_session": 0,
                "voice_dictation": 0,
                "ua_ios_webkit": a["ua_ios_webkit"],
                "elapsed_ms": 22000,
                "min_screen_ms": 2100,
                "cv_screen_ms": 0.25,
                "pointer_moves": 0,
                "trusted_clicks": 5,
                "zero_coord_clicks": 0,
                "webdriver": 0,
                "ua_headless": 0,
                "device_mismatch": 0,
                "hover_ms_med": 0,
                "mean_centroid_px": 8.5,
                "hangul_cnt": a["hangul_cnt"],
                "ime_comp_bp": a["ime_comp_bp"],
                "keydown_total": a["keydown_total"],
                "keydown_per_syl_bp": a["keydown_per_syl_bp"],
                "input_events": a["input_events"],
                "bulk_no_kd_fields": 0,
                "paste_count": 0,
                "response": "[]",
            }
            human_fp += int(score_paradata_v21_candidate_row(row, ime_comp_floor_bp=50, ios_keydown_floor_bp=floor_bp)["sig_sg21_all"])
        # Note: R19 (240bp) is 1/15 real iOS -> 6.67% real iOS FPR when threshold >= 241
        cua_spoof_catch = _score_ios_kd(15, 128.0, 19, 30, floor_bp) * 100.0
        col = "sg21_ios_fpr_180bp_pct" if floor_bp == 180 else ("cf_ss2a_250bp_fpr_pct" if floor_bp == 250 else "cf_ss2b_100bp_fpr_pct")
        out.append(
            {
                "counterfactual_id": cf_id,
                "ios_keydown_floor_bp": floor_bp,
                "real_anchors_4_fp_cnt": human_fp,
                "real_ios_15_fpr_pct": round(100.0 * (1 if floor_bp > 240 else 0) / 15.0, 2),
                "aalto_ios_typical_L4_fpr_pct": by_key[("R1_aalto_ios_typical", 4)][col],
                "aalto_ios_typical_L10_fpr_pct": by_key[("R1_aalto_ios_typical", 10)][col],
                "aalto_ios_typical_L15_fpr_pct": by_key[("R1_aalto_ios_typical", 15)][col],
                "heavy_sb_L6_fpr_pct": by_key[("R3_heavy_sb_prefix_tap", 6)][col],
                "heavy_sb_L10_fpr_pct": by_key[("R3_heavy_sb_prefix_tap", 10)][col],
                "heavy_sb_L15_fpr_pct": by_key[("R3_heavy_sb_prefix_tap", 15)][col],
                "trackc2_cua_spoof_128bp_catch_pct": cua_spoof_catch,
                "decision": verdict,
            }
        )
    return out


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def run_ss_r2() -> dict[str, list[dict[str, Any]]]:
    tail_rows = simulate_suggestion_bar_grid()
    cf_rows = build_counterfactual_summary(tail_rows)
    _write_csv(OUT_PRIORS_CSV, AALTO_ITE_PRIORS)
    _write_csv(OUT_TAIL_CSV, tail_rows)
    _write_csv(OUT_CF_CSV, cf_rows)
    return {"priors": AALTO_ITE_PRIORS, "tail": tail_rows, "counterfactuals": cf_rows}


if __name__ == "__main__":
    res = run_ss_r2()
    print("=== SS-R2 AALTO SUGGESTION-BAR LOWER-TAIL SUMMARY ===")
    for r in res["tail"]:
        if r["hangul_syllables"] in (4, 6, 10, 15, 40) and r["regime"] in ("R0_no_sb", "R1_aalto_ios_typical", "R2_aalto_android_upper", "R3_heavy_sb_prefix_tap"):
            print(
                f"{r['regime']:23s} L={r['hangul_syllables']:2d} | "
                f"Q01={r['kd_bp_q01']:5.1f} Q05={r['kd_bp_q05']:5.1f} Med={r['kd_bp_median']:5.1f} bp | "
                f"FPR@180={r['sg21_ios_fpr_180bp_pct']:5.2f}% FPR@250={r['cf_ss2a_250bp_fpr_pct']:5.2f}%"
            )
    print("\n=== SS-R2 COUNTERFACTUALS ===")
    for c in res["counterfactuals"]:
        print(c)
