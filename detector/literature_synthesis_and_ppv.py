"""Literature-grounded Clopper-Pearson x Altman-Bland PPV bounds & 112-reference coverage matrix (LIT-R3..KBD-R1)."""

from __future__ import annotations

import csv
import math
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
DETECTOR_DIR = Path(__file__).resolve().parent
TOOLKIT_DIR = ROOT_DIR / "toolkit"
for p in (str(DETECTOR_DIR), str(TOOLKIT_DIR)):
    if p not in sys.path:
        sys.path.insert(0, p)

from paradata import score_paradata_v21_candidate_row, score_paradata_v2_row  # noqa: E402
from surveyguard_cli import decode_sg2_token, encode_sg2_token  # noqa: E402

OUT_PPV_CSV = DETECTOR_DIR / "clopper_pearson_ppv_bounds.csv"
OUT_STRATEGY_CSV = DETECTOR_DIR / "literature_strategy_coverage.csv"
OUT_REAL21_CSV = DETECTOR_DIR / "real21_cohort_sg21_audit.csv"
OUT_REAL25_CSV = DETECTOR_DIR / "real25_cohort_sg21_audit.csv"
OUT_REAL26_CSV = DETECTOR_DIR / "real26_cohort_sg21_audit.csv"
OUT_REAL30_CSV = DETECTOR_DIR / "real30_cohort_sg21_audit.csv"

SAMPLE_STRATA_N = (
    ("real_android_indep_n2", 2),
    ("real_pc_pilot_n3", 3),
    ("real_android_indep_1217_n4", 4),
    ("real_android_indep_1218_or_sim_n5", 5),
    ("real_android_indep_1218_no_r28_n6", 6),
    ("real_android_total_1217_or_indep_1218_evening_n7", 7),
    ("real_android_total_1218_n8", 8),
    ("real_android_total_1218_no_r28_n9", 9),
    ("real_android_total_1218_n10", 10),
    ("real_iphone_pilot_n13", 13),
    ("real_iphone_pilot_n15", 15),
    ("real_iphone_pilot_1218_n17", 17),
    ("real_human_1216_snapshot_n19", 19),
    ("real_human_1217am_snapshot_n21", 21),
    ("real_human_indep_1217_n22", 22),
    ("real_human_indep_1218_n23", 23),
    ("real_human_cumulative_1217_n25", 25),
    ("real_human_cumulative_1218_n26", 26),
    ("real_human_indep_1218_n27", 27),
    ("real_human_cumulative_1218_no_r28_n29", 29),
    ("target_revision_gate_n30", 30),
    ("roadmap_milestone_n40", 40),
    ("wilks_95conf_5pct_fpr_n59", 59),
    ("stratum_5pct_cap_n60", 60),
    ("stratum_3pct_cap_n100", 100),
    ("stratum_1pct_cap_n300", 300),
)

DETECTOR_TIERS = (
    ("tier2_sub_text_content_only", 8.33),
    ("tier1_local_0.5b_content", 55.83),
    ("trackb_sg21_ensemble", 96.67),
    ("ideal_100pct_recall_upper", 100.0),
)

CONTAMINATION_RATES = (0.01, 0.05, 0.10, 0.20)


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def clopper_pearson_zero_fp_upper(n: int, alpha: float = 0.05) -> float:
    """Exact one-sided (1-alpha) upper Clopper-Pearson binomial bound when k=0 false positives occur."""
    if n <= 0:
        raise ValueError("Sample size n must be positive")
    return 1.0 - (alpha ** (1.0 / n))


def altman_bland_ppv(contamination: float, recall: float, fpr: float) -> tuple[float, float, float]:
    """Return (ppv, tp_per_1000, fp_per_1000) under Altman & Bland (1994) Bayes predictive value."""
    tp = contamination * recall
    fp = (1.0 - contamination) * fpr
    denom = tp + fp
    ppv = (tp / denom) if denom > 0 else 0.0
    return ppv, 1000.0 * tp, 1000.0 * fp


def min_zero_fp_n_for_target_ppv(
    contamination: float, recall: float, target_ppv: float, alpha: float = 0.05
) -> int:
    """Minimum human-stratum sample size n with 0 observed FPs needed so worst-case 95% CI achieves target PPV."""
    if not (0.0 < contamination < 1.0) or not (0.0 < recall <= 1.0) or not (0.0 < target_ppv < 1.0):
        raise ValueError("Rates must lie in (0, 1)")
    fpr_max = (contamination * recall * (1.0 - target_ppv)) / ((1.0 - contamination) * target_ppv)
    if fpr_max >= 1.0:
        return 1
    return max(1, math.ceil(math.log(alpha) / math.log(1.0 - fpr_max)))


def build_ppv_bounds_rows() -> list[dict]:
    rows: list[dict] = []
    for label, n in SAMPLE_STRATA_N:
        fpr_u = clopper_pearson_zero_fp_upper(n)
        for tier_name, recall_pct in DETECTOR_TIERS:
            rec = recall_pct / 100.0
            for contam in CONTAMINATION_RATES:
                ppv, tp1k, fp1k = altman_bland_ppv(contam, rec, fpr_u)
                n_min_50 = min_zero_fp_n_for_target_ppv(contam, rec, 0.50)
                n_min_80 = min_zero_fp_n_for_target_ppv(contam, rec, 0.80)
                rows.append(
                    {
                        "stratum_label": label,
                        "zero_fp_human_n": n,
                        "fpr_95_upper_pct": round(fpr_u * 100.0, 2),
                        "detector_tier": tier_name,
                        "detector_recall_pct": recall_pct,
                        "contamination_rate_pct": int(round(contam * 100)),
                        "expected_ai_per_1000": round(tp1k, 1),
                        "worst95_human_fp_per_1000": round(fp1k, 1),
                        "worst95_ppv_pct": round(ppv * 100.0, 2),
                        "n_min_zero_fp_for_ppv50": n_min_50,
                        "n_min_zero_fp_for_ppv80": n_min_80,
                        "auto_exclusion_justified": False,
                    }
                )
    return rows


STRATEGY_COVERAGE_ROWS = [
    {
        "family_id": "LIT-F01",
        "literature_source": "Pinzón et al. (2024) 31 strategies; Ruger et al. (2026) 11 filters",
        "mechanism": "Multi-filter cadence variance (CV<0.08), min dwell (<350ms), webdriver/UA contradiction, surge",
        "surveyguard_module": "detector/paradata.py + toolkit/pre-gate.html (SG1) + detect.py",
        "status": "implemented_verified",
        "key_evidence_ko": "fast_llm_edge(119)·slow_evasive(24) 100% 포착; stealth_bezier_m5(24)에서 1세대 CV/환경 0% 한계 실증(P2)",
    },
    {
        "family_id": "LIT-F02",
        "literature_source": "Condrey (2026); Roh, Kumar, & Ngo (2025, IJCB); Palin et al. (2019, Typing37K); Leino et al. (2024, Aalto ITE)",
        "mechanism": "Korean browser IME compositionupdate (SG2), iOS keydown floor >=180bp & bulk_no_kd (SG2.1-cand)",
        "surveyguard_module": "detector/paradata.py + toolkit/ime-harness.html + detector/small_sample_inference.py + detector/suggestion_bar_tail.py",
        "status": "implemented_verified",
        "key_evidence_ko": "12/18 밤 기준 누적 n=30(외부 독립 n_indep=27) 0/30 자연타건 오탐; SS-R2 Aalto 추천단어 바 단답(4<=L<=10) 하한 경계 SS-P1 격리; SS-R3R 음절구조 오토마타 M_i·cu/kd 보정·비절단 t-모형 & KBD-P1 무원문 자판 분류 기각; COH-R30b bulk_paste_max_keydown=2 기본 적용(비파괴 [검토])",
    },
    {
        "family_id": "LIT-F03",
        "literature_source": "Wang et al. (2023, PACM HCI); Greshake et al. (2023); WASP (2025); EIA (2024)",
        "mechanism": "Hidden aria-hidden DOM prompt (B1), bogus premise (B2), unchosen-option recall (B4a)",
        "surveyguard_module": "benchmark/trackb/ + mock-survey/tb{1,2,4}_* + toolkit/studio.html",
        "status": "implemented_verified",
        "key_evidence_ko": "무코드(Tier A 58/72건) B1 이스케이프 노출 금지(TB-P3) → B2+섹션분리 B4a만 사용; 순수비전·은폐 vs 직교 결합 80~100% 구출",
    },
    {
        "family_id": "LIT-F04",
        "literature_source": "Bisbee et al. (2024); Santurkar et al. (2023); Padmakumar & He (2024); Kirk et al. (2023)",
        "mechanism": "Short open-text NFD+ZeroWidth->NFC cohort 3-gram homogeneity (Z3/Track D) + gated BG9 profile collapse",
        "surveyguard_module": "detector/homogeneity.py + detector/closed_ended_psychometrics.py + studio.html",
        "status": "exploratory_diagnostic_only",
        "key_evidence_ko": "단문 3-gram Claude k=5 80% 상전이; 비성과 9문항 BG9 붕괴 tier2 97.50%(vs 8.33%), 단 근접 유출 1.67%로 [탐색] 열 격리",
    },
    {
        "family_id": "LIT-F05",
        "literature_source": "Falk, Huang, & Ilagan (2024); Meade & Craig (2012); Curran (2016); Dominguez-Olmedo (2024); 장재윤·이태헌 (2026)",
        "mechanism": "Row-level IRV(Curran), option-1 index bias, reverse-pair symmetry B4b, short Likert profile matching",
        "surveyguard_module": "detector/closed_ended_psychometrics.py (CF_LIT1~CF_LIT3) + .research/pitfalls.md",
        "status": "intentionally_excluded_zero_pii_or_bias",
        "key_evidence_ko": "행 IRV/1번 편향 50~65% 오탐(LIT-P1), 저엔트로피 리커트 100% 충돌(LIT-P2), B4b 80% 오탐 → 자동 플래그 영구 기각",
    },
    {
        "family_id": "LIT-F06",
        "literature_source": "Liang et al. (2023); Weber-Wulff et al. (2023); Krishna et al. (2023); Sadasivan et al. (2023); Kirchenbauer et al. (2023)",
        "mechanism": "AI-prose perplexity/stylometry scoring & LLM output watermarks",
        "surveyguard_module": "docs/literature-insights-synthesis-ko.md + guides/student-researcher-guide-ko.md",
        "status": "intentionally_excluded_zero_pii_or_bias",
        "key_evidence_ko": "비원어민·성실 응답자 편향 및 패러프레이징(ct_paraphrase_evasive Jaccard 0.0883) 회피 한계로 텍스트 문체 탐지 배제",
    },
    {
        "family_id": "LIT-F07",
        "literature_source": "Vastel et al. (2018); 개인정보 보호법 제21445호 (2026); Teitcher et al. (2015)",
        "mechanism": "IP address / GeoIP / canvas hardware fingerprinting & raw text/UA storage",
        "surveyguard_module": "benchmark/test_privacy.py + toolkit/ime-harness.html",
        "status": "intentionally_excluded_zero_pii_or_bias",
        "key_evidence_ko": "Zero-PII 가드레일: 개인정보·IP·raw UA·서술 원문 0바이트 저장(only coarse env/webdriver & hashed trigrams)",
    },
    {
        "family_id": "LIT-F08",
        "literature_source": "Affonso (2026, JCR); Shahgir et al. (2024, IllusionVQA); Rahmanzadehgervi et al. (2024); Oppenheimer (2009)",
        "mechanism": "Modified canvas optical illusions (E1~E4) & standard attention/bogus-choice traps",
        "surveyguard_module": "benchmark/defense/ + benchmark/browser/",
        "status": "intentionally_excluded_zero_pii_or_bias",
        "key_evidence_ko": "Affonso(2026) 착시 >=94% 실패 대비 2026 후반 비전 3사 E1~E4 99.16%(118/119) 돌파 → DOM-Blind 분리 보조용으로만 격하",
    },
    {
        "family_id": "LIT-F09",
        "literature_source": "Zhou & Fishbach (2016); DeSimone & Harms (2018); Greszki et al. (2015); Yan & Tourangeau (2008); Clopper-Pearson (1934); Wilks (1941); Tibshirani et al. (2019); Altman & Bland (1994)",
        "mechanism": "Non-destructive 3-tier review sensitivity comparison, covariate-shift weighting audit & Wilks Beta(1,n) tolerance wall",
        "surveyguard_module": "detector/literature_synthesis_and_ppv.py + detector/conformal_and_r4_planner.py + toolkit/surveyguard_cli.py + studio.html",
        "status": "implemented_verified",
        "key_evidence_ko": "12/18 밤 기준 누적 n=30(상한 9.50%, 독립 n_indep=27 10.50%, 안드로이드 독립 n=7 34.82%, iOS n=17 16.16%) · 12/17 스냅샷 n_indep=22 공변량 이동 13/20 공백셀(51.28%)·Kish N_eff=6.98/6.72, NIKL 2021 모바일 자판 가중 n_indep>=1 90.73%(n=26) 대 n>=19/59 0.00%, 3단계 A/B 민감도 보고 영구 고정",
    },
    {
        "family_id": "LIT-F10",
        "literature_source": "W3C WCAG 2.2 (2024); W3C CAPTCHA Note (2021); Pozzar et al. (2020); Chandler et al. (2014)",
        "mechanism": "Accessible #switch isolation (na_switch_audit), trustedKbdClicks separation, login/1-person-1-vote/post-close lottery",
        "surveyguard_module": "auditor/audit.py + detector/paradata.py + field-study/",
        "status": "organizational_entrance_control",
        "key_evidence_ko": "키보드·스크린리더 오탐 100%->0%(TB-R2); 공공 72건 비인증 75.0%·지자체 271문항 10%유입 24.72% 역전에 입구통제 최우선 권고",
    },
    {
        "family_id": "LIT-D01",
        "literature_source": "Korean Input Pilot (2026-12-18 evening n=30 / n_indep=27); NIKL 2019 & 2021; Moon et al. (2025, doi:10.2196/80094); Typing37K; Aalto ITE (Leino 2024); Roh (2025); AI Hub 71560 (excluded); KR open datasets (10)",
        "mechanism": "External & public dataset applicability roles, observation-layer separation, and censoring boundaries",
        "surveyguard_module": "detector/external_typing_taxonomy.py + auditor/open_datasets_10_applicability.csv + detector/real30_cohort_sg21_audit.csv",
        "status": "dataset_reference_boundary",
        "key_evidence_ko": "141선 서지 기준 6계층 분리 + 국립국어원 2021(N=3,514, 모바일 63.52% 쿼티) 층 가중; Moon(2025)·Aalto(ITE/37K)는 비정규성·추천단어 하한 약한 사전분포 참고 전용, AI Hub 71560은 백스페이스 하한 절단(1.54x–3.09x)·Zero-PII 충돌로 배제; 공공 10종 행단위 0/10",
    },
]


# Exact published strata across docs/cohort-early-findings-ko.md (12/16 n=19 + 12/17 2 independent Android -> cumulative n=21)
# Kept separate from benchmark/trackc2/trackc2_real19_audit.csv (historical 12/16 Track C-2 baseline).
REAL21_COHORT_RECORDS = [
    {"stratum": "ios_iphone_min_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 13, "sample_type": "real_peer_min", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 240, "hangul_cnt": 15, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_iphone_max_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 13, "sample_type": "real_peer_max", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 700, "hangul_cnt": 15, "input_events": 75, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "pc_2beolsik_min_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 3, "sample_type": "real_peer_min", "ua_ios_webkit": 0, "touch_session": 0, "ime_comp_bp": 300, "keydown_per_syl_bp": 300, "hangul_cnt": 15, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_cheonjiin_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 331, "keydown_per_syl_bp": 331, "hangul_cnt": 16, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_qwerty_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 265, "keydown_per_syl_bp": 265, "hangul_cnt": 17, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_moakey_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 114, "keydown_per_syl_bp": 150, "hangul_cnt": 14, "input_events": 18, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_50s_unknown_indep", "date": "2026-12-17", "age_band": "50s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 508, "keydown_total": 62, "keydown_per_syl_bp": 517, "hangul_cnt": 12, "input_events": 62, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_60plus_cheonjiin_indep", "date": "2026-12-17", "age_band": "60plus", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 756, "keydown_total": 75, "keydown_per_syl_bp": 750, "hangul_cnt": 10, "input_events": 75, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q2_paste_event_20_of_21", "date": "2026-12-17", "age_band": "20s-60plus", "task": "Q2_paste", "n_represented": 20, "sample_type": "real_peer_and_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 10, "input_events": 1, "bulk_no_kd_fields": 0, "paste_count": 1},
    {"stratum": "q2_clipboard_panel_1_of_21", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q2_paste", "n_represented": 1, "sample_type": "real_peer_q2", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 10, "input_events": 1, "bulk_no_kd_fields": 1, "paste_count": 0},
    {"stratum": "editing_overflow_clamp_probe", "date": "2026-12-17", "age_band": "synthetic_clamp", "task": "Q1_clamp_stress", "n_represented": 0, "sample_type": "synthetic_boundary_check", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 1250, "keydown_total": 125, "keydown_per_syl_bp": 1250, "hangul_cnt": 10, "input_events": 125, "bulk_no_kd_fields": 0, "paste_count": 0},
]


# Cumulative n=25 strata across docs/cohort-early-findings-ko.md
# (12/16 n=19 + 12/17 AM Android indep +2 -> n=21 + 12/17 PM Android/iOS indep +4 -> cumulative n=25)
REAL25_COHORT_RECORDS = [
    {"stratum": "ios_iphone_1216_min_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 13, "sample_type": "real_peer_min", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 240, "hangul_cnt": 15, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_iphone_max_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 13, "sample_type": "real_peer_max", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 700, "hangul_cnt": 15, "input_events": 75, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_30s_unknown_1217_row7", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 81, "keydown_per_syl_bp": 540, "hangul_cnt": 15, "input_events": 124, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_30s_unknown_1217_row9", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 59, "keydown_per_syl_bp": 421, "hangul_cnt": 14, "input_events": 95, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "pc_2beolsik_min_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 3, "sample_type": "real_peer_min", "ua_ios_webkit": 0, "touch_session": 0, "ime_comp_bp": 300, "keydown_per_syl_bp": 300, "hangul_cnt": 15, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_cheonjiin_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 331, "keydown_per_syl_bp": 331, "hangul_cnt": 16, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_qwerty_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 265, "keydown_per_syl_bp": 265, "hangul_cnt": 17, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_moakey_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 114, "keydown_per_syl_bp": 150, "hangul_cnt": 14, "input_events": 18, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_50s_unknown_indep", "date": "2026-12-17", "age_band": "50s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 508, "keydown_total": 62, "keydown_per_syl_bp": 517, "hangul_cnt": 12, "input_events": 62, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_60plus_cheonjiin_indep", "date": "2026-12-17", "age_band": "60plus", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 756, "keydown_total": 75, "keydown_per_syl_bp": 750, "hangul_cnt": 10, "input_events": 75, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_cheonjiin_indep_row6", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 406, "keydown_total": 78, "keydown_per_syl_bp": 459, "hangul_cnt": 17, "input_events": 72, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_unknown_short2syl_indep_row8", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 350, "keydown_total": 7, "keydown_per_syl_bp": 350, "hangul_cnt": 2, "input_events": 7, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q2_paste_event_22_of_25", "date": "2026-12-17", "age_band": "20s-60plus", "task": "Q2_paste", "n_represented": 22, "sample_type": "real_peer_and_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 18, "input_events": 1, "bulk_no_kd_fields": 0, "paste_count": 1},
    {"stratum": "q2_clipboard_panel_kd0_1_of_25", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q2_paste", "n_represented": 1, "sample_type": "real_peer_q2", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 10, "input_events": 1, "bulk_no_kd_fields": 1, "paste_count": 0},
    {"stratum": "q2_android_clipboard_panel_kd1_2_of_25", "date": "2026-12-17", "age_band": "30s", "task": "Q2_paste", "n_represented": 2, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 1, "keydown_per_syl_bp": 6, "hangul_cnt": 18, "input_events": 1, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_cheonjiin_edit_tail_row6", "date": "2026-12-17", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 643, "keydown_total": 344, "keydown_per_syl_bp": 702, "hangul_cnt": 49, "input_events": 344, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_unknown_edit_tail_row8", "date": "2026-12-17", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 750, "keydown_total": 50, "keydown_per_syl_bp": 833, "hangul_cnt": 6, "input_events": 50, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_ios_30s_voice_stream_indep_row7", "date": "2026-12-17", "age_band": "30s", "task": "Q3_voice_ios", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 8, "keydown_per_syl_bp": 22, "hangul_cnt": 36, "input_events": 34, "bulk_no_kd_fields": 0, "paste_count": 0, "chunk_dictation_candidates": 1},
    {"stratum": "q3_ios_30s_voice_stream_indep_row9", "date": "2026-12-17", "age_band": "30s", "task": "Q3_voice_ios", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 9, "input_events": 12, "bulk_no_kd_fields": 0, "paste_count": 0, "chunk_dictation_candidates": 1},
    {"stratum": "r2_atk_t4c_multichunk_spoof_probe", "date": "2026-12-17", "age_band": "synthetic_cua_spoof", "task": "CF_LIT5_spoof_check", "n_represented": 0, "sample_type": "synthetic_adversarial_check", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 15, "input_events": 5, "bulk_no_kd_fields": 0, "paste_count": 0, "chunk_dictation_candidates": 1},
    {"stratum": "editing_overflow_clamp_probe", "date": "2026-12-17", "age_band": "synthetic_clamp", "task": "Q1_clamp_stress", "n_represented": 0, "sample_type": "synthetic_boundary_check", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 1250, "keydown_total": 125, "keydown_per_syl_bp": 1250, "hangul_cnt": 10, "input_events": 125, "bulk_no_kd_fields": 0, "paste_count": 0},
]


# Cumulative n=26 strata across docs/cohort-early-findings-ko.md
# (12/16 n=19 + 12/17 indep +6 -> n=25 + 12/18 Android 30s 2beolsik QWERTY indep +1 -> cumulative n=26 / n_indep=23)
REAL26_COHORT_RECORDS = [
    {"stratum": "ios_iphone_1216_min_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 13, "sample_type": "real_peer_min", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 240, "hangul_cnt": 15, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_iphone_max_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 13, "sample_type": "real_peer_max", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 700, "hangul_cnt": 15, "input_events": 75, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_30s_unknown_1217_row7", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 81, "keydown_per_syl_bp": 540, "hangul_cnt": 15, "input_events": 124, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_30s_unknown_1217_row9", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 59, "keydown_per_syl_bp": 421, "hangul_cnt": 14, "input_events": 95, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "pc_2beolsik_min_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 3, "sample_type": "real_peer_min", "ua_ios_webkit": 0, "touch_session": 0, "ime_comp_bp": 300, "keydown_per_syl_bp": 300, "hangul_cnt": 15, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_cheonjiin_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 331, "keydown_per_syl_bp": 331, "hangul_cnt": 16, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_qwerty_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 265, "keydown_per_syl_bp": 265, "hangul_cnt": 17, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_moakey_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 114, "keydown_per_syl_bp": 150, "hangul_cnt": 14, "input_events": 18, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_50s_unknown_indep", "date": "2026-12-17", "age_band": "50s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 508, "keydown_total": 62, "keydown_per_syl_bp": 517, "hangul_cnt": 12, "input_events": 62, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_60plus_cheonjiin_indep", "date": "2026-12-17", "age_band": "60plus", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 756, "keydown_total": 75, "keydown_per_syl_bp": 750, "hangul_cnt": 10, "input_events": 75, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_cheonjiin_indep_row6", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 406, "keydown_total": 78, "keydown_per_syl_bp": 459, "hangul_cnt": 17, "input_events": 72, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_unknown_short2syl_indep_row8", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 350, "keydown_total": 7, "keydown_per_syl_bp": 350, "hangul_cnt": 2, "input_events": 7, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_qwerty_indep_1218_row9", "date": "2026-12-18", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 618, "keydown_total": 78, "keydown_per_syl_bp": 709, "hangul_cnt": 11, "input_events": 77, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q2_paste_event_23_of_26", "date": "2026-12-18", "age_band": "20s-60plus", "task": "Q2_paste", "n_represented": 23, "sample_type": "real_peer_and_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 18, "input_events": 1, "bulk_no_kd_fields": 0, "paste_count": 1},
    {"stratum": "q2_clipboard_panel_kd0_1_of_26", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q2_paste", "n_represented": 1, "sample_type": "real_peer_q2", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 10, "input_events": 1, "bulk_no_kd_fields": 1, "paste_count": 0},
    {"stratum": "q2_android_clipboard_panel_kd1_2_of_26", "date": "2026-12-17", "age_band": "30s", "task": "Q2_paste", "n_represented": 2, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 1, "keydown_per_syl_bp": 6, "hangul_cnt": 18, "input_events": 1, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_cheonjiin_edit_tail_row6", "date": "2026-12-17", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 643, "keydown_total": 344, "keydown_per_syl_bp": 702, "hangul_cnt": 49, "input_events": 344, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_unknown_edit_tail_row8", "date": "2026-12-17", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 750, "keydown_total": 50, "keydown_per_syl_bp": 833, "hangul_cnt": 6, "input_events": 50, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_qwerty_edit_tail_1218_row9", "date": "2026-12-18", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 530, "keydown_total": 59, "keydown_per_syl_bp": 590, "hangul_cnt": 10, "input_events": 59, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_ios_30s_voice_stream_indep_row7", "date": "2026-12-17", "age_band": "30s", "task": "Q3_voice_ios", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 8, "keydown_per_syl_bp": 22, "hangul_cnt": 36, "input_events": 34, "bulk_no_kd_fields": 0, "paste_count": 0, "chunk_dictation_candidates": 1},
    {"stratum": "q3_ios_30s_voice_stream_indep_row9", "date": "2026-12-17", "age_band": "30s", "task": "Q3_voice_ios", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 9, "input_events": 12, "bulk_no_kd_fields": 0, "paste_count": 0, "chunk_dictation_candidates": 1},
    {"stratum": "r2_atk_t4c_multichunk_spoof_probe", "date": "2026-12-17", "age_band": "synthetic_cua_spoof", "task": "CF_LIT5_spoof_check", "n_represented": 0, "sample_type": "synthetic_adversarial_check", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 15, "input_events": 5, "bulk_no_kd_fields": 0, "paste_count": 0, "chunk_dictation_candidates": 1},
    {"stratum": "editing_overflow_clamp_probe", "date": "2026-12-17", "age_band": "synthetic_clamp", "task": "Q1_clamp_stress", "n_represented": 0, "sample_type": "synthetic_boundary_check", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 1250, "keydown_total": 125, "keydown_per_syl_bp": 1250, "hangul_cnt": 10, "input_events": 125, "bulk_no_kd_fields": 0, "paste_count": 0},
]


# Cumulative n=30 strata across docs/cohort-early-findings-ko.md (2026-12-18 evening)
# (12/18 AM n=26 + 12/18 PM R27[iOS 20s] + R28[Android 30s Cheonjiin] + R29[iOS 30s QWERTY] + R30[Android 30s unknown] -> n=30 / n_indep=27)
REAL30_COHORT_RECORDS = [
    {"stratum": "ios_iphone_1216_min_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 13, "sample_type": "real_peer_min", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 240, "hangul_cnt": 15, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_iphone_max_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 13, "sample_type": "real_peer_max", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 700, "hangul_cnt": 15, "input_events": 75, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_30s_unknown_1217_row7", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 81, "keydown_per_syl_bp": 540, "hangul_cnt": 15, "input_events": 124, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_30s_unknown_1217_row9", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 59, "keydown_per_syl_bp": 421, "hangul_cnt": 14, "input_events": 95, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_20s_unknown_1218_r27", "date": "2026-12-18", "age_band": "20s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 26, "keydown_per_syl_bp": 289, "hangul_cnt": 9, "input_events": 44, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_30s_qwerty_1218_r29", "date": "2026-12-18", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 63, "keydown_per_syl_bp": 420, "hangul_cnt": 15, "input_events": 98, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "pc_2beolsik_min_bound", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 3, "sample_type": "real_peer_min", "ua_ios_webkit": 0, "touch_session": 0, "ime_comp_bp": 300, "keydown_per_syl_bp": 300, "hangul_cnt": 15, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_cheonjiin_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 331, "keydown_per_syl_bp": 331, "hangul_cnt": 16, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_qwerty_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 265, "keydown_per_syl_bp": 265, "hangul_cnt": 17, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_moakey_self", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q1_natural", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 114, "keydown_per_syl_bp": 150, "hangul_cnt": 14, "input_events": 18, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_50s_unknown_indep", "date": "2026-12-17", "age_band": "50s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 508, "keydown_total": 62, "keydown_per_syl_bp": 517, "hangul_cnt": 12, "input_events": 62, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_60plus_cheonjiin_indep", "date": "2026-12-17", "age_band": "60plus", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 756, "keydown_total": 75, "keydown_per_syl_bp": 750, "hangul_cnt": 10, "input_events": 75, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_cheonjiin_indep_row6", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 406, "keydown_total": 78, "keydown_per_syl_bp": 459, "hangul_cnt": 17, "input_events": 72, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_unknown_short2syl_indep_row8", "date": "2026-12-17", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 350, "keydown_total": 7, "keydown_per_syl_bp": 350, "hangul_cnt": 2, "input_events": 7, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_qwerty_indep_1218_row9", "date": "2026-12-18", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 618, "keydown_total": 78, "keydown_per_syl_bp": 709, "hangul_cnt": 11, "input_events": 77, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_cheonjiin_indep_1218_r28", "date": "2026-12-18", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 333, "keydown_total": 10, "keydown_per_syl_bp": 333, "hangul_cnt": 3, "input_events": 10, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_30s_unknown_indep_1218_r30", "date": "2026-12-18", "age_band": "30s", "task": "Q1_natural", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 230, "keydown_total": 25, "keydown_per_syl_bp": 250, "hangul_cnt": 10, "input_events": 25, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q2_paste_event_25_of_30", "date": "2026-12-18", "age_band": "20s-60plus", "task": "Q2_paste", "n_represented": 25, "sample_type": "real_peer_and_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 18, "input_events": 1, "bulk_no_kd_fields": 0, "paste_count": 1},
    {"stratum": "q2_clipboard_panel_kd0_1_of_30", "date": "2026-12-16", "age_band": "20s-40s", "task": "Q2_paste", "n_represented": 1, "sample_type": "real_peer_q2", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 10, "input_events": 1, "bulk_no_kd_fields": 1, "paste_count": 0},
    {"stratum": "q2_android_clipboard_panel_kd1_3_of_30", "date": "2026-12-17~18", "age_band": "30s", "task": "Q2_paste", "n_represented": 3, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 1, "keydown_per_syl_bp": 6, "hangul_cnt": 18, "input_events": 1, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q2_android_clipboard_panel_kd2_1_of_30_r30", "date": "2026-12-18", "age_band": "30s", "task": "Q2_paste", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 2, "keydown_per_syl_bp": 11, "hangul_cnt": 18, "input_events": 1, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_cheonjiin_edit_tail_row6", "date": "2026-12-17", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 643, "keydown_total": 344, "keydown_per_syl_bp": 702, "hangul_cnt": 49, "input_events": 344, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_unknown_edit_tail_row8", "date": "2026-12-17", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 750, "keydown_total": 50, "keydown_per_syl_bp": 833, "hangul_cnt": 6, "input_events": 50, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_qwerty_edit_tail_1218_row9", "date": "2026-12-18", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 530, "keydown_total": 59, "keydown_per_syl_bp": 590, "hangul_cnt": 10, "input_events": 59, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_ios_20s_heavy_edit_tail_1218_r27", "date": "2026-12-18", "age_band": "20s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 259, "keydown_per_syl_bp": 1439, "hangul_cnt": 18, "input_events": 396, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_cheonjiin_1218_r28", "date": "2026-12-18", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 412, "keydown_total": 33, "keydown_per_syl_bp": 412, "hangul_cnt": 8, "input_events": 33, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_ios_30s_qwerty_edit_tail_1218_r29", "date": "2026-12-18", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 70, "keydown_per_syl_bp": 538, "hangul_cnt": 13, "input_events": 105, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_android_30s_unknown_1218_r30", "date": "2026-12-18", "age_band": "30s", "task": "Q3_typed_edit", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 292, "keydown_total": 43, "keydown_per_syl_bp": 358, "hangul_cnt": 12, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q3_ios_30s_voice_stream_indep_row7", "date": "2026-12-17", "age_band": "30s", "task": "Q3_voice_ios", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 8, "keydown_per_syl_bp": 22, "hangul_cnt": 36, "input_events": 34, "bulk_no_kd_fields": 0, "paste_count": 0, "chunk_dictation_candidates": 1},
    {"stratum": "q3_ios_30s_voice_stream_indep_row9", "date": "2026-12-17", "age_band": "30s", "task": "Q3_voice_ios", "n_represented": 1, "sample_type": "real_peer_indep", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 9, "input_events": 12, "bulk_no_kd_fields": 0, "paste_count": 0, "chunk_dictation_candidates": 1},
    {"stratum": "r2_atk_t4c_multichunk_spoof_probe", "date": "2026-12-17", "age_band": "synthetic_cua_spoof", "task": "CF_LIT5_spoof_check", "n_represented": 0, "sample_type": "synthetic_adversarial_check", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_total": 0, "keydown_per_syl_bp": 0, "hangul_cnt": 15, "input_events": 5, "bulk_no_kd_fields": 0, "paste_count": 0, "chunk_dictation_candidates": 1},
    {"stratum": "editing_overflow_clamp_probe", "date": "2026-12-17", "age_band": "synthetic_clamp", "task": "Q1_clamp_stress", "n_represented": 0, "sample_type": "synthetic_boundary_check", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 1250, "keydown_total": 125, "keydown_per_syl_bp": 1250, "hangul_cnt": 10, "input_events": 125, "bulk_no_kd_fields": 0, "paste_count": 0},
]


def _audit_cohort_records(
    records: list[dict],
    *,
    include_cf_lit5: bool = False,
    include_r30_bulk_sweep: bool = False,
    bulk_paste_max_keydown: int | None = None,
) -> list[dict]:
    """Score cohort strata against SG2.0, SG2.1-candidate, token clamping, and CF counterfactuals."""
    rows: list[dict] = []
    for st in records:
        full_row = {
            **st,
            "variant": "D",
            "check_status": "pass",
            "consistency": "ok",
            "used_switch": 0,
            "elapsed_ms": 24000,
            "min_screen_ms": 2100,
            "cv_screen_ms": 0.25,
            "pointer_moves": 0 if st["touch_session"] else 100,
            "trusted_clicks": 5,
            "zero_coord_clicks": 0,
            "webdriver": 0,
            "ua_headless": 0,
            "device_mismatch": 0,
            "hover_ms_med": 0 if st["touch_session"] else 220,
            "mean_centroid_px": 8.5,
            "response": "[]",
        }
        v20 = score_paradata_v2_row(full_row)
        v21 = (
            score_paradata_v21_candidate_row(full_row, ime_comp_floor_bp=50, ios_keydown_floor_bp=180)
            if bulk_paste_max_keydown is None
            else score_paradata_v21_candidate_row(
                full_row,
                ime_comp_floor_bp=50,
                ios_keydown_floor_bp=180,
                bulk_paste_max_keydown=bulk_paste_max_keydown,
            )
        )
        tok = encode_sg2_token(
            elapsed_ms=full_row["elapsed_ms"],
            min_screen_ms=full_row["min_screen_ms"],
            cv_screen_ms=full_row["cv_screen_ms"],
            pointer_moves=full_row["pointer_moves"],
            hangul_cnt=st["hangul_cnt"],
            ime_comp_bp=st["ime_comp_bp"],
            hover_ms_med=full_row["hover_ms_med"],
            centroid_px_ds=int(full_row["mean_centroid_px"] * 10),
            paste_detected=bool(st["paste_count"] > 0),
            touch_session=bool(st["touch_session"]),
            ime_bypass=bool(v21["sig_ime_bypass_v21"]),
        )
        dec = decode_sg2_token(tok)
        cf_upper_500 = int(
            (st["task"].startswith("Q1") or st["task"] == "Q3_typed_edit")
            and (st["ime_comp_bp"] > 500 or st["keydown_per_syl_bp"] > 500)
        )
        entry = {
            "stratum": st["stratum"],
            "date": st["date"],
            "age_band": st["age_band"],
            "task": st["task"],
            "n_represented": st["n_represented"],
            "sample_type": st["sample_type"],
            "ime_comp_bp_raw": st["ime_comp_bp"],
            "sg2_token_ime_bp_clamped": dec.get("ime_comp_bp", -1),
            "sg2_token_valid": bool(dec.get("valid")),
            "keydown_per_syl_bp": st["keydown_per_syl_bp"],
            "sg20_flagged": v20["sig_sg2_all"],
            "sg21_cand_flagged": v21["sig_sg21_all"],
            "sg21_bulk_paste": v21["sig_bulk_paste_or_fill"],
            "sg21_ios_direct_ok": v21["ios_jamo_direct_ok"],
            "cf_lit4_upper_500bp_flagged": cf_upper_500,
        }
        if include_cf_lit5:
            diag_chunk = int(v21["diag_chunk_dictation_candidate"])
            # Counterfactual CF_LIT5: if diag_chunk (paste==0, comp==0, input_events>=2) auto-exempted rows,
            # both real iOS streaming voice rows AND spoofed atk_t4c multi-chunk insertText would bypass SG2.1.
            cf_naive_chunk_exempt_flag = 0 if diag_chunk else v21["sig_sg21_all"]
            entry["diag_chunk_dictation"] = diag_chunk
            entry["cf_lit5_naive_chunk_exempt_flag"] = cf_naive_chunk_exempt_flag
        if include_r30_bulk_sweep:
            v21_kd0 = score_paradata_v21_candidate_row(
                full_row, ime_comp_floor_bp=50, ios_keydown_floor_bp=180, bulk_paste_max_keydown=0
            )
            v21_kd1 = score_paradata_v21_candidate_row(
                full_row, ime_comp_floor_bp=50, ios_keydown_floor_bp=180, bulk_paste_max_keydown=1
            )
            v21_kd2 = score_paradata_v21_candidate_row(
                full_row, ime_comp_floor_bp=50, ios_keydown_floor_bp=180, bulk_paste_max_keydown=2
            )
            entry["sg21_r30_bulk_kd0_hist"] = v21_kd0["sig_bulk_paste_or_fill"]
            entry["sg21_r30_bulk_kd_le1"] = v21_kd1["sig_bulk_paste_or_fill"]
            entry["sg21_r30_bulk_kd_le2"] = v21_kd2["sig_bulk_paste_or_fill"]
            entry["sg21_r30_cand_kd_le2_flagged"] = v21_kd2["sig_sg21_all"]
        rows.append(entry)
    return rows


def build_real21_cohort_audit_rows() -> list[dict]:
    """Audit historical cumulative n=21 real-human strata + token clamping + CF_LIT4 upper-bound cutoff failure."""
    return _audit_cohort_records(REAL21_COHORT_RECORDS, include_cf_lit5=False, bulk_paste_max_keydown=0)


def build_real25_cohort_audit_rows() -> list[dict]:
    """Audit cumulative n=25 real-human strata, 30s Q3 re-edit tails, external iOS streaming voice, and CF_LIT5."""
    return _audit_cohort_records(REAL25_COHORT_RECORDS, include_cf_lit5=True, bulk_paste_max_keydown=0)


def build_real26_cohort_audit_rows() -> list[dict]:
    """Audit cumulative n=26 (n_indep=23) real-human strata including 12/18 Android 30s 2beolsik QWERTY."""
    return _audit_cohort_records(REAL26_COHORT_RECORDS, include_cf_lit5=True, bulk_paste_max_keydown=0)


def build_real30_cohort_audit_rows() -> list[dict]:
    """Audit cumulative n=30 (n_indep=27, 2026-12-18 evening) real-human strata & COH-R30b default K=2 audit."""
    return _audit_cohort_records(REAL30_COHORT_RECORDS, include_cf_lit5=True, include_r30_bulk_sweep=True)


def run_lit_r3() -> dict:
    ppv_rows = build_ppv_bounds_rows()
    real21_rows = build_real21_cohort_audit_rows()
    real25_rows = build_real25_cohort_audit_rows()
    real26_rows = build_real26_cohort_audit_rows()
    real30_rows = build_real30_cohort_audit_rows()
    _write_csv(OUT_PPV_CSV, ppv_rows)
    _write_csv(OUT_STRATEGY_CSV, STRATEGY_COVERAGE_ROWS)
    if not OUT_REAL21_CSV.exists():
        _write_csv(OUT_REAL21_CSV, real21_rows)
    if not OUT_REAL25_CSV.exists():
        _write_csv(OUT_REAL25_CSV, real25_rows)
    if not OUT_REAL26_CSV.exists():
        _write_csv(OUT_REAL26_CSV, real26_rows)
    _write_csv(OUT_REAL30_CSV, real30_rows)
    return {
        "ppv_rows": ppv_rows,
        "strategy_rows": STRATEGY_COVERAGE_ROWS,
        "real21_rows": real21_rows,
        "real25_rows": real25_rows,
        "real26_rows": real26_rows,
        "real30_rows": real30_rows,
    }


def main() -> int:
    res = run_lit_r3()
    print("=== COH-R30 REAL n=30 (n_indep=27) CUMULATIVE AUDIT & BULK_KD SWEEP ===")
    for r in res["real30_rows"]:
        print(
            f"{r['stratum']:40s} | age={r['age_band']:19s} | ime={r['ime_comp_bp_raw']:4d}bp (tok={r['sg2_token_ime_bp_clamped']:3d}) | "
            f"SG2.0={r['sg20_flagged']} | SG2.1={r['sg21_cand_flagged']} | chunk={r['diag_chunk_dictation']} | "
            f"CF4={r['cf_lit4_upper_500bp_flagged']} | CF5={r['cf_lit5_naive_chunk_exempt_flag']}"
        )
    print("\n=== LIT-R3..KBD-R1 CLOPPER-PEARSON x ALTMAN-BLAND PPV (5% & 1% CONTAMINATION) ===")
    for r in res["ppv_rows"]:
        if r["contamination_rate_pct"] in (1, 5) and r["detector_tier"] in (
            "tier2_sub_text_content_only",
            "trackb_sg21_ensemble",
            "ideal_100pct_recall_upper",
        ) and r["zero_fp_human_n"] in (2, 3, 4, 5, 7, 8, 13, 15, 19, 21, 22, 23, 25, 26, 30, 59, 60, 100, 300):
            print(
                f"n={r['zero_fp_human_n']:3d} ({r['fpr_95_upper_pct']:5.2f}% FPR_u95) | "
                f"c={r['contamination_rate_pct']:2d}% | {r['detector_tier']:27s} | "
                f"PPV_w95={r['worst95_ppv_pct']:5.2f}% | FP/1k={r['worst95_human_fp_per_1000']:5.1f} | "
                f"n_min50={r['n_min_zero_fp_for_ppv50']:3d}, n_min80={r['n_min_zero_fp_for_ppv80']:4d}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
