"""Unit tests for SurveyGuard-KR Zero-PII Korean IME & Voice calibration analyzer."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import tempfile
import unittest

TOOLKIT_DIR = Path(__file__).resolve().parent
if str(TOOLKIT_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLKIT_DIR))

from analyze_ime_harness import (  # noqa: E402
    load_harness_records,
    sanitize_cohort_json_payload,
    score_harness_row,
    summarize_harness_records,
    write_harness_outputs,
)
from surveyguard_cli import encode_sg2_token  # noqa: E402


class ImeHarnessAnalyzerTests(unittest.TestCase):
    def test_sanitizes_cohort_v1_json_and_strips_raw_text_and_ua(self) -> None:
        secret_q1 = "민감원문테스트김치찌개제육볶음"
        secret_ua = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) SecretTokenXYZ/9.9"
        cohort_payload = {
            "schema": "human-cohort-sample/v1",
            "durationMs": 31200,
            "touch_device": True,
            "user_agent": secret_ua,
            "device": {"userAgent": secret_ua, "touch": True},
            "answers": {
                "q1": secret_q1,
                "q2": "여섯 일곱 여덟 아홉 열 복사테스트",
                "q3": "가을 하늘이 맑아서 산책하기 좋아요",
            },
            "metrics": {
                "q1": {
                    "hangulSyllables": 15,
                    "compositionUpdateCount": 0,
                    "keydownCount": 51,
                    "inputCount": 42,
                    "pasteCount": 0,
                    "insertFromPasteCount": 0,
                    "dictationTrustedCount": 0,
                },
                "q2": {
                    "hangulSyllables": 12,
                    "compositionUpdateCount": 0,
                    "keydownCount": 0,
                    "inputCount": 1,
                    "pasteCount": 0,
                    "insertFromPasteCount": 0,
                    "dictationTrustedCount": 0,
                },
                "q3": {
                    "hangulSyllables": 14,
                    "compositionUpdateCount": 0,
                    "keydownCount": 7,
                    "inputCount": 3,
                    "pasteCount": 0,
                    "insertFromPasteCount": 0,
                    "dictationTrustedCount": 0,
                },
            },
        }
        san = sanitize_cohort_json_payload(cohort_payload, source_label="sample-ios")
        serialized = json.dumps(san, ensure_ascii=False)
        self.assertNotIn(secret_q1, serialized)
        self.assertNotIn("김치찌개", serialized)
        self.assertNotIn("SecretTokenXYZ", serialized)
        self.assertEqual(san["platform_bucket"], "ios_webkit")
        self.assertEqual(san["ua_ios_webkit"], 1)
        self.assertEqual(san["t1_keydown_per_syl_bp"], 340)
        self.assertEqual(san["t3_bulk_no_kd"], 1)
        self.assertEqual(san["t2_chunk_dictation_candidates"], 1)

        with tempfile.TemporaryDirectory() as td:
            in_p = Path(td) / "cohort_sample.json"
            in_p.write_text(json.dumps(cohort_payload, ensure_ascii=False), encoding="utf-8")
            loaded = load_harness_records([in_p])
            res = summarize_harness_records(loaded, promotion_min_n=30)
            out_dir = Path(td) / "out"
            paths = write_harness_outputs(res, out_dir)
            for out_file in paths.values():
                content = out_file.read_text(encoding="utf-8")
                self.assertNotIn("김치찌개", content)
                self.assertNotIn("SecretTokenXYZ", content)
                self.assertNotIn("Mozilla/5.0", content)

            srow = res["stratum_summary"][0]
            self.assertEqual(srow["promotion_gate_status"], "HOLD_NEEDS_29_MORE")
            self.assertEqual(srow["t1_sg20_fpr_pct"], 100.0)
            self.assertEqual(srow["t1_sg21_cand_fpr_pct"], 0.0)
            self.assertEqual(srow["t3_paste_sg20_catch_pct"], 100.0)
            self.assertEqual(srow["t3_paste_sg21_cand_catch_pct"], 100.0)

    def test_distinguishes_ios_jamo_moakey_clipboard_panel_and_trusted_voice(self) -> None:
        tok_ok = encode_sg2_token(
            elapsed_ms=26000,
            min_screen_ms=2200,
            cv_screen_ms=0.28,
            pointer_moves=0,
            hangul_cnt=20,
            ime_comp_bp=0,
            hover_ms_med=0,
            centroid_px_ds=82,
            touch_session=True,
            ime_bypass=True,
        )
        ios_row = {
            "session_id": "hm-ios-1",
            "platform_bucket": "ios_webkit",
            "kbd_layout": "나랏글",
            "ua_ios_webkit": "1",
            "touch_session": "1",
            "session_sg2_token": tok_ok,
            "t1_hangul_cnt": "16",
            "t1_ime_comp_bp": "0",
            "t1_keydown_total": "52",
            "t1_keydown_per_syl_bp": "325",
            "t1_input_events": "40",
            "t1_paste_events": "0",
            "t1_beforeinput_paste": "0",
            "t1_bulk_no_kd": "0",
            "t1_voice_dictation_sg2": "0",
            "t2_skipped": "0",
            "t2_hangul_cnt": "12",
            "t2_ime_comp_bp": "0",
            "t2_keydown_total": "0",
            "t2_keydown_per_syl_bp": "0",
            "t2_input_events": "2",
            "t2_beforeinput_dictation_trusted": "1",
            "t2_paste_events": "0",
            "t2_beforeinput_paste": "0",
            "t2_bulk_no_kd": "0",
            "t2_voice_dictation_sg2": "1",
            "t2_chunk_dictation_candidates": "1",
            "t3_hangul_cnt": "12",
            "t3_ime_comp_bp": "0",
            "t3_keydown_total": "0",
            "t3_keydown_per_syl_bp": "0",
            "t3_input_events": "1",
            "t3_beforeinput_dictation_trusted": "0",
            "t3_paste_events": "0",
            "t3_beforeinput_paste": "0",
            "t3_bulk_no_kd": "1",
            "t3_voice_dictation_sg2": "0",
        }
        moakey_row = {
            **ios_row,
            "session_id": "hm-moa-1",
            "platform_bucket": "android_browser",
            "kbd_layout": "모아키",
            "ua_ios_webkit": "0",
            "t1_ime_comp_bp": "114",
            "t1_keydown_per_syl_bp": "105",
        }
        sc_ios = score_harness_row(ios_row)
        sc_moa = score_harness_row(moakey_row)
        self.assertEqual(sc_ios["session_token_status"], "valid")
        self.assertEqual(sc_ios["t1_sg20_flagged"], 1)
        self.assertEqual(sc_ios["t1_sg21_cand_flagged"], 0)
        self.assertEqual(sc_ios["t1_ios_jamo_direct_ok"], 1)
        self.assertEqual(sc_ios["t2_voice_0x800"], 1)
        self.assertEqual(sc_ios["t2_sg21_cand_flagged"], 0)
        self.assertEqual(sc_ios["t3_bulk_no_kd"], 1)
        self.assertEqual(sc_ios["t3_sg21_cand_caught"], 1)
        self.assertEqual(sc_moa["t1_sg21_cand_flagged"], 0)

    def test_load_harness_records_expands_directory(self) -> None:
        tok = encode_sg2_token(
            elapsed_ms=22000,
            min_screen_ms=1800,
            cv_screen_ms=0.22,
            pointer_moves=0,
            hangul_cnt=12,
            ime_comp_bp=0,
            hover_ms_med=0,
            centroid_px_ds=65,
            touch_session=True,
            ime_bypass=True,
        )
        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            csv_p = d / "sample_ios.csv"
            csv_p.write_text(
                "\ufeffsession_id,platform_bucket,kbd_layout,ua_ios_webkit,touch_session,session_sg2_token,"
                "t1_hangul_cnt,t1_ime_comp_bp,t1_keydown_total,t1_keydown_per_syl_bp,t1_input_events,"
                "t1_paste_events,t1_beforeinput_paste,t1_bulk_no_kd,t1_voice_dictation_sg2,t2_skipped\n"
                f"hm-dir-1,ios_webkit,2벌식,1,1,{tok},12,0,36,300,34,0,0,0,0,1\n",
                encoding="utf-8",
            )
            recs = load_harness_records([d])
            self.assertEqual(len(recs), 1)
            self.assertEqual(recs[0]["session_id"], "hm-dir-1")
            res = summarize_harness_records(recs, promotion_min_n=30)
            self.assertEqual(res["total_records"], 1)
            self.assertEqual(res["stratum_summary"][0]["t1_sg21_cand_fpr_pct"], 0.0)

    def test_loads_google_sheets_payload_and_legacy_telemetry_csv_with_multiline_zero_pii(self) -> None:
        secret_tok = "tok_secret_999"
        secret_ua_android = "Mozilla/5.0 (Linux; Android 15; SecretDevice77) KAKAOTALK"
        secret_ua_ios = "Mozilla/5.0 (iPhone; CPU iPhone OS 18_2 like Mac OS X) KAKAOTALK"
        secret_text = "비밀음식원문ABC"

        sheet2_rows = [
            {
                "received_at": "2026-12-16T13:28:20.506Z",
                "source": "selftest",
                "duration_ms": "1",
                "touch_device": "FALSE",
                "payload_json": json.dumps(
                    {"source": "selftest", "answers": {"q1": "테스트", "q6": "2벌식"}, "metrics": {"q1": {"hangulSyllables": 3}}},
                    ensure_ascii=False,
                ),
            },
            {
                "received_at": "2026-12-17T04:31:44.690Z",
                "source": "friend",
                "duration_ms": "108975",
                "touch_device": "TRUE",
                "payload_json": json.dumps(
                    {
                        "token": secret_tok,
                        "source": "friend",
                        "durationMs": 108975,
                        "touch_device": True,
                        "user_agent": secret_ua_android,
                        "answers": {"q1": f"첫줄\n{secret_text}", "q2": "복사", "q3": "가을", "q6": "천지인"},
                        "metrics": {
                            "q1": {"hangulSyllables": 17, "compositionUpdateCount": 69, "keydownCount": 78, "inputCount": 72},
                            "q2": {"hangulSyllables": 18, "compositionUpdateCount": 0, "keydownCount": 1, "inputCount": 1, "pasteCount": 0},
                            "q3": {"hangulSyllables": 49, "compositionUpdateCount": 315, "keydownCount": 344, "inputCount": 344},
                        },
                    },
                    ensure_ascii=False,
                ),
            },
            {
                "received_at": "2026-12-17T08:16:31.707Z",
                "source": "friend",
                "duration_ms": "142301",
                "touch_device": "TRUE",
                "payload_json": json.dumps(
                    {
                        "token": secret_tok,
                        "source": "friend",
                        "touch_device": True,
                        "user_agent": secret_ua_ios,
                        "answers": {"q1": secret_text, "q2": "복사", "q3": "음성\n둘째줄", "q6": "알 수 없는 키보드"},
                        "metrics": {
                            "q1": {"hangulSyllables": 14, "compositionUpdateCount": 0, "keydownCount": 59, "inputCount": 95},
                            "q2": {"hangulSyllables": 18, "compositionUpdateCount": 0, "keydownCount": 0, "inputCount": 1, "pasteCount": 1},
                            "q3": {"hangulSyllables": 9, "compositionUpdateCount": 0, "keydownCount": 0, "inputCount": 12, "pasteCount": 0, "dictationTrustedCount": 0},
                        },
                    },
                    ensure_ascii=False,
                ),
            },
        ]

        sheet1_rows = [
            {
                "received_at": "2026-12-16T04:09:15.308Z",
                "touch_device": "FALSE",
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "answers_json": json.dumps({"q1": "테스트", "q6": "2벌식"}, ensure_ascii=False),
                "telemetry_json": json.dumps(
                    {
                        "q1": {"hangulSyllables": 0, "inputCount": 0},
                        "q2": {"hangulSyllables": 0, "inputCount": 0},
                        "q3": {"hangulSyllables": 0, "inputCount": 0},
                    }
                ),
            },
            {
                "received_at": "2026-12-16T06:34:12.201Z",
                "touch_device": "FALSE",
                "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)",
                "answers_json": json.dumps({"q1": f"둘째줄\n{secret_text}", "q6": "2벌식"}, ensure_ascii=False),
                "telemetry_json": json.dumps(
                    {
                        "q1": {"hangulSyllables": 15, "compositionUpdateCount": 54, "keydownCount": 54, "inputCount": 54},
                        "q2": {"hangulSyllables": 18, "compositionUpdateCount": 0, "keydownCount": 0, "inputCount": 1, "pasteCount": 1},
                        "q3": {"hangulSyllables": 10, "compositionUpdateCount": 36, "keydownCount": 36, "inputCount": 36},
                    }
                ),
            },
        ]

        with tempfile.TemporaryDirectory() as td:
            d = Path(td)
            p2 = d / "sheet2.csv"
            with p2.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(sheet2_rows[0].keys()))
                w.writeheader()
                w.writerows(sheet2_rows)

            p1 = d / "sheet1.csv"
            with p1.open("w", encoding="utf-8-sig", newline="") as fh:
                w = csv.DictWriter(fh, fieldnames=list(sheet1_rows[0].keys()))
                w.writeheader()
                w.writerows(sheet1_rows)

            recs = load_harness_records([p2, p1])
            self.assertEqual(len(recs), 3)
            self.assertEqual([r["kbd_layout"] for r in recs], ["천지인", "cohort_unspecified", "2벌식"])
            self.assertEqual(recs[0]["t3_bulk_no_kd"], 1)
            self.assertEqual(recs[1]["t2_chunk_dictation_candidates"], 1)

            # COH-R30b default K=2 catches kd=1..2 bulk_no_kd, skips kd=3, and exempts trusted 0x800 dictation
            s_kd2 = sanitize_cohort_json_payload(
                {
                    "source": "friend",
                    "touch_device": True,
                    "metrics": {
                        "q1": {"hangulSyllables": 10, "compositionUpdateCount": 30, "keydownCount": 30, "inputCount": 30},
                        "q2": {"hangulSyllables": 10, "compositionUpdateCount": 0, "keydownCount": 2, "inputCount": 1, "pasteCount": 0, "dictationTrustedCount": 0},
                        "q3": {"hangulSyllables": 10, "compositionUpdateCount": 0, "keydownCount": 2, "inputCount": 1, "pasteCount": 0, "dictationTrustedCount": 1},
                    },
                },
                source_label="synthetic-kd2-0x800",
            )
            self.assertEqual(s_kd2["t3_bulk_no_kd"], 1)
            self.assertEqual(s_kd2["t2_bulk_no_kd"], 0)
            sc_kd2 = score_harness_row(s_kd2)
            self.assertEqual(sc_kd2["t3_bulk_no_kd"], 1)
            self.assertEqual(sc_kd2["t2_sg21_cand_flagged"], 0)

            s_kd3 = sanitize_cohort_json_payload(
                {
                    "source": "friend",
                    "touch_device": True,
                    "metrics": {
                        "q1": {"hangulSyllables": 10, "compositionUpdateCount": 30, "keydownCount": 30, "inputCount": 30},
                        "q2": {"hangulSyllables": 10, "compositionUpdateCount": 0, "keydownCount": 3, "inputCount": 1, "pasteCount": 0, "dictationTrustedCount": 0},
                        "q3": {"hangulSyllables": 10, "compositionUpdateCount": 0, "keydownCount": 30, "inputCount": 30, "pasteCount": 0},
                    },
                },
                source_label="synthetic-kd3",
            )
            self.assertEqual(s_kd3["t3_bulk_no_kd"], 0)

            res = summarize_harness_records(recs, promotion_min_n=30)
            out_dir = d / "out"
            paths = write_harness_outputs(res, out_dir)
            for out_file in paths.values():
                content = out_file.read_text(encoding="utf-8")
                self.assertNotIn(secret_tok, content)
                self.assertNotIn("SecretDevice77", content)
                self.assertNotIn("Mozilla/5.0", content)
                self.assertNotIn(secret_text, content)


if __name__ == "__main__":
    unittest.main()
