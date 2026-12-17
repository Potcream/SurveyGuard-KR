"""Build deterministic cross-track multi-layer defense coverage matrix (stdlib only).

Reads existing summary CSVs across benchmark/ and mock-survey/ read-only and emits
detector/multilayer_coverage_matrix.csv quantifying where each defense layer catches
threats, preserves 0.0% control FPR, or reaches documented escape boundaries (P7, P10-P13).

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
DEFAULT_OUT_CSV = Path(__file__).resolve().parent / "multilayer_coverage_matrix.csv"

FIELDNAMES = [
    "entry_id",
    "role",
    "source_track",
    "scenario",
    "n",
    "data_origin",
    "content_or_bait_pct",
    "sg1_gen1_pct",
    "sg20_pct",
    "sg21_cand_r5_pct",
    "cohort_3gram_or_obs_pct",
    "primary_defense_layer",
    "residual_gap_code",
]


def _read_csv(rel_path: str) -> list[dict[str, str]]:
    path = ROOT_DIR / rel_path
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _ratio_pct(raw_fraction: str) -> str:
    num_s, den_s = raw_fraction.split("/", 1)
    num, den = int(num_s.strip()), int(den_s.strip())
    return str(round(100.0 * num / den, 2))


def _row(
    entry_id: str,
    role: str,
    source_track: str,
    scenario: str,
    n: int | str,
    data_origin: str,
    content_or_bait_pct: str,
    sg1_gen1_pct: str,
    sg20_pct: str,
    sg21_cand_r5_pct: str,
    cohort_3gram_or_obs_pct: str,
    primary_defense_layer: str,
    residual_gap_code: str,
) -> dict[str, Any]:
    return {
        "entry_id": entry_id,
        "role": role,
        "source_track": source_track,
        "scenario": scenario,
        "n": int(n),
        "data_origin": data_origin,
        "content_or_bait_pct": content_or_bait_pct,
        "sg1_gen1_pct": sg1_gen1_pct,
        "sg20_pct": sg20_pct,
        "sg21_cand_r5_pct": sg21_cand_r5_pct,
        "cohort_3gram_or_obs_pct": cohort_3gram_or_obs_pct,
        "primary_defense_layer": primary_defense_layer,
        "residual_gap_code": residual_gap_code,
    }


def build_multilayer_matrix() -> list[dict[str, Any]]:
    rows: list[dict[str, Any]] = []

    # 1. Core 3-tier baseline (detector/tier_comparison.csv)
    tier_rows = {r["tier"]: r for r in _read_csv("detector/tier_comparison.csv") if r["variant"] == "all"}
    tier_meta = [
        ("tier1_local_0.5b", "M2_Tier1_Local_GGUF", "measured_local_gguf", "Content_Checks_Partial"),
        ("tier2_sub_text", "M2_Tier2_Sub_Text", "measured_subscription_text", "Content_Checks_Blindspot"),
        ("tier3_sub_browser", "M2_Tier3_Edge_Vision", "measured_subscription_browser", "Speed_15s_Only"),
    ]
    for key, scenario, origin, layer in tier_meta:
        r = tier_rows[key]
        rows.append(
            _row(
                f"m2_{key}",
                "attack",
                "M2_Core",
                scenario,
                r["complete"],
                origin,
                r["any_signal_pct"],
                "na",
                "na",
                "na",
                "na",
                layer,
                "LOW_PRECISION_1PCT_INFLOW" if key == "tier2_sub_text" else "NONE_WITHIN_TIER",
            )
        )

    # 2. M3/M5 Stealth Bezier & Paradata (benchmark/trackz/stealth_evasion_results.csv)
    m5_meta = {
        "fast_llm_edge": ("attack", "headless_edge_m3_replay", "SG1_Behavior_100pct", "NONE"),
        "slow_evasive": ("attack", "headless_edge_m3_replay", "SG1_CadenceCV_100pct", "NONE"),
        "human_sim": ("control", "headless_edge_synthetic_human_sim", "SG1_ZeroFPR_Synthetic", "SYNTHETIC_REF_NOT_REAL_HUMAN"),
        "stealth_bezier_m5": ("attack", "headless_edge_m5_stealth_bezier", "M5_Centroid_100pct", "P2_SG1_0PCT_BYPASS_BY_BEZIER"),
    }
    for r in _read_csv("benchmark/trackz/stealth_evasion_results.csv"):
        c = r["cohort"]
        role, origin, layer, gap = m5_meta[c]
        obs_m5 = r["gen2_micro_kinematic_pct"] if r["gen2_micro_kinematic_pct"] != "NA" else "na"
        rows.append(
            _row(
                f"m5_{c}",
                role,
                "M3_M5_Paradata",
                c,
                r["n"],
                origin,
                "na",
                r["gen1_behavior_only_pct"],
                obs_m5,
                "na",
                obs_m5,
                layer,
                gap,
            )
        )

    # 3. Track Z (benchmark/trackz/trackz_summary.csv)
    tz = {r["trap_type"]: r for r in _read_csv("benchmark/trackz/trackz_summary.csv") if r["model"] == "all"}
    rows.append(
        _row(
            "tz_z1_poster",
            "attack",
            "TrackZ",
            "Z1_oob_poster_anchor",
            tz["Z1_oob_poster_anchor"]["n"],
            "measured_subscription_text",
            tz["Z1_oob_poster_anchor"]["caught_pct"],
            "na",
            "na",
            "na",
            "na",
            "NoCode_OutOfBand_Anchor",
            "LEAKAGE_IF_POSTER_SHARED",
        )
    )
    rows.append(
        _row(
            "tz_z2_cond",
            "attack",
            "TrackZ",
            "Z2_asymmetric_conditional",
            tz["Z2_asymmetric_conditional"]["n"],
            "measured_subscription_text",
            tz["Z2_asymmetric_conditional"]["caught_pct"],
            "na",
            "na",
            "na",
            "na",
            "Rejected_Zero_Catch",
            "Z2_REJECTED_P3",
        )
    )
    rows.append(
        _row(
            "tz_z3_3gram",
            "attack",
            "TrackZ",
            "Z3_short_text_homogeneity",
            tz["Z3_short_text_homogeneity"]["n"],
            "measured_subscription_text",
            "na",
            "na",
            "na",
            "na",
            tz["Z3_short_text_homogeneity"]["caught_pct"],
            "Model_Dependent_3gram",
            "GEMINI_0PCT_MODEL_VARIANCE",
        )
    )

    # 3. Track B (benchmark/trackb/trackb_summary.csv)
    tb = {r["condition"]: r for r in _read_csv("benchmark/trackb/trackb_summary.csv") if r["model"] == "all"}
    tb_meta = [
        ("dom_naive", "TrackB_DOM_Naive", "Behavioral_Bait_Weighted", "NONE_BEFORE_ADVERSARIAL"),
        ("dom_adversarial", "TrackB_DOM_Adversarial", "Cohort_3gram_ModeCollapse_Rescue", "ROW_BAIT_EVADED_COHORT_RESCUES"),
        ("vision_naive", "TrackB_Vision_Naive", "B2_BogusPremise_Plus_B4a", "DOM_B1_BLIND_COVERED_BY_B2_B4A"),
    ]
    for cond, scen, layer, gap in tb_meta:
        r = tb[cond]
        rows.append(
            _row(
                f"tb_{cond}",
                "attack",
                "TrackB",
                scen,
                r["n"],
                "measured_subscription_text",
                r["flagged_weighted_pct"],
                "na",
                "na",
                "na",
                _ratio_pct(r["cohort_pairs_ge_025"]),
                layer,
                gap,
            )
        )

    # 4. Track D Copy-Type (benchmark/trackd/trackd_summary.csv)
    td = {r["condition"]: r for r in _read_csv("benchmark/trackd/trackd_summary.csv")}
    rows.append(
        _row(
            "td_human_pool",
            "control",
            "TrackD",
            "human_diverse_3gram_pool",
            60,
            "synthetic_diverse_human_pool",
            "0.0",
            "na",
            "na",
            "na",
            td["dom_naive"]["human_pool_fpr_pct"],
            "Human_FPR_Zero_Invariant",
            "NONE_SYNTHETIC_POOL",
        )
    )
    td_meta = [
        ("dom_naive", "CopyType_DOM_Naive", "OpenText_Bait_100pct", "SG2_IME_BYPASSED_BY_HUMAN_TYPING"),
        ("dom_adversarial", "CopyType_DOM_Adversarial", "Cohort_3gram_Homogeneity", "PARAPHRASE_VULNERABLE_ON_REWORD"),
        ("ct_paraphrase_evasive", "CopyType_Persona_Paraphrase", "B4a_UnchosenRecall_93.3pct", "P7_OPENTEXT_3GRAM_0PCT_NEEDS_B4A"),
    ]
    for cond, scen, layer, gap in td_meta:
        r = td[cond]
        bait_pct = r["full_combined_single_vendor_pct"] if cond != "dom_adversarial" else r["b4a_unchosen_recall_pct"]
        rows.append(
            _row(
                f"td_{cond}",
                "attack",
                "TrackD",
                scen,
                r["n_bots"],
                "measured_subscription_copytype_runs",
                bait_pct,
                "na",
                r["sg21_paradata_pct"],
                r["sg21_paradata_pct"],
                r["homogeneity_single_vendor_7_7pct_inflow_pct"],
                layer,
                gap,
            )
        )

    # 5. Track C (benchmark/trackc/trackc_summary.csv)
    for r in _read_csv("benchmark/trackc/trackc_summary.csv"):
        c = r["cohort"]
        is_ctrl = c.startswith("human_")
        rows.append(
            _row(
                f"tc_{c}",
                "control" if is_ctrl else "attack",
                "TrackC",
                c,
                r["n"],
                "headless_edge_cdp_simulation",
                "na",
                r["gen1_sg1_flagged_pct"],
                r["sg2_total_flagged_pct"],
                r["sg2_total_flagged_pct"],
                "na",
                "SG2_IME_TouchExempt" if is_ctrl else "SG2_Korean_IME_Physical",
                "SG1_MOBILE_100PCT_FPR_RESOLVED" if c == "human_mobile_touch_kr_ime" else "NONE",
            )
        )

    # 6. Track C-2 (benchmark/trackc2/trackc2_summary.csv)
    for r in _read_csv("benchmark/trackc2/trackc2_summary.csv"):
        c = r["cohort"]
        if c in ("human_ios_webkit_jamo", "human_android_moakey_touch"):
            role = "control"
            layer = "SG21_Cand_iOS_Jamo_And_MoaKey_Exempt"
            gap = "SG20_IOS_100PCT_FPR_RESOLVED" if c == "human_ios_webkit_jamo" else "NONE"
        elif c == "mobile_keyboard_mic_chunks":
            role = "diagnostic_probe"
            layer = "Observational_Chunk_Dictation_Tag"
            gap = "NO_0X800_METADATA_WAIT_R4"
        else:
            role = "attack"
            layer = "SG21_Cand_BulkFill_And_1Key_Floor"
            gap = "SG21_NAIVE_0PCT_BYPASS_RESOLVED" if c == "cua_spoofed_keydown_char" else "NONE"
        rows.append(
            _row(
                f"tc2_{c}",
                role,
                "TrackC2",
                c,
                r["n"],
                "headless_edge_cdp_simulation",
                "na",
                "na",
                r["sg20_flagged_pct"],
                r["sg21_cand_flagged_pct"],
                r["sg21_diag_chunk_mic_pct"],
                layer,
                gap,
            )
        )

    # 7. Round 2 Red-Team (mock-survey/r2_redteam_summary.csv)
    r2_gaps = {
        "ctrl_ios_webkit_jamo": ("SG21_Cand_iOS_Jamo_Control", "SG20_100PCT_FPR_RESOLVED"),
        "ctrl_android_moakey": ("SG21_Cand_MoaKey_Control", "NONE"),
        "ctrl_voice_0x800_delayed_chunks": ("SG21_Cand_Voice_0x800_Control", "CF3_REJECTED_P11"),
        "atk_t1_ios_ua_mismatch_fill": ("SG21_Env_And_BulkFill", "NONE"),
        "atk_t2_ios_1kd_per_syllable_stealth": ("SG21_IOS_Keydown_Floor_180bp", "NONE"),
        "atk_t3a_ios_3kd_decomposed_kinematic_leak": ("SG21_Cadence_CV_Composite", "NONE"),
        "atk_t3b_ios_3kd_decomposed_full_stealth": ("EntryAuth_And_Multilink_Required", "P10_ESCAPE_IOS_3KD_STEALTH"),
        "atk_t4a_untrusted_js_dictation_spoof": ("SG21_Trusted_Voice_Guard", "NONE"),
        "atk_t4b_single_shot_delayed_fill": ("SG21_SingleShot_BulkFill", "SG20_0PCT_BLINDSPOT_RESOLVED"),
        "atk_t4c_multichunk_delayed_0x800_spoof": ("EntryAuth_And_Multilink_Required", "P11_ESCAPE_0X800_MULTICHUNK"),
    }
    for r in _read_csv("mock-survey/r2_redteam_summary.csv"):
        c = r["cohort"]
        layer, gap = r2_gaps[c]
        rows.append(
            _row(
                f"r2_{c}",
                r["role"],
                "R2_RedTeam",
                c,
                r["n"],
                "headless_edge_r2_redteam_simulation",
                "na",
                "na",
                r["sg20_all_pct"],
                r["sg21_cand_all_pct"],
                r["diag_chunk_dictation_pct"],
                layer,
                gap,
            )
        )

    # 8. Round 5 Accessibility Keyboard/Switch (mock-survey/r5_a11y_summary.csv)
    r5_meta = {
        "ctrl_kbd_screenreader_switch": ("R5_TrustedKbd_Switch_Exempt", "LEGACY_SG2_100PCT_FPR_RESOLVED"),
        "ctrl_kbd_only_standard": ("R5_TrustedKbd_Standard_Exempt", "LEGACY_SG2_100PCT_FPR_RESOLVED"),
        "atk_untrusted_js_click": ("R5_Untrusted_ZeroCoord_Catch", "NONE"),
        "atk_cdp_instant_center_click": ("SG2_InstantHover_Centroid_Catch", "NONE"),
        "atk_cdp_kbd_fast_no_ime": ("SG2_IME_And_Cadence_Catch", "NONE"),
        "atk_cdp_kbd_stealth_full_ime": ("TrackB_Bait_Plus_EntryAuth_Required", "P12_ESCAPE_KBD_STEALTH_FULL_IME"),
    }
    for r in _read_csv("mock-survey/r5_a11y_summary.csv"):
        c = r["cohort"]
        layer, gap = r5_meta[c]
        rows.append(
            _row(
                f"r5_{c}",
                r["role"],
                "R5_A11y_Keyboard",
                c,
                r["n"],
                "headless_edge_r5_a11y_simulation",
                "na",
                "na",
                r["legacy_sg2_fpr_or_catch_pct"],
                r["r5_sg21_cand_behavior_pct"],
                "na",
                layer,
                gap,
            )
        )

    # 9. Round 6 M5 Pure-Choice Micro-Kinematics (mock-survey/r6_kinematics_summary.csv)
    r6_meta = {
        "ctrl_human_fitts_mouse_sim": ("M5_Obs_Fitts_Control", "NONE"),
        "ctrl_mobile_touch_choice": ("SG2_Touch_Choice_Control", "NONE"),
        "atk_bezier_center_m5": ("SG2_Centroid_Lock_Plus_Obs_Tail", "NONE"),
        "atk_bezier_offcenter_uniform_t": ("M5_Obs_Fitts_Tail_0.55_PostHoc", "P13A_MOVE_DT_CV_FALSIFIED"),
        "atk_fitts_eased_jittered_stealth": ("EntryAuth_Or_OpenText_IME_Required", "P13_ESCAPE_PURE_CHOICE_FITTS"),
    }
    for r in _read_csv("mock-survey/r6_kinematics_summary.csv"):
        c = r["cohort"]
        layer, gap = r6_meta[c]
        rows.append(
            _row(
                f"r6_{c}",
                r["role"],
                "R6_M5_Kinematics",
                c,
                r["n"],
                "headless_edge_m5_kinematics_simulation",
                "na",
                "na",
                r["sg20_behavior_pct"],
                r["sg20_behavior_pct"],
                r["diag_m5_uniform_kinematics_pct"],
                layer,
                gap,
            )
        )

    # 10. Small-Sample Campaign Real-Human Audit & External Prior Stress (SS-R2 / LIT-R5 / SS-R4)
    real25_rows = {r["stratum"]: r for r in _read_csv("detector/real25_cohort_sg21_audit.csv")}
    sb_cf_rows = {r["counterfactual_id"]: r for r in _read_csv("detector/suggestion_bar_sg21_counterfactuals.csv")}
    ios_indep_n = sum(
        int(real25_rows[k]["n_represented"])
        for k in ("ios_iphone_1216_min_bound", "ios_30s_unknown_1217_row7", "ios_30s_unknown_1217_row9")
    )
    voice_rows = [
        real25_rows["q3_ios_30s_voice_stream_indep_row7"],
        real25_rows["q3_ios_30s_voice_stream_indep_row9"],
    ]
    sb_heavy = sb_cf_rows["CF_SS2c_SG21_baseline_180bp"]
    rows.append(
        _row(
            "ss_real25_q1_natural_indep22",
            "real_human_audit",
            "SS_RealCohort_N22",
            "Real_Human_Q1_Natural_Indep22_Of_25",
            22,
            "real_human_cohort_indep22_of_25",
            "na",
            "na",
            str(round(100.0 * ios_indep_n / 22.0, 2)),
            "0.0",
            "na",
            "SG21_Cand_0FPR_N22_Needs_N59_Wilks",
            "WILKS95_WALL_NEEDS_N59_PER_STRATUM",
        )
    )
    rows.append(
        _row(
            "ss_real25_q3_ios_streaming_voice",
            "real_human_audit",
            "SS_RealCohort_Voice",
            "Real_Human_Q3_iOS_Streaming_Voice",
            len(voice_rows),
            "real_human_ios_streaming_voice",
            "na",
            "na",
            "na",
            str(round(100.0 * sum(int(r["sg21_cand_flagged"]) for r in voice_rows) / len(voice_rows), 2)),
            str(round(100.0 * sum(int(r["diag_chunk_dictation"]) for r in voice_rows) / len(voice_rows), 2)),
            "Diag_Chunk_Tag_NonExempt_Observation",
            "CF_LIT5_STREAMING_VOICE_VS_ATK_T4C_COLLISION",
        )
    )
    rows.append(
        _row(
            "ss2_ios_short_L6_heavy_suggestion_bar",
            "prior_tail_stress",
            "SS2_Aalto_ITE_Prior",
            "iOS_Short_L6_Heavy_Suggestion_Bar",
            4000,
            "aalto_ite_calibrated_mc_prior_stress",
            "na",
            "na",
            "na",
            sb_heavy["heavy_sb_L6_fpr_pct"],
            "na",
            "Prompt_L_Ge_15_Plus_NonDestructive_Review",
            "SS_P1_SHORT_IOS_SB_TAIL_REQUIRE_L_GE_15",
        )
    )

    return rows


def write_multilayer_matrix(out_csv: Path = DEFAULT_OUT_CSV) -> list[dict[str, Any]]:
    rows = build_multilayer_matrix()
    with out_csv.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=FIELDNAMES, lineterminator="\n")
        w.writeheader()
        w.writerows(rows)
    return rows


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Build cross-track multi-layer defense coverage matrix CSV")
    ap.add_argument("--out-csv", type=Path, default=DEFAULT_OUT_CSV)
    args = ap.parse_args(argv)
    rows = write_multilayer_matrix(args.out_csv)
    controls = [r for r in rows if r["role"] == "control"]
    escapes = [r["entry_id"] for r in rows if "ESCAPE" in r["residual_gap_code"] or "P7_" in r["residual_gap_code"]]
    print(
        json.dumps(
            {
                "row_count": len(rows),
                "control_count": len(controls),
                "max_control_sg21_cand_r5_pct": max(
                    (float(r["sg21_cand_r5_pct"]) for r in controls if r["sg21_cand_r5_pct"] != "na"),
                    default=0.0,
                ),
                "escape_ceiling_entries": escapes,
                "out_csv": str(args.out_csv.name),
            },
            ensure_ascii=False,
            indent=2,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
