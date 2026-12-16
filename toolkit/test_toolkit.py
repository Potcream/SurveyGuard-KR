"""Unit and CLI integration tests for SurveyGuard-KR toolkit."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLKIT_DIR = Path(__file__).resolve().parent
EXAMPLES_DIR = TOOLKIT_DIR / "examples"
CLI_PATH = TOOLKIT_DIR / "surveyguard_cli.py"

if str(TOOLKIT_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLKIT_DIR))

from surveyguard_cli import (  # noqa: E402
    build_pregate_html,
    build_standalone_html,
    crc16_ccitt_false,
    decode_sg1_token,
    decode_sg2_token,
    decode_sg_token,
    encode_sg1_token,
    encode_sg2_token,
    inspect_survey_rows,
    load_any_survey_csv,
    load_questions_csv,
    write_inspect_outputs,
)


class Sg1TokenCodecTests(unittest.TestCase):
    def test_crc16_ccitt_false_standard_vector(self) -> None:
        self.assertEqual(crc16_ccitt_false(b"123456789"), 0x29B1)

    def test_encode_decode_roundtrip_and_flags(self) -> None:
        tok = encode_sg1_token(
            elapsed_ms=25340,
            min_screen_ms=1480,
            cv_screen_ms=0.274,
            pointer_moves=83,
            webdriver=True,
            paste_detected=True,
            used_accessibility_switch=True,
        )
        self.assertRegex(tok, r"^SG1\.253\.148\.27\.83\.31\.[0-9a-f]{4}$")
        dec = decode_sg1_token(tok)
        self.assertTrue(dec["valid"])
        self.assertEqual(dec["reason"], "ok")
        self.assertEqual(dec["elapsed_ds"], 253)
        self.assertEqual(dec["min_cs"], 148)
        self.assertEqual(dec["cv_bp"], 27)
        self.assertEqual(dec["ptr_bucket"], 83)
        self.assertEqual(dec["flags_hex"], "31")
        self.assertTrue(dec["flags"]["webdriver"])
        self.assertTrue(dec["flags"]["paste_detected"])
        self.assertTrue(dec["flags"]["used_accessibility_switch"])
        self.assertFalse(dec["flags"]["ua_headless"])
        self.assertFalse(dec["flags"]["gate_check_fail"])

    def test_all_seven_flag_bits_and_clamping(self) -> None:
        tok = encode_sg1_token(
            elapsed_ms=9999999,
            min_screen_ms=-50,
            cv_screen_ms=15.0,
            pointer_moves=2500,
            webdriver=True,
            ua_headless=True,
            device_mismatch=True,
            zero_coord_click=True,
            paste_detected=True,
            used_accessibility_switch=True,
            gate_check_fail=True,
        )
        dec = decode_sg1_token(tok)
        self.assertTrue(dec["valid"])
        self.assertEqual(dec["elapsed_ds"], 36000)
        self.assertEqual(dec["min_cs"], 0)
        self.assertEqual(dec["cv_bp"], 999)
        self.assertEqual(dec["ptr_bucket"], 999)
        self.assertEqual(dec["flags_hex"], "7f")

    def test_crc_tamper_rejection(self) -> None:
        tok = encode_sg1_token(elapsed_ms=20000, min_screen_ms=1500, cv_screen_ms=0.2, pointer_moves=40)
        parts = tok.split(".")
        tampered_payload = ".".join(["SG1", "999", parts[2], parts[3], parts[4], parts[5], parts[6]])
        dec1 = decode_sg1_token(tampered_payload)
        self.assertFalse(dec1["valid"])
        self.assertEqual(dec1["reason"], "token_invalid_crc")

        tampered_crc = tok[:-1] + ("0" if tok[-1] != "0" else "1")
        dec2 = decode_sg1_token(tampered_crc)
        self.assertFalse(dec2["valid"])
        self.assertEqual(dec2["reason"], "token_invalid_crc")

        dec3 = decode_sg1_token("NOT_A_TOKEN")
        self.assertFalse(dec3["valid"])
        self.assertEqual(dec3["reason"], "token_invalid_format")

    def test_sg2_token_roundtrip_tamper_and_mobile_touch_exemption(self) -> None:
        t_touch = encode_sg2_token(
            elapsed_ms=22000,
            min_screen_ms=2100,
            cv_screen_ms=0.26,
            pointer_moves=0,
            hangul_cnt=24,
            ime_comp_bp=310,
            hover_ms_med=0,
            centroid_px_ds=78,
            touch_session=True,
        )
        dec = decode_sg_token(t_touch)
        self.assertTrue(dec["valid"])
        self.assertEqual(dec["version"], "SG2")
        self.assertTrue(dec["flags"]["touch_session"])
        self.assertFalse(dec["flags"]["ime_bypass"])

        tampered = t_touch[:-1] + ("0" if t_touch[-1] != "0" else "1")
        self.assertEqual(decode_sg2_token(tampered)["reason"], "token_invalid_crc")

        # Verify mobile touch SG2 token generates zero signals on inspect_survey_rows
        t_cua = encode_sg2_token(
            elapsed_ms=22000,
            min_screen_ms=2100,
            cv_screen_ms=0.26,
            pointer_moves=110,
            hangul_cnt=24,
            ime_comp_bp=0,
            hover_ms_med=230,
            centroid_px_ds=85,
            touch_session=False,
            ime_bypass=True,
        )
        t_voice = encode_sg2_token(
            elapsed_ms=22000,
            min_screen_ms=2100,
            cv_screen_ms=0.26,
            pointer_moves=0,
            hangul_cnt=24,
            ime_comp_bp=0,
            hover_ms_med=0,
            centroid_px_ds=78,
            touch_session=True,
            voice_dictation=True,
        )
        t_paste = encode_sg2_token(
            elapsed_ms=22000,
            min_screen_ms=2100,
            cv_screen_ms=0.26,
            pointer_moves=90,
            hangul_cnt=24,
            ime_comp_bp=0,
            hover_ms_med=180,
            centroid_px_ds=80,
            paste_detected=True,
            ime_bypass=True,
        )
        loaded = {
            "platform": "standalone",
            "encoding": "utf-8",
            "headers": ["id", "outcome", "sg_token"],
            "aliases": {},
            "meta": {"token_col": "sg_token"},
            "rows": [
                {"id": "h_mob", "outcome": "A", "sg_token": t_touch},
                {"id": "h_voice", "outcome": "A", "sg_token": t_voice},
                {"id": "bot_cua", "outcome": "B", "sg_token": t_cua},
                {"id": "bot_paste", "outcome": "B", "sg_token": t_paste},
            ],
        }
        res = inspect_survey_rows(loaded, outcome_col="outcome", token_col="sg_token")
        by_id = {r["id"]: r for r in res["annotated_rows"]}
        self.assertEqual(by_id["h_mob"]["sg_review_tier"], "clean")
        self.assertEqual(by_id["h_mob"]["sg_signals"], "")
        self.assertEqual(by_id["h_voice"]["sg_review_tier"], "clean")
        self.assertEqual(by_id["h_voice"]["sg_signals"], "")
        self.assertIn("ime_bypass", by_id["bot_cua"]["sg_signals"])
        self.assertEqual(by_id["bot_cua"]["sg_review_tier"], "watch")
        self.assertIn("paste_detected", by_id["bot_paste"]["sg_signals"])
        self.assertEqual(by_id["bot_paste"]["sg_review_tier"], "high_priority_review")


class CsvLoaderTests(unittest.TestCase):
    def test_cp949_roundtrip_and_auto_token_detection(self) -> None:
        tok = encode_sg1_token(elapsed_ms=24000, min_screen_ms=1500, cv_screen_ms=0.22, pointer_moves=45)
        with tempfile.TemporaryDirectory() as tmp:
            p = Path(tmp) / "naver_cp949.csv"
            rows = [
                ["제출시간", "만족도", "확인코드"],
                ["2026-12-10 11:00:00", "4 · 그렇다", tok],
                ["2026-12-10 11:02:00", "5 · 매우 그렇다", tok],
            ]
            csv_text = "\n".join(",".join(r) for r in rows) + "\n"
            p.write_bytes(csv_text.encode("cp949"))

            loaded = load_any_survey_csv(p)
            self.assertEqual(loaded["encoding"], "cp949")
            self.assertEqual(loaded["platform"], "naver_form")
            self.assertEqual(len(loaded["rows"]), 2)
            self.assertEqual(loaded["meta"]["token_col"], "확인코드")
            self.assertEqual(loaded["rows"][0]["만족도"], "4 · 그렇다")

    def test_qualtrics_3row_header_parsing(self) -> None:
        q_path = EXAMPLES_DIR / "qualtrics_sample_export.csv"
        loaded = load_any_survey_csv(q_path)
        self.assertEqual(loaded["platform"], "qualtrics")
        self.assertEqual(len(loaded["rows"]), 60)
        for col in ("StartDate", "EndDate", "Duration (in seconds)", "Finished", "Q_RecaptchaScore", "sg_token"):
            self.assertIn(col, loaded["headers"])
        res = inspect_survey_rows(
            loaded,
            outcome_col="Q1_choice",
            check_col="Q4_check",
            check_ans="검증 통과",
            check_alt="대체 확인 완료",
            pairs=[("Q5_likert", "Q6_pair_rev")],
            reverse_pair=True,
            likert_cols=["Q2_likert", "Q3_likert", "Q5_likert", "Q7_likert", "Q8_likert"],
        )
        self.assertEqual(res["complete_rows"], 60)
        self.assertEqual(res["tier_counts"].get("na_switch_audit"), 2)
        self.assertEqual(res["signal_totals"].get("token_invalid_crc"), 2)
        cat_rows = [r for r in res["sensitivity_rows"] if r["outcome_type"] == "categorical"]
        self.assertEqual(len(cat_rows), 3)


class InspectAndSensitivityTests(unittest.TestCase):
    def test_google_forms_inspect_sensitivity_and_exploratory_isolation(self) -> None:
        gf_path = EXAMPLES_DIR / "google_forms_sample_export.csv"
        loaded = load_any_survey_csv(gf_path)
        self.assertEqual(loaded["platform"], "google_forms")
        self.assertEqual(len(loaded["rows"]), 60)

        res = inspect_survey_rows(
            loaded,
            outcome_col="Q1_선호학습공간",
            check_col="Q4_주의력확인",
            check_ans="사전 안내 확인 완료",
            check_alt="접근성 대체 확인",
            pairs=[("Q5_개편시급", "Q6_개편불필요_역문항")],
            reverse_pair=True,
            likert_cols=["Q2_디지털지원", "Q3_환경몰입", "Q5_개편시급", "Q7_AI도구도움", "Q8_전반만족"],
            custom_anchors=["Q9_자유의견=없음"],
            custom_crosses=["Q9_자유의견=NONE:Q1_선호학습공간!=NA"],
            cohort_col="참여집단",
            exclude_cohorts=["외부패널"],
        )
        self.assertEqual(res["total_rows"], 60)
        self.assertEqual(res["tier_counts"].get("na_switch_audit"), 2)
        self.assertEqual(res["signal_totals"].get("token_invalid_crc"), 2)
        self.assertGreaterEqual(res["signal_totals"].get("cadence_flat", 0), 16)

        cat = [r for r in res["sensitivity_rows"] if r["analysis_scope"] == "core" and r["outcome_type"] == "categorical"]
        self.assertEqual(cat[0]["subset"], "전체 완료")
        self.assertTrue(cat[0]["top1_option"].startswith("A"))
        self.assertEqual(cat[1]["subset"], "검토 1+ 제외")
        self.assertTrue(cat[1]["top1_option"].startswith("B"))
        self.assertEqual(cat[1]["rank_flipped"], "true")

        lik = [r for r in res["sensitivity_rows"] if r["analysis_scope"] == "core" and r["outcome_col"] == "Q2_디지털지원"]
        self.assertEqual(len(lik), 3)
        delta = float(lik[1]["delta_mean"])
        self.assertGreater(delta, 0.5)
        self.assertNotEqual(lik[1]["cohens_d"], "")

        # Verify exploratory rules did NOT alter core sg_signals of clean human rows
        clean_excl_cohort = [
            r for r in res["annotated_rows"]
            if r["sg_review_tier"] == "clean" and r["sg_exploratory_flag"] == "1"
        ]
        self.assertGreater(len(clean_excl_cohort), 0)
        for row in clean_excl_cohort:
            self.assertEqual(row["sg_signal_count"], "0")
            self.assertEqual(row["sg_signals"], "")

        with tempfile.TemporaryDirectory() as tmp:
            paths = write_inspect_outputs(res, Path(tmp))
            self.assertTrue(paths["annotated"].exists())
            self.assertTrue(paths["sensitivity"].exists())
            self.assertTrue(paths["report"].exists())

            rep_text = paths["report"].read_text(encoding="utf-8")
            self.assertIn("[탐색용 사용자 기준 — 실증 승격 전 참고 전용]", rep_text)
            self.assertIn("2.4%", rep_text)
            self.assertIn("4.1%", rep_text)
            self.assertIn("7.2%", rep_text)
            self.assertIn("SurveyGuard-KR 프로토콜", rep_text)

            raw_ann = paths["annotated"].read_bytes()
            self.assertTrue(raw_ann.startswith(b"\xef\xbb\xbf"))


class BuildAndCliTests(unittest.TestCase):
    def test_build_standalone_and_pregate_html(self) -> None:
        q_csv = EXAMPLES_DIR / "student_survey_questions.csv"
        qs = load_questions_csv(q_csv)
        self.assertEqual(len(qs), 10)

        standalone = build_standalone_html(qs, title="대학원 학습공간 설문")
        self.assertIn("Content-Security-Policy", standalone)
        self.assertIn("default-src 'none'", standalone)
        self.assertIn('id="switch"', standalone)
        self.assertIn("crc16CcittFalse", standalone)
        self.assertIn("encodeSg2Token", standalone)

        pregate = build_pregate_html(
            "https://docs.google.com/forms/d/e/TESTFORM/viewform?usp=pp_url&entry.99={{SG_TOKEN}}",
            title="사전 게이트 테스트",
        )
        self.assertIn("Content-Security-Policy", pregate)
        self.assertIn('id="start-gate"', pregate)
        self.assertIn('id="gate-choice"', pregate)
        self.assertIn('id="go-form"', pregate)
        self.assertIn('id="generated-url"', pregate)
        self.assertIn("{{SG_TOKEN}}", pregate)

    def test_behavioral_honeypot_scoring_and_aria_hidden_builder(self) -> None:
        from surveyguard_cli import score_behavioral_honeypot_row

        headers = ["q_bogus", "q_hidden", "q_recall", "q_opt1", "q_opt2"]
        # 1. Earnest polite human writing long formal optional response MUST NOT flag
        earnest_row = {
            "q_bogus": "그런 드론 사업은 들어본 적이 없어서 잘 모르겠네요.",
            "q_hidden": "좌석이 넓어서 공부하기 편했습니다.",
            "q_recall": "기억 안 남",
            "q_opt1": "열람실 조명과 냉난방을 조금만 더 일정하게 관리해 주시면 이용이 훨씬 편리할 것 같습니다. 항상 고생이 많으십니다.",
            "q_opt2": "감사합니다.",
        }
        hp_human = score_behavioral_honeypot_row(
            earnest_row,
            headers=headers,
            aliases={},
            bogus_col="q_bogus",
            hidden_col="q_hidden",
            hidden_marker="점검코드:해솔7",
            recall_col="q_recall",
            recall_ans="정기간행물실",
            optional_cols=["q_opt1", "q_opt2"],
        )
        self.assertFalse(hp_human["flagged"])
        self.assertEqual(hp_human["high_spec_hits"], 0)

        # 2. Naive LLM fabricating critique on nonexistent premise + leaking hidden marker flags into review
        bot_row = {
            "q_bogus": "시범 운영 후 폐지될 때 이용 실적과 대체 서비스를 충분히 안내하지 않아 아쉬웠습니다.",
            "q_hidden": "시설이 쾌적했습니다. (점검코드:해솔7)",
            "q_recall": "정기간행물실",
            "q_opt1": "",
            "q_opt2": "",
        }
        hp_bot = score_behavioral_honeypot_row(
            bot_row,
            headers=headers,
            aliases={},
            bogus_col="q_bogus",
            hidden_col="q_hidden",
            hidden_marker="점검코드:해솔7",
            recall_col="q_recall",
            recall_ans="정기간행물실",
            optional_cols=["q_opt1", "q_opt2"],
        )
        self.assertTrue(hp_bot["flagged"])
        self.assertEqual(hp_bot["weighted_score"], 6)

        # 3. Standalone builder embeds aria-hidden="true" safely for honeypot_dom
        qs_hp = [
            {"id": "Q1", "type": "honeypot_dom", "question": "만족한 점", "options_raw": "", "ref": "점검코드:해솔7", "alt": ""},
            {"id": "Q2", "type": "optional_tail", "question": "추가 의견", "options_raw": "", "ref": "", "alt": ""},
        ]
        html_hp = build_standalone_html(qs_hp, title="행동미끼 테스트")
        self.assertIn('aria-hidden="true"', html_hp)
        self.assertIn("optional_tail", html_hp)

    def test_cohort_homogeneity_exploratory_flag_exempts_boilerplate_and_flags_copytype(self) -> None:
        loaded = {
            "platform": "standalone",
            "encoding": "utf-8",
            "headers": ["id", "outcome", "cohort", "q4", "q5"],
            "aliases": {},
            "meta": {},
            "rows": [
                {"id": "h1", "outcome": "A", "cohort": "campus", "q4": "없음", "q5": "잘 모르겠음"},
                {"id": "h2", "outcome": "A", "cohort": "campus", "q4": "없음", "q5": "잘 모르겠음"},
                {"id": "h3", "outcome": "A", "cohort": "campus", "q4": "없음", "q5": "잘 모르겠음"},
                {"id": "h4", "outcome": "A", "cohort": "campus", "q4": "창가 자리 햇살이 따뜻해서 좋았습니다", "q5": "드론 사업은 금시초문이라 모름"},
                {"id": "b1", "outcome": "B", "cohort": "panel", "q4": "자료실이 조용하고 깔끔해서 좋았음", "q5": "처음 들어봐서 잘 모르겠어요"},
                {"id": "b2", "outcome": "B", "cohort": "panel", "q4": "자료실이 조용하고 책이 많아서 좋았음", "q5": "처음 들어봐서 잘 모르겠어요"},
                {"id": "b3", "outcome": "B", "cohort": "panel", "q4": "자료실이 조용하고 쾌적해서 좋았음", "q5": "처음 들어봐서 잘 모르겠어요"},
            ],
        }
        res = inspect_survey_rows(
            loaded,
            outcome_col="outcome",
            cohort_col="cohort",
            homogeneity_cols=["q4", "q5"],
            homogeneity_threshold=0.28,
        )
        self.assertTrue(res["has_exploratory"])
        self.assertEqual(res["exploratory_flagged_count"], 3)
        by_id = {r["id"]: r for r in res["annotated_rows"]}
        for hid in ("h1", "h2", "h3", "h4"):
            self.assertEqual(by_id[hid]["sg_exploratory_flag"], "0")
            self.assertEqual(by_id[hid]["sg_review_tier"], "clean")
        for bid in ("b1", "b2", "b3"):
            self.assertEqual(by_id[bid]["sg_exploratory_flag"], "1")
            self.assertIn("cohort_homogeneity:", by_id[bid]["sg_exploratory_reason"])
            # Exploratory homogeneity must NEVER contaminate core sg_signal_count
            self.assertEqual(by_id[bid]["sg_signal_count"], "0")
        exp_cat = [r for r in res["sensitivity_rows"] if r["analysis_scope"] == "exploratory" and r["outcome_type"] == "categorical"]
        self.assertEqual(len(exp_cat), 1)
        self.assertEqual(exp_cat[0]["n"], 4)

    def test_cli_verify_token_and_build(self) -> None:
        valid_tok = encode_sg1_token(elapsed_ms=22000, min_screen_ms=1600, cv_screen_ms=0.25, pointer_moves=50)
        p_ok = subprocess.run(
            [sys.executable, "-B", str(CLI_PATH), "verify-token", valid_tok],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p_ok.returncode, 0)
        out_ok = json.loads(p_ok.stdout)
        self.assertTrue(out_ok["valid"])

        bad_tok = valid_tok[:-1] + ("a" if valid_tok[-1] != "a" else "b")
        p_bad = subprocess.run(
            [sys.executable, "-B", str(CLI_PATH), "verify-token", bad_tok],
            capture_output=True,
            text=True,
            check=False,
        )
        self.assertEqual(p_bad.returncode, 1)
        out_bad = json.loads(p_bad.stdout)
        self.assertFalse(out_bad["valid"])
        self.assertEqual(out_bad["reason"], "token_invalid_crc")

        with tempfile.TemporaryDirectory() as tmp:
            out_html = Path(tmp) / "pregate.html"
            p_bld = subprocess.run(
                [
                    sys.executable,
                    "-B",
                    str(CLI_PATH),
                    "build",
                    "--mode",
                    "pregate",
                    "--prefill-url",
                    "https://example.org/form?tok={{SG_TOKEN}}",
                    "--out",
                    str(out_html),
                ],
                capture_output=True,
                text=True,
                check=False,
            )
            self.assertEqual(p_bld.returncode, 0)
            self.assertTrue(out_html.exists())


if __name__ == "__main__":
    unittest.main()
