"""Pre-launch public survey vulnerability auditor and 10 open dataset applicability checker."""

from __future__ import annotations

import argparse
from collections import Counter
import csv
import json
import math
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
AUDITOR_DIR = Path(__file__).resolve().parent
FIELD_DIR = ROOT_DIR / "field-study"

STRONG_AUTH_GATES = {"gov_unified_login", "portal_or_sns_login", "sms_or_sns_auth"}
REPEAT_FLAW_TAGS = (
    "repeat_submit_not_blocked",
    "no_login_duplicate",
    "phone_dedup_only",
    "reentry_after_sq_fail",
)


def risk_grade(score: int) -> str:
    if score >= 75:
        return "CRITICAL"
    if score >= 50:
        return "HIGH"
    if score >= 25:
        return "MEDIUM"
    return "LOW"


def min_votes_to_flip(sample_n: int, margin_pct: float = 10.0, bias: float = 0.65) -> int:
    """Minimum injected ballots at given directional bias needed to overcome margin_pct lead."""
    # (bias - (1 - bias)) * k > (margin_pct / 100) * N
    advantage = 2.0 * bias - 1.0
    if advantage <= 0:
        return sample_n
    needed = (margin_pct / 100.0) * sample_n / advantage
    return math.floor(needed) + 1


def score_survey_spec(spec: dict, expected_n: int = 100) -> dict:
    """Compute transparent 0..100 vulnerability score, grade, and Korean prescriptions."""
    auth_gate = spec.get("auth_gate", "none")
    attn = int(spec.get("attention_check_present", 0))
    incentive = spec.get("incentive_type", "none")
    flaws = spec.get("design_flaws", "")
    ai_ban = int(spec.get("ai_ban_notice", 0))

    pts = 0
    recs: list[str] = []

    if auth_gate not in STRONG_AUTH_GATES:
        pts += 35
        recs.append("통합로그인·SNS 또는 문자 본인인증 적용(모두의광장·국민생각함·엠보팅 수준)")
    if attn == 0:
        pts += 25
        recs.append("지시문/가상보기 확인 문항 1개 및 일관성 대조 문항 삽입(자동 배제 금지, 검토 열 분리)")
    if any(tag in flaws for tag in REPEAT_FLAW_TAGS) or auth_gate == "none":
        pts += 20
        recs.append("플랫폼 1인 1응답 제한 및 재진입·중복 제출 차단 설정")
    if incentive == "first_come":
        pts += 15
        recs.append("선착순 보상 폐지 또는 마감 후 무작위 추첨으로 전환")
    if "open_ended_ai_risk" in flaws or incentive == "excellent_opinion":
        pts += 5
        recs.append("서술형·우수의견 경품의 AI 대필 검토 안내 추가")

    score = min(100, pts)
    grade = risk_grade(score)
    if ai_ban == 0 and score >= 50:
        recs.append("첫 화면 AI 대리응답 금지 고지 및 민감도 비교표 병기")

    return {
        "risk_score": score,
        "risk_grade": grade,
        "flip_10pp_min_ballots_at_n100": min_votes_to_flip(expected_n, margin_pct=10.0),
        "flip_5pp_min_ballots_at_n100": min_votes_to_flip(expected_n, margin_pct=5.0),
        "recommendations_ko": "; ".join(recs) if recs else "현행 인증 유지, 민감도 비교표만 추가 권장",
    }


def audit_ongoing_72() -> list[dict]:
    in_csv = FIELD_DIR / "ongoing_public_surveys.csv"
    with in_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))

    out: list[dict] = []
    for r in rows:
        res = score_survey_spec(r)
        out.append(
            {
                "survey_id": r["survey_id"],
                "institution": r["institution"],
                "sector": r["sector"],
                "platform": r["platform"],
                "auth_gate": r["auth_gate"],
                "incentive_type": r["incentive_type"],
                "ai_ban_notice": r["ai_ban_notice"],
                "attention_check_present": r["attention_check_present"],
                **res,
            }
        )
    return out


def assess_10_open_datasets() -> list[dict]:
    """Assess applicability of SurveyGuard tools across 10 verified public survey datasets."""
    closed_csv = FIELD_DIR / "closed_public_surveys.csv"
    with closed_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        pb_rows = list(csv.DictReader(fh))
    by_pb: dict[tuple[str, str], list[dict]] = {}
    for r in pb_rows:
        by_pb.setdefault((r["site_code"], r["survey_id"]), []).append(r)

    datasets: list[dict] = [
        {
            "dataset_id": "data.go.kr/OPEN-DS-01",
            "title": "공공기관 설문 메타목록 공개 데이터셋 #01",
            "publisher": "공공기관 OPEN-ORG-01",
            "source_platform": "data.go.kr",
            "record_unit": "survey_metadata_64_rows",
            "sample_size_or_rows": 64,
            "policy_questions": 0,
            "has_individual_timestamps": 0,
            "detector_applicable": 0,
            "reversal_sim_applicable": 0,
            "auditor_applicable": 1,
            "limiting_gap_ko": "설문 메타목록(64행)만 공개되어 개별 응답·문항별 득표수가 없음",
            "recommended_upgrade_ko": "문항별 집계표·비식별 응답시각 추가 시 민감도 점검 가능",
        },
        {
            "dataset_id": "data.go.kr/OPEN-DS-02",
            "title": "공공기관 교육과정 설문 문항·결과 집계 #02",
            "publisher": "공공기관 OPEN-ORG-02",
            "source_platform": "data.go.kr",
            "record_unit": "question_level_summary_629_rows",
            "sample_size_or_rows": 629,
            "policy_questions": 629,
            "has_individual_timestamps": 0,
            "detector_applicable": 0,
            "reversal_sim_applicable": 1,
            "auditor_applicable": 1,
            "limiting_gap_ko": "문항·결과 집계형으로 응답자 단위 일관성·응답시간 대조 불가",
            "recommended_upgrade_ko": "공통 CSV 8열(id·시각·검토열) 익명 스키마 병행 공개",
        },
    ]

    pb_targets = [
        ("MUNI10", "3"),
        ("MUNI10", "1"),
        ("MUNI05", "1"),
        ("MUNI04", "7"),
        ("MUNI07", "2"),
        ("MUNI02", "1"),
        ("MUNI03", "1"),
        ("MUNI14", "4"),
    ]
    for site, sid in pb_targets:
        group = by_pb[(site, sid)]
        first = group[0]
        q_nos = {int(x["question_no"]) for x in group}
        datasets.append(
            {
                "dataset_id": f"pb.lofin365/{site}/{sid}",
                "title": first["survey_title"],
                "publisher": first["municipality"],
                "source_platform": "pb.lofin365.go.kr",
                "record_unit": "policy_question_tallies",
                "sample_size_or_rows": int(first["respondent_total"]),
                "policy_questions": len(q_nos),
                "has_individual_timestamps": 0,
                "detector_applicable": 0,
                "reversal_sim_applicable": 1,
                "auditor_applicable": 1,
                "limiting_gap_ko": "개별 참여자 행과 시작·종료 시각이 미공개되어 행 단위 탐지 불가",
                "recommended_upgrade_ko": "주민e참여 표준 내보내기에 익명 ID·구간화 소요시간·주의력 결과 추가",
            }
        )
    return datasets


def _write_csv(path: Path, rows: list[dict]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--spec-json", type=Path, help="Optional single JSON spec to audit")
    parser.add_argument("--expected-n", type=int, default=100)
    parser.add_argument("--trackb-platform", help="Print Track B + SG1/SG2 survivability policy for a platform slug")
    args = parser.parse_args()

    if args.trackb_platform:
        if str(AUDITOR_DIR) not in sys.path:
            sys.path.insert(0, str(AUDITOR_DIR))
        from trackb_platform_survivability import get_platform_survivability  # noqa: E402

        print(json.dumps(get_platform_survivability(args.trackb_platform), ensure_ascii=False, indent=2))
        return 0

    if args.spec_json:
        spec = json.loads(args.spec_json.read_text(encoding="utf-8"))
        print(json.dumps(score_survey_spec(spec, expected_n=args.expected_n), ensure_ascii=False, indent=2))
        return 0

    audit_rows = audit_ongoing_72()
    open_rows = assess_10_open_datasets()
    _write_csv(AUDITOR_DIR / "public_72_audit_report.csv", audit_rows)
    _write_csv(AUDITOR_DIR / "open_datasets_10_applicability.csv", open_rows)

    grades = Counter(r["risk_grade"] for r in audit_rows)
    mean_score = round(sum(r["risk_score"] for r in audit_rows) / len(audit_rows), 2)
    print(f"Audited {len(audit_rows)} surveys -> mean_score={mean_score}, grades={dict(grades)}")
    print(
        f"Assessed {len(open_rows)} open datasets -> reversal_sim_applicable="
        f"{sum(r['reversal_sim_applicable'] for r in open_rows)}/{len(open_rows)}, "
        f"detector_applicable={sum(r['detector_applicable'] for r in open_rows)}/{len(open_rows)}"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
