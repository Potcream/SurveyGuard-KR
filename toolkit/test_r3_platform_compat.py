"""Unit and cross-platform stress tests for Round 3 (R3): CSV edge cases & NFD 3-gram parity."""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
import sys
import tempfile
import unicodedata
import unittest

ROOT_DIR = Path(__file__).resolve().parents[1]
TOOLKIT_DIR = ROOT_DIR / "toolkit"
DETECTOR_DIR = ROOT_DIR / "detector"
for p in (TOOLKIT_DIR, DETECTOR_DIR):
    if str(p) not in sys.path:
        sys.path.insert(0, str(p))

from homogeneity import analyze_cohort_homogeneity, normalize_open_text  # noqa: E402
from surveyguard_cli import (  # noqa: E402
    _parse_dt,
    encode_sg1_token,
    encode_sg2_token,
    inspect_survey_rows,
    load_any_survey_csv,
    parse_likert_value,
)


class Round3PlatformCompatTests(unittest.TestCase):
    def test_surveymonkey_2row_multiheader_and_trailing_blank_commas(self) -> None:
        tok_ok = encode_sg2_token(
            elapsed_ms=24500,
            min_screen_ms=2100,
            cv_screen_ms=0.27,
            pointer_moves=42,
            hangul_cnt=18,
            ime_comp_bp=320,
            hover_ms_med=180,
            centroid_px_ds=95,
        )
        tok_bot = encode_sg2_token(
            elapsed_ms=9200,
            min_screen_ms=300,
            cv_screen_ms=0.04,
            pointer_moves=0,
            hangul_cnt=14,
            ime_comp_bp=0,
            hover_ms_med=0,
            centroid_px_ds=6,
            paste_detected=True,
        )
        sm_csv = "\r\n".join(
            [
                "Respondent ID,Collector ID,Start Date,End Date,서비스 만족도,,우선 사업,기타 의견,검증코드",
                ",   ,   ,   ,도서관 야간개방,전자책 서비스,Response,Open-Ended Response,",
                f"1001,201,2026-12-10 14:00:00,2026-12-10 14:01:05,5점,4 · 그렇다,A · 야간 개방 확대,조명이 밝아서 좋아요,{tok_ok}",
                f"1002,201,2026-12-10 14:02:00,2026-12-10 14:02:10,1점,1 · 매우 그렇지 않다,B · 전자책 확충,좋습니다,{tok_bot}",
                ",,,,,,,,",
            ]
        )
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "surveymonkey_export.csv"
            p.write_bytes(("\ufeff" + sm_csv).encode("utf-8"))
            loaded = load_any_survey_csv(p)
            self.assertEqual(loaded["platform"], "surveymonkey")
            self.assertEqual(len(loaded["rows"]), 2)
            self.assertIn("서비스 만족도 — 도서관 야간개방", loaded["headers"])
            self.assertIn("서비스 만족도 — 전자책 서비스", loaded["headers"])
            self.assertEqual(loaded["meta"]["token_col"], "검증코드")
            self.assertEqual(loaded["meta"]["start_col"], "Start Date")
            self.assertEqual(loaded["meta"]["end_col"], "End Date")

            res = inspect_survey_rows(loaded, outcome_col="우선 사업")
            tiers = [r["sg_review_tier"] for r in res["annotated_rows"]]
            self.assertEqual(tiers, ["clean", "high_priority_review"])

    def test_naver_form_cp949_korean_ampm_multiline_and_escaped_quotes(self) -> None:
        tok = encode_sg1_token(elapsed_ms=19500, min_screen_ms=1800, cv_screen_ms=0.24, pointer_moves=38)
        rows = [
            "제출시간,참여유형,만족도평가,자유의견,메타코드",
            f'2026. 12. 10. 오후 6:08:00,재학생,매우 동의함,"첫째 줄 의견\n""야간"" 개방 확대 찬성",{tok}',
            f"2026. 12. 10. 오전 12:05:12,재학생,동의함,깔끔하고 조용해서 자주 갑니다,{tok}",
        ]
        with tempfile.TemporaryDirectory() as td:
            p = Path(td) / "naver_cp949.csv"
            p.write_bytes("\r\n".join(rows).encode("cp949"))
            loaded = load_any_survey_csv(p)
            self.assertEqual(loaded["platform"], "naver_form")
            self.assertEqual(loaded["encoding"], "cp949")
            self.assertEqual(len(loaded["rows"]), 2)
            self.assertIn('"야간" 개방 확대 찬성', loaded["rows"][0]["자유의견"])
            self.assertEqual(loaded["meta"]["token_col"], "메타코드")
            self.assertEqual(_parse_dt("2026. 12. 10. 오후 6:08:00"), datetime(2026, 12, 10, 18, 8, 0))
            self.assertEqual(_parse_dt("2026. 12. 10. 오전 12:05:12"), datetime(2026, 12, 10, 0, 5, 12))
            self.assertEqual(parse_likert_value("매우 동의함"), 5.0)
            self.assertEqual(parse_likert_value("4점"), 4.0)
            self.assertIsNone(parse_likert_value("1번 항목"))

    def test_limesurvey_semicolon_moaform_sg2_and_utf16le_tsv(self) -> None:
        tok_lime = encode_sg2_token(
            elapsed_ms=22000,
            min_screen_ms=1900,
            cv_screen_ms=0.22,
            pointer_moves=40,
            hangul_cnt=16,
            ime_comp_bp=310,
            hover_ms_med=190,
            centroid_px_ds=90,
        )
        lime_text = "\r\n".join(
            [
                "submitdate;lastpage;outcome;q_txt;paradata_tok",
                f"2026-12-10 15:10:00;5;A · 야간 개방;열람실 조명 양호;{tok_lime}",
            ]
        )
        moa_text = "\r\n".join(
            [
                "응답일시,우선순위,리커트_의견,비식별토큰",
                f"2026/12/10 16:05,B · 전자책,전적으로 동의함,{tok_lime}",
            ]
        )
        with tempfile.TemporaryDirectory() as td:
            p_lime = Path(td) / "lime_semi.csv"
            p_lime.write_bytes(("\ufeff" + lime_text).encode("utf-8"))
            l_res = load_any_survey_csv(p_lime)
            self.assertEqual(l_res["platform"], "limesurvey")
            self.assertEqual(len(l_res["rows"]), 1)
            self.assertEqual(l_res["meta"]["token_col"], "paradata_tok")

            p_moa = Path(td) / "moaform.csv"
            p_moa.write_bytes(moa_text.encode("utf-8"))
            m_res = load_any_survey_csv(p_moa)
            self.assertEqual(m_res["platform"], "moaform")
            self.assertEqual(m_res["meta"]["token_col"], "비식별토큰")
            self.assertEqual(parse_likert_value("전적으로 동의함"), 5.0)

            p_tsv = Path(td) / "excel_utf16le.tsv"
            tsv_txt = "id\toutcome\tq4\tsg_token\r\n" + f"1\tA\t공부하기 조용함\t{tok_lime}\r\n\t\t\t\r\n"
            p_tsv.write_bytes(b"\xff\xfe" + tsv_txt.encode("utf-16-le"))
            t_res = load_any_survey_csv(p_tsv)
            self.assertEqual(t_res["encoding"], "utf-16-le")
            self.assertEqual(len(t_res["rows"]), 1)
            self.assertEqual(t_res["rows"][0]["q4"], "공부하기 조용함")

    def test_nfd_hangul_3gram_homogeneity_multilink_isolation_and_stress_n240(self) -> None:
        base_strs = [
            "자료실이 조용하고 책이 많아서 좋았음",
            "자료실이 조용하고 깔끔해서 자주 가요",
            "자료실이 조용하고 쾌적해서 편리합니다",
        ]
        nfd_strs = [unicodedata.normalize("NFD", base_strs[0]), base_strs[1], f"{unicodedata.normalize('NFD', base_strs[2])}\u200b"]
        self.assertEqual(normalize_open_text(unicodedata.normalize("NFD", base_strs[0])), normalize_open_text(base_strs[0]))

        # Build 240 rows: 228 diverse human/boilerplate rows (0% FPR) + 12 NFD/NFC clustered rows inside cohort='panel'
        stress_rows: list[dict[str, str]] = []
        tok_ok = encode_sg1_token(elapsed_ms=24000, min_screen_ms=2100, cv_screen_ms=0.25, pointer_moves=50)
        # Build 240 rows: 57 boilerplate skips + 171 pairwise-disjoint Korean responses (CRT primes > 171 => Jaccard <= 0.08) + 12 NFD/NFC panel rows
        w1 = [
            "열람실", "자료실", "서고동", "세미나", "북카페", "휴게실", "디지털", "창가석", "시청각",
            "어린이", "청년존", "옥상뜰", "로비쪽", "정기간", "참고실", "안내데", "라운지",
        ]  # 17
        w2 = [
            "콘센트", "와이파", "조명등", "냉방기", "난방기", "사물함", "검색대", "반납함", "책상폭",
            "의자높", "소독기", "정수기", "우산통", "복사기", "프린터", "스캐너", "전등갓", "창문틈", "커튼줄",
        ]  # 19
        w3 = [
            "보완이", "증설이", "점검이", "교체가", "청소가", "정돈이", "확대가", "신설이", "유지가",
            "개선이", "수리가", "안내가", "표시가", "배치가", "분리가", "차단이", "완화가", "추가가",
            "조정이", "지원이", "연장이", "개방이", "강화가",
        ]  # 23
        w4 = [
            "꼭필요함", "참좋네요", "반갑네요", "시급해요", "적절해요", "만족해요", "부족해요", "넉넉해요",
            "아쉽네요", "편리해요", "유용해요", "기대돼요", "감사해요", "훌륭해요", "깔끔해요", "쾌적해요",
            "조용해요", "안전해요", "신속해요", "정확해요", "친절해요", "유익해요", "든든해요", "다행이죠",
            "최적이죠", "보통이죠", "괜찮네요", "추천해요", "바랍니다",
        ]  # 29
        skips = ["없음", "잘 모르겠음", "해당 없음", "없습니다"]
        for i in range(228):
            if i % 4 == 0:
                q4 = skips[(i // 4) % len(skips)]
            else:
                idx = i - (i // 4) - 1
                q4 = f"{w1[idx % 17]} {w2[idx % 19]} {w3[idx % 23]} {w4[idx % 29]}"
            stress_rows.append({"id": f"h{i}", "cohort": "campus", "outcome": "A", "q4": q4, "sg_token": tok_ok})

        # Isolate mode-collapse cluster cleanly inside cohort='panel' even with NFD mixed in
        for j in range(12):
            stress_rows.append(
                {
                    "id": f"b{j}",
                    "cohort": "panel",
                    "outcome": "B",
                    "q4": nfd_strs[j % len(nfd_strs)],
                    "sg_token": tok_ok,
                }
            )

        homog_out = analyze_cohort_homogeneity(
            stress_rows,
            text_cols=["q4"],
            cohort_col="cohort",
            jaccard_threshold=0.28,
            min_norm_chars=10,
            min_neighbors=2,
        )
        human_flags = sum(homog_out[i]["homogeneity_flagged"] for i in range(228))
        panel_flags = sum(homog_out[i]["homogeneity_flagged"] for i in range(228, 240))
        self.assertEqual(human_flags, 0, "Diverse human & boilerplate corpus must retain 0.0% FPR")
        self.assertEqual(panel_flags, 12, "All 12 NFD/NFC panel Copy-Type rows must be flagged")

        res = inspect_survey_rows(
            {"platform": "generic", "encoding": "utf-8", "headers": ["id", "cohort", "outcome", "q4", "sg_token"], "aliases": {}, "meta": {}, "rows": stress_rows},
            outcome_col="outcome",
            token_col="sg_token",
            cohort_col="cohort",
            homogeneity_cols=["q4"],
        )
        self.assertEqual(res["total_rows"], 240)
        self.assertEqual(res["exploratory_flagged_count"], 12)


if __name__ == "__main__":
    unittest.main()
