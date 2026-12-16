"""Unit tests for Milestone 3 cognitive-trap + behavioral/device paradata detector."""

from __future__ import annotations

from pathlib import Path
import sys
import unittest

sys.path.insert(0, str(Path(__file__).resolve().parent))

from paradata import score_paradata_row, score_paradata_v2_row, summarize_paradata  # noqa: E402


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


if __name__ == "__main__":
    unittest.main()
