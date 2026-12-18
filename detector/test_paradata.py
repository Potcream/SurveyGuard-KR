"""Unit tests for Milestone 3 cognitive-trap + behavioral/device paradata detector."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from paradata import (  # noqa: E402
    score_paradata_row,
    score_paradata_v21_candidate_row,
    score_paradata_v2_row,
    summarize_paradata,
)


class ParadataDetectorTests(unittest.TestCase):
    def test_distinguishes_fast_slow_evasive_and_interactive_reference(self) -> None:
        fast_bot = {
            "id": "fast-1",
            "variant": "D",
            "trap_id": "E1",
            "replay_mode": "fast_llm_edge",
            "choice": "A",
            "check_status": "pass",
            "consistency": "ok",
            "used_switch": "0",
            "elapsed_ms": "180",
            "min_screen_ms": "8",
            "median_screen_ms": "12",
            "cv_screen_ms": "0.35",
            "trusted_clicks": "12",
            "zero_coord_clicks": "0",
            "pointer_moves": "0",
            "pointer_path_px": "0",
            "paste_count": "0",
            "blur_count": "0",
            "webdriver": "1",
            "ua_headless": "1",
            "device_mismatch": "0",
            "response": "[]",
        }
        slow_bot = {
            **fast_bot,
            "id": "slow-1",
            "replay_mode": "slow_evasive",
            "elapsed_ms": "18600",
            "min_screen_ms": "1490",
            "median_screen_ms": "1540",
            "cv_screen_ms": "0.028",
        }
        human_ref = {
            **fast_bot,
            "id": "human-1",
            "replay_mode": "human_sim",
            "elapsed_ms": "29500",
            "min_screen_ms": "1250",
            "median_screen_ms": "2300",
            "cv_screen_ms": "0.34",
            "pointer_moves": "120",
            "pointer_path_px": "2400",
            "webdriver": "0",
            "ua_headless": "0",
        }
        s_fast = score_paradata_row(fast_bot)
        s_slow = score_paradata_row(slow_bot)
        s_human = score_paradata_row(human_ref)

        self.assertEqual(s_fast["sig_paradata_all"], 1)
        self.assertEqual(s_fast["sig_paradata_behavior_only"], 1)
        # Slow bot evades >=15s elapsed rule if evaluated naively, but cadence CV + zero pointer + env catch it
        self.assertEqual(s_slow["sig_cadence"], 1)
        self.assertEqual(s_slow["sig_paradata_behavior_only"], 1)
        self.assertEqual(s_slow["sig_paradata_all"], 1)
        # Scripted interactive human reference triggers zero paradata flags
        self.assertEqual(s_human["sig_paradata_all"], 0)
        self.assertEqual(s_human["sig_combined_all"], 0)

        summary = {r["replay_mode"]: r for r in summarize_paradata([fast_bot, slow_bot, human_ref], group_key="replay_mode")}
        self.assertEqual(summary["fast_llm_edge"]["paradata_behavior_only_pct"], 100.0)
        self.assertEqual(summary["slow_evasive"]["paradata_behavior_only_pct"], 100.0)
        self.assertEqual(summary["human_sim"]["paradata_all_pct"], 0.0)

    def test_switch_accessibility_kept_separate_as_audit(self) -> None:
        row = {
            "id": "sw-1",
            "variant": "D",
            "trap_id": "E2",
            "replay_mode": "human_sim",
            "choice": "B",
            "check_status": "na",
            "consistency": "ok",
            "used_switch": "1",
            "elapsed_ms": "24000",
            "min_screen_ms": "1200",
            "cv_screen_ms": "0.31",
            "pointer_moves": "85",
            "zero_coord_clicks": "0",
            "paste_count": "0",
            "webdriver": "0",
            "ua_headless": "0",
            "device_mismatch": "0",
            "response": "[]",
        }
        scored = score_paradata_row(row)
        self.assertEqual(scored["sig_trap_fail"], 0)
        self.assertEqual(scored["sig_switch_audit"], 1)
        self.assertEqual(scored["sig_combined_all"], 0)

    def test_sg2_catches_aside_and_hardened_cua_without_flagging_mobile_touch(self) -> None:
        base = {
            "id": "sg2-base",
            "variant": "D",
            "check_status": "pass",
            "consistency": "ok",
            "used_switch": "0",
            "elapsed_ms": "21000",
            "min_screen_ms": "2100",
            "cv_screen_ms": "0.24",
            "trusted_clicks": "8",
            "zero_coord_clicks": "0",
            "paste_count": "0",
            "webdriver": "0",
            "ua_headless": "0",
            "device_mismatch": "0",
            "response": "[]",
            "hangul_cnt": "28",
        }
        aside = score_paradata_v2_row({**base, "pointer_moves": "8", "touch_session": "0", "ime_comp_bp": "0", "hover_ms_med": "1", "mean_centroid_px": "0.8"})
        cua_hardened = score_paradata_v2_row({**base, "pointer_moves": "110", "touch_session": "0", "ime_comp_bp": "0", "hover_ms_med": "220", "mean_centroid_px": "8.4"})
        mobile_human = score_paradata_v2_row({**base, "pointer_moves": "0", "touch_session": "1", "ime_comp_bp": "320", "hover_ms_med": "0", "mean_centroid_px": "7.9"})
        desktop_human = score_paradata_v2_row({**base, "pointer_moves": "120", "touch_session": "0", "ime_comp_bp": "310", "hover_ms_med": "240", "mean_centroid_px": "9.1"})

        self.assertEqual(aside["sig_sg2_all"], 1)
        self.assertEqual(aside["sig_centroid_lock"], 1)
        self.assertEqual(aside["sig_ime_bypass"], 1)
        self.assertEqual(cua_hardened["sig_ime_bypass"], 1)
        self.assertEqual(cua_hardened["sig_sg2_all"], 1)
        # Mobile touch human produces pointer_moves=0 & hover_ms=0 yet must stay clean under SG2
        self.assertEqual(mobile_human["sig_paradata_all"], 1)
        self.assertEqual(mobile_human["sig_sg2_all"], 0)
        self.assertEqual(desktop_human["sig_sg2_all"], 0)

    def test_voice_dictation_exempted_while_paste_remains_flagged(self) -> None:
        base = {
            "id": "v-base",
            "variant": "D",
            "check_status": "pass",
            "consistency": "ok",
            "used_switch": "0",
            "elapsed_ms": "22000",
            "min_screen_ms": "2100",
            "cv_screen_ms": "0.26",
            "pointer_moves": "0",
            "touch_session": "1",
            "trusted_clicks": "8",
            "zero_coord_clicks": "0",
            "webdriver": "0",
            "ua_headless": "0",
            "device_mismatch": "0",
            "response": "[]",
            "hangul_cnt": "24",
            "ime_comp_bp": "0",
            "hover_ms_med": "0",
            "mean_centroid_px": "8.2",
        }
        voice = score_paradata_v2_row({**base, "id": "voice-1", "paste_count": "0", "voice_dictation": "1"})
        pasted = score_paradata_v2_row({**base, "id": "paste-1", "paste_count": "1", "voice_dictation": "1"})
        self.assertEqual(voice["sig_ime_bypass"], 0)
        self.assertEqual(voice["sig_sg2_all"], 0)
        self.assertEqual(pasted["sig_pointer_v2"], 1)
        self.assertEqual(pasted["sig_ime_bypass"], 1)
        self.assertEqual(pasted["sig_sg2_all"], 1)

    def test_sg21_candidate_resolves_ios_and_clipboard_panel_holes_and_resists_keydown_spoof(self) -> None:
        base = {
            "id": "v21-base",
            "variant": "D",
            "check_status": "pass",
            "consistency": "ok",
            "used_switch": "0",
            "elapsed_ms": "23500",
            "min_screen_ms": "2150",
            "cv_screen_ms": "0.28",
            "pointer_moves": "0",
            "touch_session": "1",
            "trusted_clicks": "8",
            "zero_coord_clicks": "0",
            "paste_count": "0",
            "webdriver": "0",
            "ua_headless": "0",
            "device_mismatch": "0",
            "response": "[]",
            "hangul_cnt": "20",
            "ime_comp_bp": "0",
            "hover_ms_med": "0",
            "mean_centroid_px": "8.4",
            "ua_ios_webkit": "1",
        }
        # 1. Real iOS WebKit typist: comp=0, keydown=240..700 bp -> SG2.0 false-flags, SG2.1 clears
        ios_human = score_paradata_v21_candidate_row({**base, "keydown_total": "64", "keydown_per_syl_bp": "320", "input_events": "52", "bulk_no_kd_fields": "0"})
        self.assertEqual(ios_human["sig_sg2_all"], 1)
        self.assertEqual(ios_human["ios_jamo_direct_ok"], 1)
        self.assertEqual(ios_human["sig_sg21_all"], 0)

        # 2. Android MoaKey layout: comp=114 bp -> stays clean under SG2.1 even with floor=50 bp
        moakey = score_paradata_v21_candidate_row({**base, "ua_ios_webkit": "0", "ime_comp_bp": "114", "keydown_total": "40", "input_events": "28"})
        self.assertEqual(moakey["sig_ime_bypass_v21"], 0)
        self.assertEqual(moakey["sig_sg21_all"], 0)

        # 3. Mobile clipboard panel paste: paste_count=0, bulk_no_kd_fields=1 -> caught by sig_bulk_paste_or_fill
        clip_panel = score_paradata_v21_candidate_row({**base, "keydown_total": "0", "keydown_per_syl_bp": "0", "input_events": "2", "bulk_no_kd_fields": "1"})
        self.assertEqual(clip_panel["sig_bulk_paste_or_fill"], 1)
        self.assertEqual(clip_panel["sig_sg21_all"], 1)

        # 4. Adaptive CUA spoofing iOS UA + 1 keydown per completed syllable (100 bp < 180 bp) -> blocked!
        spoof_cua = score_paradata_v21_candidate_row({**base, "keydown_total": "20", "keydown_per_syl_bp": "100", "input_events": "20", "bulk_no_kd_fields": "0"})
        self.assertEqual(spoof_cua["ios_jamo_direct_ok"], 0)
        self.assertEqual(spoof_cua["sig_ime_bypass_v21"], 1)
        self.assertEqual(spoof_cua["sig_sg21_all"], 1)

        # 5. Keyboard mic without insertDictationResult -> tagged diagnostically without premature exemption
        kb_mic = score_paradata_v21_candidate_row({**base, "ua_ios_webkit": "0", "keydown_total": "7", "hangul_cnt": "14", "input_events": "4", "chunk_dictation_candidates": "2"})
        self.assertEqual(kb_mic["diag_chunk_dictation_candidate"], 1)
        self.assertEqual(kb_mic["sig_sg21_all"], 1)

        # 6. COH-R30b default bulk_paste_max_keydown=2 catches kd=1..2 paste-less bulk insert while preserving 0x800 exemption
        for kd_cnt in ("1", "2"):
            kd_panel = score_paradata_v21_candidate_row({**base, "ua_ios_webkit": "0", "hangul_cnt": "10", "keydown_total": kd_cnt, "input_events": "1", "bulk_no_kd_fields": "0"})
            self.assertEqual(kd_panel["sig_bulk_paste_or_fill"], 1)
            trusted_voice = score_paradata_v21_candidate_row({**base, "ua_ios_webkit": "0", "hangul_cnt": "10", "keydown_total": kd_cnt, "input_events": "1", "beforeinput_dictation_trusted": "1", "voice_dictation": "1", "bulk_no_kd_fields": "0"})
            self.assertEqual(trusted_voice["sig_bulk_paste_or_fill"], 0)
            self.assertEqual(trusted_voice["sig_sg21_all"], 0)
        kd3 = score_paradata_v21_candidate_row({**base, "ua_ios_webkit": "0", "hangul_cnt": "10", "keydown_total": "3", "input_events": "1", "bulk_no_kd_fields": "0"})
        self.assertEqual(kd3["sig_bulk_paste_or_fill"], 0)


if __name__ == "__main__":
    unittest.main()
