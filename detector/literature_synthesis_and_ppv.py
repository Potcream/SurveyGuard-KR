"""Literature-grounded Clopper-Pearson x Altman-Bland PPV bounds & 103-reference coverage matrix (LIT-R3)."""

from __future__ import annotations

import csv
import math
from pathlib import Path

DETECTOR_DIR = Path(__file__).resolve().parent
OUT_PPV_CSV = DETECTOR_DIR / "clopper_pearson_ppv_bounds.csv"
OUT_STRATEGY_CSV = DETECTOR_DIR / "literature_strategy_coverage.csv"

SAMPLE_STRATA_N = (
    ("real_pc_pilot_n3", 3),
    ("edge_sim_cohort_n5", 5),
    ("real_iphone_pilot_n13", 13),
    ("real_human_pooled_n19", 19),
    ("target_revision_gate_n30", 30),
    ("roadmap_milestone_n40", 40),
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
        "literature_source": "Condrey (2026); Roh, Kumar, & Ngo (2025, IJCB); Palin et al. (2019, Typing37K)",
        "mechanism": "Korean browser IME compositionupdate (SG2), iOS keydown floor >=180bp & bulk_no_kd (SG2.1-cand)",
        "surveyguard_module": "detector/paradata.py + toolkit/ime-harness.html + benchmark/trackc{,2}/",
        "status": "implemented_verified",
        "key_evidence_ko": "동료심사 IME composition 연구 공백 확인; Track C 100% 포착 & n=19 실인간 경계 확인; Roh(2025)는 연구실 물리 키보드·요청제공이라 인용 대조만",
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
        "literature_source": "Zhou & Fishbach (2016); DeSimone & Harms (2018); Greszki et al. (2015); Yan & Tourangeau (2008); Clopper-Pearson (1934); Altman & Bland (1994)",
        "mechanism": "Non-destructive 3-tier review sensitivity comparison (no auto-exclusion) & speed-cutoff restraint",
        "surveyguard_module": "detector/literature_synthesis_and_ppv.py + toolkit/surveyguard_cli.py + studio.html",
        "status": "implemented_verified",
        "key_evidence_ko": "고정 <15s 속도컷 고령층 오탐·선택적 탈락 왜곡 방지; n=19(FPR 95% 상한 14.59%) 구간 PPV 하한이 3단계 A/B 보고 의무 입증",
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
        "literature_source": "Korean Input Pilot (n=19); Typing37K (37,370); Roh et al. (2025, kkcd-ijcb2025); data.go.kr & pb.lofin365 open datasets (10)",
        "mechanism": "External & public dataset applicability roles and strict Zero-Request / Zero-Mixing boundaries",
        "surveyguard_module": "auditor/open_datasets_10_applicability.csv + docs/cohort-early-findings-ko.md + docs/literature-insights-synthesis-ko.md",
        "status": "dataset_reference_boundary",
        "key_evidence_ko": "공공 10종 중 행단위 탐지 0/10(역전 9/10); Typing37K는 영어 분산 참고만; Roh(2025)는 요청금지 원칙 따라 인용 대조만",
    },
]


def run_lit_r3() -> dict:
    ppv_rows = build_ppv_bounds_rows()
    _write_csv(OUT_PPV_CSV, ppv_rows)
    _write_csv(OUT_STRATEGY_CSV, STRATEGY_COVERAGE_ROWS)
    return {"ppv_rows": ppv_rows, "strategy_rows": STRATEGY_COVERAGE_ROWS}


def main() -> int:
    res = run_lit_r3()
    print("=== LIT-R3 CLOPPER-PEARSON x ALTMAN-BLAND PPV (IDEAL 100% & ENSEMBLE 96.67% vs TIER2 8.33%) ===")
    for r in res["ppv_rows"]:
        if r["contamination_rate_pct"] in (1, 5) and r["detector_tier"] in (
            "tier2_sub_text_content_only",
            "trackb_sg21_ensemble",
            "ideal_100pct_recall_upper",
        ):
            print(
                f"n={r['zero_fp_human_n']:3d} ({r['fpr_95_upper_pct']:5.2f}% FPR_u95) | "
                f"c={r['contamination_rate_pct']:2d}% | {r['detector_tier']:27s} | "
                f"PPV_w95={r['worst95_ppv_pct']:5.2f}% | FP/1k={r['worst95_human_fp_per_1000']:5.1f} | "
                f"n_min50={r['n_min_zero_fp_for_ppv50']:3d}, n_min80={r['n_min_zero_fp_for_ppv80']:4d}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
