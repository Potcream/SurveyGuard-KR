"""Comprehensive unit and CLI tests for SurveyGuard-KR record-only OS-stratum baseline mode."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import subprocess
import sys
import tempfile
import unittest

TOOLKIT_DIR = Path(__file__).resolve().parent
CLI_PATH = TOOLKIT_DIR / "surveyguard_cli.py"
if str(TOOLKIT_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLKIT_DIR))

from surveyguard_cli import (  # noqa: E402
    _quantile_linear,
    _render_record_only_report_ko,
    _resolve_record_only_os_stratum,
    _round_half_up,
    clopper_pearson_zero_fp_u95_pct,
    encode_sg1_token,
    encode_sg2_token,
    load_any_survey_csv,
    record_only_baseline_report,
    write_record_only_outputs,
)

FORBIDDEN_VERDICT_TOKENS: tuple[str, ...] = (
    "sg_review_tier",
    "sg_risk_tier",
    "sg_signals",
    "sg_signal_count",
    "sg_honeypot_score",
    "high_priority_review",
    "합격",
    "탈락",
    "AI 판정",
    "봇 판정",
    "자동 배제",
    "flagged",
    "score",
)


def _assert_no_forbidden_words(testcase: unittest.TestCase, text: str, context: str) -> None:
    lowered = text.lower()
    for tok in FORBIDDEN_VERDICT_TOKENS:
        if tok.isascii():
            testcase.assertNotIn(tok.lower(), lowered, f"Forbidden token {tok!r} found in {context}")
        else:
            testcase.assertNotIn(tok, text, f"Forbidden token {tok!r} found in {context}")


def _make_loaded(rows: list[dict[str, str]], headers: list[str] | None = None, platform: str = "generic") -> dict:
    hdrs = headers or (list(rows[0].keys()) if rows else [])
    return {
        "platform": platform,
        "encoding": "utf-8",
        "headers": hdrs,
        "rows": rows,
        "aliases": {},
        "meta": {"token_col": None, "time_col": None, "start_col": None, "end_col": None},
    }


def _android_rows(n: int, bp_start: int = 120, step: int = 10) -> list[dict[str, str]]:
    return [
        {
            "Finished": "1",
            "os_stratum": "android_ime",
            "hangul_cnt": "10",
            "comp_update": str((bp_start + i * step) // 10),
            "ime_comp_bp": str(bp_start + i * step),
            "outcome": "A" if i % 2 == 0 else "B",
        }
        for i in range(n)
    ]


class RecordOnlyHelperTests(unittest.TestCase):
    def test_clopper_pearson_and_linear_quantile(self) -> None:
        self.assertIsNone(clopper_pearson_zero_fp_u95_pct(0))
        self.assertIsNone(clopper_pearson_zero_fp_u95_pct(-3))
        self.assertEqual(clopper_pearson_zero_fp_u95_pct(19), 14.587)
        self.assertEqual(clopper_pearson_zero_fp_u95_pct(58), 5.034)
        self.assertEqual(clopper_pearson_zero_fp_u95_pct(59), 4.951)

    def test_os_stratum_resolution_fallbacks(self) -> None:
        self.assertEqual(
            _resolve_record_only_os_stratum({"ua_ios_webkit": "1"}, ["ua_ios_webkit"], {}),
            "ios_webkit",
        )
        self.assertEqual(
            _resolve_record_only_os_stratum({"os_family": "Android Chrome"}, ["os_family"], {}),
            "android_ime",
        )
        self.assertEqual(
            _resolve_record_only_os_stratum({"platform_bucket": "macOS"}, ["platform_bucket"], {}),
            "desktop_ime",
        )
        self.assertEqual(
            _resolve_record_only_os_stratum({"os_stratum": "other_touch"}, ["os_stratum"], {}),
            "other_touch",
        )
        self.assertEqual(
            _resolve_record_only_os_stratum({"pointer_moves": "12"}, ["pointer_moves"], {}),
            "desktop_ime",
        )
        nontouch_sg2 = encode_sg2_token(elapsed_ms=10000, hangul_cnt=5, ime_comp_bp=150, touch_session=False)
        from surveyguard_cli import decode_sg_token
        self.assertEqual(
            _resolve_record_only_os_stratum({}, [], {}, tok_dec=decode_sg_token(nontouch_sg2)),
            "desktop_ime",
        )
        self.assertEqual(
            _resolve_record_only_os_stratum({}, [], {}),
            "unspecified_os",
        )

        self.assertIsNone(_quantile_linear([], 0.5))
        self.assertEqual(_quantile_linear([200.0], 0.05), 200.0)
        vals = [100.0, 200.0, 300.0, 400.0, 500.0]
        self.assertEqual(_quantile_linear(vals, 0.05), 120.0)
        self.assertEqual(_quantile_linear(vals, 0.25), 200.0)
        self.assertEqual(_quantile_linear(vals, 0.50), 300.0)
        self.assertEqual(_quantile_linear(vals, 0.75), 400.0)

    def test_calibration_tiers_across_sample_boundaries(self) -> None:
        # Marginal conformal (1/(n+1)) starts at n=19; Wilks Beta(1, 59) starts at n=59.
        cases = [
            (10, "WARMUP_DESCRIPTIVE", "기준선 부족", False, True),
            (18, "WARMUP_DESCRIPTIVE", "기준선 부족", False, True),
            (19, "EXPLORATORY_MONDRIAN", "기준선 부족 (탐색적 참고 구간)", False, False),
            (25, "EXPLORATORY_MONDRIAN", "기준선 부족 (탐색적 참고 구간)", False, False),
            (58, "EXPLORATORY_MONDRIAN", "기준선 부족 (탐색적 참고 구간)", False, False),
            (59, "WILKS95_CALIBRATED", "Wilks 기준 충족 (n>=59)", True, False),
            (60, "WILKS95_CALIBRATED", "Wilks 기준 충족 (n>=59)", True, False),
        ]
        for n, exp_tier, exp_status, exp_wilks, exp_q05_none in cases:
            res = record_only_baseline_report(_make_loaded(_android_rows(n)), outcome_col="outcome")
            by_s = {r["os_stratum"]: r for r in res["strata_rows"]}
            row = by_s["android_ime"]
            self.assertEqual(row["baseline_n_active_typing"], n)
            self.assertEqual(row["calibration_tier"], exp_tier)
            self.assertEqual(row["baseline_status"], exp_status)
            self.assertEqual(row["wilks_n59_met"], exp_wilks)
            if exp_q05_none:
                self.assertIsNone(row["baseline_q05"])
            else:
                self.assertIsNotNone(row["baseline_q05"])
            self.assertEqual(row["marginal_p_min"], round(1.0 / (n + 1), 5))

    def test_sg2_token_only_csv_counts_active_typing_without_comp_update_col(self) -> None:
        rows = []
        for idx in range(20):
            tok = encode_sg2_token(
                elapsed_ms=22000,
                min_screen_ms=1500,
                cv_screen_ms=0.25,
                pointer_moves=0,
                hangul_cnt=12,
                ime_comp_bp=180 + idx * 5,
                touch_session=True,
            )
            rows.append(
                {
                    "sg_token": tok,
                    "os_stratum": "android_ime",
                    "outcome": "A",
                }
            )
        loaded = _make_loaded(rows, headers=["sg_token", "os_stratum", "outcome"])
        loaded["meta"]["token_col"] = "sg_token"
        res = record_only_baseline_report(loaded, outcome_col="outcome")
        by_s = {r["os_stratum"]: r for r in res["strata_rows"]}
        self.assertEqual(by_s["android_ime"]["baseline_n_active_typing"], 20)
        self.assertEqual(by_s["android_ime"]["calibration_tier"], "EXPLORATORY_MONDRIAN")
        self.assertEqual(by_s["android_ime"]["baseline_min"], 180.0)


class RecordOnlySplitAndOrthogonalTests(unittest.TestCase):
    def test_missing_outcome_preserves_baseline(self):
        rows = _android_rows(4)
        for row, value in zip(rows, ["", "A", "A", "B"]):
            row["outcome"] = value
        result = record_only_baseline_report(_make_loaded(rows), baseline_n=2, outcome_col="outcome")
        self.assertEqual(result["complete_rows"], 4)
        self.assertEqual(result["followup_rows_n"], 2)
        self.assertEqual(int(result["sensitivity_rows"][0]["n"]), 3)
        self.assertEqual(result["sensitivity_rows"][0]["top1_top2_margin_pp"], "33.33")

    def test_baseline_n_split_and_followup_shift(self) -> None:
        base = _android_rows(20, bp_start=200, step=10)
        # 2 incomplete rows must not enter complete_rows or baseline_n
        incomplete = [
            {"Finished": "0", "os_stratum": "android_ime", "hangul_cnt": "10", "ime_comp_bp": "99", "outcome": "A"},
            {"Finished": "false", "os_stratum": "android_ime", "hangul_cnt": "10", "ime_comp_bp": "99", "outcome": ""},
        ]
        # Followup: 1 below Q05 (150 < 209.5) and 2 normal (300, 350)
        followup = [
            {"Finished": "1", "os_stratum": "android_ime", "hangul_cnt": "10", "comp_update": "15", "ime_comp_bp": "150", "outcome": "B"},
            {"Finished": "1", "os_stratum": "android_ime", "hangul_cnt": "10", "comp_update": "30", "ime_comp_bp": "300", "outcome": "A"},
            {"Finished": "1", "os_stratum": "android_ime", "hangul_cnt": "10", "comp_update": "35", "ime_comp_bp": "350", "outcome": "A"},
        ]
        loaded = _make_loaded(incomplete + base + followup)
        res = record_only_baseline_report(loaded, baseline_n=20, outcome_col="outcome")
        self.assertEqual(res["total_rows"], 25)
        self.assertEqual(res["complete_rows"], 23)
        self.assertEqual(res["baseline_rows_n"], 20)
        self.assertEqual(res["followup_rows_n"], 3)
        and_row = next(r for r in res["strata_rows"] if r["os_stratum"] == "android_ime")
        self.assertEqual(and_row["baseline_q05"], 209.5)
        self.assertEqual(and_row["baseline_q50"], 295.0)
        self.assertEqual(and_row["followup_q50"], 300.0)
        self.assertEqual(and_row["followup_below_baseline_q05_n"], 1)
        self.assertEqual(and_row["followup_below_baseline_q05_pct"], 33.33)
        self.assertEqual(and_row["followup_median_shift_bp"], 5.0)

    def test_baseline_until_split_and_validation_errors(self) -> None:
        rows = [
            {"EndDate": "2026-12-18 10:00:00", "os_stratum": "desktop_ime", "hangul_cnt": "10", "ime_comp_bp": "220", "outcome": "A"},
            {"EndDate": "2026-12-18T12:00:00+09:00", "os_stratum": "desktop_ime", "hangul_cnt": "10", "ime_comp_bp": "240", "outcome": "A"},
            {"EndDate": "2026-12-18 12:30:00", "os_stratum": "desktop_ime", "hangul_cnt": "10", "ime_comp_bp": "180", "outcome": "B"},
        ]
        loaded = _make_loaded(rows)
        loaded["meta"]["end_col"] = "EndDate"
        res = record_only_baseline_report(loaded, baseline_until="2026-12-18 12:00:00", outcome_col="outcome")
        self.assertEqual(res["split_mode"], "baseline_until")
        self.assertEqual(res["baseline_rows_n"], 2)
        self.assertEqual(res["followup_rows_n"], 1)

        with self.assertRaises(ValueError):
            record_only_baseline_report(loaded, baseline_n=1, baseline_until="2026-12-18 12:00:00")
        with self.assertRaises(ValueError):
            record_only_baseline_report(loaded, baseline_n=0)
        with self.assertRaises(ValueError):
            record_only_baseline_report(loaded, baseline_until="not-a-timestamp")
        no_ts_loaded = _make_loaded([{"os_stratum": "desktop_ime", "ime_comp_bp": "200"}])
        with self.assertRaises(ValueError):
            record_only_baseline_report(no_ts_loaded, baseline_until="2026-12-18 12:00:00")

    def test_orthogonal_channels_zero_exclusion_and_table_b(self) -> None:
        rows = []
        # 19 normal android baseline rows (marginal conformal n=19 -> Q05 = 199.0)
        for i in range(19):
            rows.append(
                {
                    "os_stratum": "android_ime",
                    "hangul_cnt": "10",
                    "comp_update": str(19 + i),
                    "ime_comp_bp": str(190 + i * 10),
                    "outcome": "A · 찬성" if i < 12 else "B · 반대",
                    "q_likert": "4 · 그렇다",
                    "review_col": "clean",
                }
            )
        # Orthogonal human rows: voice 0x800, chunk dictation, accessibility switch, kbd_session
        # Even with low ime_comp_bp=0, they MUST NOT be excluded in Table B!
        voice_tok = encode_sg2_token(
            elapsed_ms=20000,
            min_screen_ms=1200,
            cv_screen_ms=0.2,
            pointer_moves=0,
            hangul_cnt=12,
            ime_comp_bp=0,
            touch_session=True,
            voice_dictation=True,
        )
        switch_tok = encode_sg1_token(
            elapsed_ms=25000,
            min_screen_ms=1800,
            cv_screen_ms=0.3,
            pointer_moves=0,
            used_accessibility_switch=True,
        )
        rows.extend(
            [
                {
                    "os_stratum": "android_ime",
                    "sg_token": voice_tok,
                    "hangul_cnt": "12",
                    "ime_comp_bp": "0",
                    "outcome": "A · 찬성",
                    "q_likert": "5 · 매우 그렇다",
                    "review_col": "clean",
                },
                {
                    "os_stratum": "android_ime",
                    "chunk_dictation_candidate": "1",
                    "hangul_cnt": "10",
                    "ime_comp_bp": "0",
                    "outcome": "A · 찬성",
                    "q_likert": "5 · 매우 그렇다",
                    "review_col": "clean",
                },
                {
                    "os_stratum": "desktop_ime",
                    "sg_token": switch_tok,
                    "trusted_kbd_clicks": "6",
                    "hangul_cnt": "10",
                    "ime_comp_bp": "0",
                    "outcome": "A · 찬성",
                    "q_likert": "4 · 그렇다",
                    "review_col": "na_switch_audit",
                },
                {
                    "os_stratum": "ios_webkit",
                    "hangul_cnt": "10",
                    "keydown_total": "24",
                    "keydown_per_syl_bp": "240",
                    "outcome": "A · 찬성",
                    "q_likert": "4 · 그렇다",
                    "review_col": "정상",
                },
            ]
        )
        # Multi-channel observed rows (paste + env) and single-channel (below_q05 only)
        rows.extend(
            [
                {
                    "os_stratum": "android_ime",
                    "paste_count": "2",
                    "webdriver": "1",
                    "hangul_cnt": "10",
                    "ime_comp_bp": "0",
                    "outcome": "B · 반대",
                    "q_likert": "1 · 전혀 그렇지 않다",
                    "review_col": "manual_hold",
                },
                {
                    "os_stratum": "android_ime",
                    "hangul_cnt": "10",
                    "comp_update": "4",
                    "ime_comp_bp": "40",
                    "outcome": "B · 반대",
                    "q_likert": "2 · 그렇지 않다",
                    "review_col": "manual_hold",
                },
            ]
        )
        loaded = _make_loaded(rows)
        loaded["meta"]["token_col"] = "sg_token"
        res = record_only_baseline_report(
            loaded,
            outcome_col="outcome",
            likert_cols=["q_likert", "outcome"],
            review_col="review_col",
        )
        by_s = {r["os_stratum"]: r for r in res["strata_rows"]}
        self.assertEqual(by_s["android_ime"]["voice_0x800_n"], 1)
        self.assertEqual(by_s["android_ime"]["chunk_dictation_cand_n"], 1)
        self.assertEqual(by_s["android_ime"]["paste_or_bulk_n"], 1)
        self.assertEqual(by_s["desktop_ime"]["a11y_switch_or_kbd_n"], 1)
        self.assertEqual(by_s["ios_webkit"]["primary_metric"], "keydown_per_syl_bp")
        self.assertEqual(by_s["ios_webkit"]["baseline_n_active_typing"], 1)

        cat = [r for r in res["sensitivity_rows"] if r["outcome_type"] == "categorical"]
        self.assertEqual(len(cat), 4)
        self.assertEqual(cat[0]["n"], 25)
        # Only the paste+webdriver row has obs_overlap >= 2
        self.assertEqual(cat[1]["subset"], "복수 관찰 채널 중첩 제외 비교 (Excl. Multi-Channel)")
        self.assertEqual(cat[1]["n"], 24)
        self.assertEqual(cat[1]["excluded_n"], 1)
        # Voice/chunk/a11y/normal touch all stay in Excl. All Observed (23/25 retained; 0% orthogonal human exclusion)
        self.assertEqual(cat[2]["subset"], "전체 관찰 구간 제외 비교 (Excl. All Observed)")
        self.assertEqual(cat[2]["n"], 23)
        self.assertEqual(cat[2]["excluded_n"], 2)
        self.assertNotEqual(cat[2]["delta_top1_pp"], "")
        # Review col row
        self.assertEqual(cat[3]["subset"], "검토 열 제외 비교 (Excl. Review Col)")
        self.assertEqual(cat[3]["n"], 23)

        lik = [r for r in res["sensitivity_rows"] if r["outcome_type"] == "likert"]
        self.assertEqual(len(lik), 4)  # outcome duplicate skipped
        self.assertGreater(float(lik[2]["delta_mean"]), 0.0)


class RecordOnlyPrivacyAndCliTests(unittest.TestCase):
    def test_prohibited_raw_columns_ignored_and_rejected_when_explicit(self) -> None:
        secret_ua = "SECRET_UA_IPHONE_SENTINEL_18_2"
        secret_text = "SECRET_FREE_TEXT_SENTINEL_ROW"
        row = {
            "user_agent": secret_ua,
            "userAgent": secret_ua,
            "raw_ua": secret_ua,
            "ua": secret_ua,
            "answers": secret_text,
            "answers_json": secret_text,
            "payload_json": secret_text,
            "telemetry_json": secret_text,
            "click_positions_json": secret_text,
            "raw_text": secret_text,
            "open_text": secret_text,
            "touch_session": "1",
            "hangul_cnt": "10",
            "ime_comp_bp": "210",
            "outcome": "A",
        }
        # Never infer ios_webkit from user_agent="iPhone..." when touch_session=1 and os_stratum is absent
        inferred = _resolve_record_only_os_stratum(row, list(row.keys()), {})
        self.assertEqual(inferred, "unspecified_os")

        for bad_col in (
            "user_agent",
            "userAgent",
            "raw_ua",
            "ua",
            "answers",
            "answers_json",
            "payload_json",
            "telemetry_json",
            "click_positions_json",
            "raw_text",
        ):
            with self.assertRaises(ValueError):
                _resolve_record_only_os_stratum(row, list(row.keys()), {}, os_col=bad_col)
            with self.assertRaises(ValueError):
                record_only_baseline_report(_make_loaded([row]), outcome_col=bad_col)

        res = record_only_baseline_report(_make_loaded([row]), outcome_col="outcome")
        with tempfile.TemporaryDirectory() as tmp:
            paths = write_record_only_outputs(res, Path(tmp))
            blob = json.dumps(res, ensure_ascii=False)
            for p in paths.values():
                blob += "\n" + p.read_text(encoding="utf-8-sig")
            self.assertNotIn(secret_ua, blob)
            self.assertNotIn(secret_text, blob)
            _assert_no_forbidden_words(self, blob, "privacy decoy outputs")

    def test_cp949_qualtrics_cli_outputs_and_zero_verdict_wording(self) -> None:
        with tempfile.TemporaryDirectory() as tmp:
            tmp_dir = Path(tmp)

            # 1. CP949 CSV via CLI subprocess
            cp_csv = tmp_dir / "naver_cp949.csv"
            with cp_csv.open("w", encoding="cp949", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["제출시간", "os_stratum", "hangul_cnt", "comp_update", "만족도", "user_agent", "raw_text"])
                for i in range(20):
                    writer.writerow(
                        [
                            f"2026-12-18 10:{i:02d}:00",
                            "android_ime",
                            "10",
                            str(20 + i),
                            "4 · 그렇다" if i % 2 == 0 else "5 · 매우 그렇다",
                            "Mozilla/5.0 SENTINEL_UA",
                            "자유의견 원문 SENTINEL_TEXT",
                        ]
                    )

            out_dir = tmp_dir / "out_cp949"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-B",
                    str(CLI_PATH),
                    "record-only",
                    str(cp_csv),
                    "--baseline-n",
                    "19",
                    "--outcome",
                    "만족도",
                    "--likert",
                    "만족도",
                    "--out-dir",
                    str(out_dir),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertEqual(proc.returncode, 0, proc.stderr)
            summary = json.loads(proc.stdout)
            self.assertEqual(summary["mode"], "record-only")
            self.assertEqual(summary["encoding"], "cp949")
            self.assertEqual(summary["baseline_rows"], 19)
            self.assertEqual(summary["followup_rows"], 1)

            strata_csv = out_dir / "record_only_strata.csv"
            sens_csv = out_dir / "record_only_sensitivity.csv"
            rep_md = out_dir / "record_only_report_ko.md"
            self.assertTrue(strata_csv.read_bytes().startswith(b"\xef\xbb\xbf"))
            self.assertTrue(sens_csv.read_bytes().startswith(b"\xef\xbb\xbf"))
            rep_bytes = rep_md.read_bytes()
            self.assertFalse(rep_bytes.startswith(b"\xef\xbb\xbf"))
            rep_text = rep_bytes.decode("utf-8")
            self.assertIn("기록만(Record-Only) OS 층 기준선 보고서", rep_text)

            combined = proc.stdout + "\n" + strata_csv.read_text(encoding="utf-8-sig") + "\n" + sens_csv.read_text(encoding="utf-8-sig") + "\n" + rep_text
            self.assertNotIn("SENTINEL_UA", combined)
            self.assertNotIn("SENTINEL_TEXT", combined)
            _assert_no_forbidden_words(self, combined, "CLI CP949 outputs")

            # 2. Qualtrics 3-row header CSV
            q_csv = tmp_dir / "qualtrics_3row.csv"
            with q_csv.open("w", encoding="utf-8-sig", newline="") as fh:
                writer = csv.writer(fh)
                writer.writerow(["StartDate", "EndDate", "Finished", "os_stratum", "hangul_cnt", "keydown_total", "Q1_choice"])
                writer.writerow(["Start Date", "End Date", "Finished", "OS Stratum", "Hangul", "Keydown", "Primary Choice"])
                writer.writerow(['{"ImportId":"startDate"}', '{"ImportId":"endDate"}', '{"ImportId":"finished"}', '{"ImportId":"os"}', '{"ImportId":"hc"}', '{"ImportId":"kd"}', '{"ImportId":"QID1"}'])
                for i in range(5):
                    writer.writerow(["2026-12-18 09:00:00", f"2026-12-18 09:0{i}:10", "1", "ios_webkit", "10", str(22 + i), "옵션 A"])
                writer.writerow(["2026-12-18 09:10:00", "2026-12-18 09:11:00", "1", "other_touch", "10", "20", "옵션 B"])

            loaded_q = load_any_survey_csv(q_csv)
            self.assertEqual(loaded_q["platform"], "qualtrics")
            res_q = record_only_baseline_report(loaded_q, outcome_col="Q1_choice")
            strata_names = [r["os_stratum"] for r in res_q["strata_rows"]]
            self.assertEqual(strata_names, ["ios_webkit", "android_ime", "desktop_ime", "other_touch"])
            ios_row = res_q["strata_rows"][0]
            self.assertEqual(ios_row["primary_metric"], "keydown_per_syl_bp")
            self.assertEqual(ios_row["baseline_n_active_typing"], 5)
            self.assertEqual(ios_row["baseline_q50"], 240.0)

    def test_free_text_and_variant_ua_outcomes_rejected_with_zero_leak(self) -> None:
        examples_dir = TOOLKIT_DIR / "examples"
        gf_csv = examples_dir / "google_forms_sample_export.csv"
        ql_csv = examples_dir / "qualtrics_sample_export.csv"

        # 1. Exact Verifier repro: CLI exits non-zero, zero files written, zero leaked sentences
        with tempfile.TemporaryDirectory() as tmp:
            out_dir = Path(tmp) / "gf_rejected_out"
            proc = subprocess.run(
                [
                    sys.executable,
                    "-X",
                    "utf8",
                    "-B",
                    str(CLI_PATH),
                    "record-only",
                    str(gf_csv),
                    "--outcome",
                    "Q9_자유의견",
                    "--out-dir",
                    str(out_dir),
                ],
                capture_output=True,
                text=True,
                encoding="utf-8",
                check=False,
            )
            self.assertNotEqual(proc.returncode, 0)
            self.assertEqual(proc.returncode, 2)
            self.assertIn("ERROR:", proc.stderr)
            self.assertFalse(out_dir.exists())
            self.assertNotIn("학습공간 콘센트 증설을 희망합니다.", proc.stdout + proc.stderr)

        # 2. Plain-named Q9 rejected for prose, >40 chars, >20 unique, >50% ratio (n>=10), raw UA
        prose_rows = [
            {"os_stratum": "android_ime", "hangul_cnt": "10", "ime_comp_bp": "200", "Q9": "이 문장은 열 글자 이상입니다."},
            {"os_stratum": "android_ime", "hangul_cnt": "10", "ime_comp_bp": "210", "Q9": "없음"},
        ]
        with self.assertRaises(ValueError):
            record_only_baseline_report(_make_loaded(prose_rows), outcome_col="Q9")

        long_rows = [
            {"os_stratum": "android_ime", "hangul_cnt": "10", "ime_comp_bp": "200", "Q9": "가" * 41},
        ]
        with self.assertRaises(ValueError):
            record_only_baseline_report(_make_loaded(long_rows), outcome_col="Q9")

        # 45 rows with 21 unique values (ratio = 21/45 = 0.467 <= 0.50 -> tests >20 unique guard)
        many_unique_rows = [
            {"os_stratum": "android_ime", "hangul_cnt": "10", "ime_comp_bp": "200", "Q9": f"코드{i % 21:02d}"}
            for i in range(45)
        ]
        with self.assertRaises(ValueError):
            record_only_baseline_report(_make_loaded(many_unique_rows), outcome_col="Q9")

        # 10 rows with 6 unique values (ratio = 0.60 > 0.50 -> tests >50% ratio guard)
        high_ratio_rows = [
            {"os_stratum": "android_ime", "hangul_cnt": "10", "ime_comp_bp": "200", "Q9": f"항목{i % 6}"}
            for i in range(10)
        ]
        with self.assertRaises(ValueError):
            record_only_baseline_report(_make_loaded(high_ratio_rows), outcome_col="Q9")

        raw_ua_rows = [
            {
                "os_stratum": "android_ime",
                "hangul_cnt": "10",
                "ime_comp_bp": "200",
                "Q9": "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X)",
            }
        ]
        with self.assertRaises(ValueError):
            record_only_baseline_report(_make_loaded(raw_ua_rows), outcome_col="Q9")

        # 3. Variant UA headers blocked explicitly & ignored on auto-detect, while ua_ios_webkit / ua_headless pass
        variant_ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X)"
        for bad_hdr in ("User Agent", "user-agent", "USER_AGENT", "Q11_User_Agent"):
            v_row = {
                bad_hdr: variant_ua,
                "touch_session": "1",
                "hangul_cnt": "10",
                "ime_comp_bp": "210",
                "outcome": "A",
                "review_col": "clean",
            }
            self.assertEqual(_resolve_record_only_os_stratum(v_row, list(v_row.keys()), {}), "unspecified_os")
            with self.assertRaises(ValueError):
                _resolve_record_only_os_stratum(v_row, list(v_row.keys()), {}, os_col=bad_hdr)
            with self.assertRaises(ValueError):
                record_only_baseline_report(_make_loaded([v_row]), outcome_col=bad_hdr)
            with self.assertRaises(ValueError):
                record_only_baseline_report(_make_loaded([v_row]), os_col=bad_hdr)
            with self.assertRaises(ValueError):
                record_only_baseline_report(_make_loaded([v_row]), review_col=bad_hdr)

        allowed_ua_row = {
            "ua_ios_webkit": "1",
            "ua_headless": "1",
            "hangul_cnt": "10",
            "keydown_per_syl_bp": "230",
            "outcome": "A",
        }
        res_allowed = record_only_baseline_report(_make_loaded([allowed_ua_row]), outcome_col="outcome")
        ios_r = next(r for r in res_allowed["strata_rows"] if r["os_stratum"] == "ios_webkit")
        self.assertEqual(ios_r["baseline_n_active_typing"], 1)
        self.assertEqual(res_allowed["sensitivity_rows"][1]["excluded_n"], 0)
        self.assertEqual(res_allowed["sensitivity_rows"][2]["excluded_n"], 1)

        # 4. Legitimate choice & Likert columns in bundled examples pass cleanly
        gf_loaded = load_any_survey_csv(gf_csv)
        gf_res = record_only_baseline_report(gf_loaded, outcome_col="Q1_선호학습공간", likert_cols=["Q2_디지털지원"])
        self.assertGreater(len(gf_res["sensitivity_rows"]), 0)

        ql_loaded = load_any_survey_csv(ql_csv)
        ql_res = record_only_baseline_report(ql_loaded, outcome_col="Q1_choice", likert_cols=["Q2_likert"])
        self.assertGreater(len(ql_res["sensitivity_rows"]), 0)

    def test_round_half_up_boundary_and_baseline_until_unparsed_count(self) -> None:
        # 32-row categorical: 100 * 1 / 32 = 3.125 -> 3.13
        rows_32 = [
            {
                "os_stratum": "android_ime",
                "hangul_cnt": "10",
                "ime_comp_bp": "200",
                "outcome": "Rare" if i == 0 else "Common",
            }
            for i in range(32)
        ]
        res_32 = record_only_baseline_report(_make_loaded(rows_32), outcome_col="outcome")
        cat_all = res_32["sensitivity_rows"][0]
        self.assertEqual(cat_all["top2_pct"], "3.13")
        shares = json.loads(cat_all["option_shares_json"])
        self.assertEqual(shares["Rare"], 3.13)

        # Type-7 quantile .xx5 boundary and negative half-up
        self.assertEqual(_quantile_linear([100.0, 100.01], 0.5), 100.01)
        self.assertEqual(_quantile_linear([100.0, 100.03], 0.25), 100.01)
        self.assertEqual(_round_half_up(-3.125, 2), -3.13)
        self.assertEqual(_round_half_up(-0.00001, 4), 0.0)

        # baseline_until with 2 unparseable timestamps stays in baseline and increments baseline_until_unparsed_n
        ts_rows = [
            {"EndDate": "2026-12-18 10:00:00", "os_stratum": "desktop_ime", "hangul_cnt": "10", "ime_comp_bp": "210", "outcome": "A"},
            {"EndDate": "not-a-date-1", "os_stratum": "desktop_ime", "hangul_cnt": "10", "ime_comp_bp": "220", "outcome": "A"},
            {"EndDate": "bad-ts-2", "os_stratum": "desktop_ime", "hangul_cnt": "10", "ime_comp_bp": "230", "outcome": "B"},
            {"EndDate": "2026-12-18 14:00:00", "os_stratum": "desktop_ime", "hangul_cnt": "10", "ime_comp_bp": "190", "outcome": "B"},
        ]
        loaded_ts = _make_loaded(ts_rows)
        loaded_ts["meta"]["end_col"] = "EndDate"
        res_ts = record_only_baseline_report(loaded_ts, baseline_until="2026-12-18 12:00:00", outcome_col="outcome")
        self.assertEqual(res_ts["baseline_until_unparsed_n"], 2)
        self.assertEqual(res_ts["baseline_rows_n"], 3)
        self.assertEqual(res_ts["followup_rows_n"], 1)
        rep_md = _render_record_only_report_ko(res_ts)
        self.assertIn("타임스탬프 파싱 실패 `2건` 기준선 포함", rep_md)
        self.assertIn("약 5%가 정의상 제외 비교 대상에 포함", rep_md)
        self.assertIn("differencing", rep_md)
        _assert_no_forbidden_words(self, rep_md, "unparsed timestamp report")


if __name__ == "__main__":
    unittest.main()
