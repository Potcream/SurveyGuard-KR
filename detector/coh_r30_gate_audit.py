"""COH-R30 30-sample gate audit: bulk_paste_max_keydown sweep (0/1/2), Edge+CDP probe, & R28 sensitivity (stdlib only).

Evaluates the COH-R30 real-human cohort (2026-12-18 evening, n=30, n_indep=27),
synthetic Track C-2 mobile/voice controls (n=45), and local Edge+CDP clipboard-panel
reproductions (detector/coh_r30_clipboard_cdp_probe.csv) across bulk_paste_max_keydown
K in {0, 1, 2}, plus R28-exclusion sensitivity.

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from kbd_layout_inference import build_layout_inference_audit_rows  # noqa: E402
from literature_synthesis_and_ppv import (  # noqa: E402
    REAL30_COHORT_RECORDS,
    clopper_pearson_zero_fp_upper,
)
from paradata import score_paradata_v21_candidate_row, score_paradata_v2_row  # noqa: E402
from small_sample_inference import LOCKED_N30_RECORDS  # noqa: E402

OUT_BULK_KD_SENS_CSV = DETECTOR_DIR / "coh_r30_bulk_kd_sensitivity.csv"
COH_R30_CDP_PROBE_CSV = DETECTOR_DIR / "coh_r30_clipboard_cdp_probe.csv"
TRACKC2_RAW_JSON = ROOT_DIR / "benchmark" / "trackc2" / "trackc2_raw.json"


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _normalize_row(rec: dict[str, Any]) -> dict[str, Any]:
    touch = int(float(rec.get("touch_session", 0)))
    return {
        **rec,
        "variant": "D",
        "check_status": "pass",
        "consistency": "ok",
        "used_switch": 0,
        "elapsed_ms": rec.get("elapsed_ms", 24000),
        "min_screen_ms": rec.get("min_screen_ms", 2100),
        "cv_screen_ms": rec.get("cv_screen_ms", 0.25),
        "pointer_moves": rec.get("pointer_moves", 0 if touch else 100),
        "trusted_clicks": rec.get("trusted_clicks", 5),
        "zero_coord_clicks": rec.get("zero_coord_clicks", 0),
        "webdriver": rec.get("webdriver", 0),
        "ua_headless": rec.get("ua_headless", 0),
        "device_mismatch": rec.get("device_mismatch", 0),
        "hover_ms_med": rec.get("hover_ms_med", 0 if touch else 220),
        "mean_centroid_px": rec.get("mean_centroid_px", 8.5),
        "response": "[]",
    }


def _score_weighted_group(
    records: list[dict[str, Any]],
    *,
    bulk_max_kd: int,
) -> tuple[int, int, int, int]:
    """Return (n_total, sg20_flagged_n, sg21_bulk_n, sg21_all_n) weighted by n_represented."""
    n_tot = 0
    n_v20 = 0
    n_bulk = 0
    n_v21 = 0
    for rec in records:
        w = int(rec.get("n_represented", 1))
        if w <= 0:
            continue
        row = _normalize_row(rec)
        v20 = score_paradata_v2_row(row)
        v21 = score_paradata_v21_candidate_row(
            row,
            ime_comp_floor_bp=50,
            ios_keydown_floor_bp=180,
            bulk_paste_max_keydown=bulk_max_kd,
        )
        n_tot += w
        n_v20 += w * int(v20["sig_sg2_all"])
        n_bulk += w * int(v21["sig_bulk_paste_or_fill"])
        n_v21 += w * int(v21["sig_sg21_all"])
    return n_tot, n_v20, n_bulk, n_v21


def _load_trackc2_controls() -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    raw = json.loads(TRACKC2_RAW_JSON.read_text(encoding="utf-8"))
    touch_cohorts = {"human_ios_webkit_jamo", "human_android_moakey_touch"}
    touch_rows = [{**r, "n_represented": 1} for r in raw if r.get("cohort") in touch_cohorts]
    mic_rows = [{**r, "n_represented": 1} for r in raw if r.get("cohort") == "mobile_keyboard_mic_chunks"]
    return touch_rows, mic_rows


def _load_cdp_probe_rows() -> list[dict[str, Any]]:
    if not COH_R30_CDP_PROBE_CSV.exists():
        raise FileNotFoundError(f"Missing {COH_R30_CDP_PROBE_CSV}; run node mock-survey/probe_coh_r30_clipboard_cdp.cjs")
    with COH_R30_CDP_PROBE_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    out: list[dict[str, Any]] = []
    for r in rows:
        out.append(
            {
                **r,
                "n_represented": 1,
                "ua_ios_webkit": int(r["ua_ios_webkit"]),
                "touch_session": int(r["touch_session"]),
                "hangul_cnt": int(r["hangul_cnt"]),
                "ime_comp_bp": int(r["ime_comp_bp"]),
                "keydown_total": int(r["keydown_total"]),
                "keydown_per_syl_bp": int(r["keydown_per_syl_bp"]),
                "input_events": int(r["input_events"]),
                "paste_count": int(r["paste_events"]) + int(r["beforeinput_paste"]),
                "beforeinput_dictation_trusted": int(r["beforeinput_dictation_trusted"]),
                "bulk_no_kd_harness": int(r["bulk_no_kd"]),
                "bulk_no_kd_fields": 0,  # Let parameterized K in (0, 1, 2) sweep evaluate keydown_total <= K cleanly
                "voice_dictation": int(r["voice_dictation_sg2"]),
                "chunk_dictation_candidates": int(r["chunk_dictation_candidates"]),
            }
        )
    return out


def build_bulk_kd_sensitivity_rows() -> list[dict[str, Any]]:
    """Build deterministic K in {0, 1, 2} sweep table keeping real and synthetic origins strictly separated."""
    q1_n30 = [
        r for r in REAL30_COHORT_RECORDS
        if r["task"] == "Q1_natural" and r["stratum"] != "ios_iphone_max_bound"
    ]
    q1_n29_no_r28 = [r for r in q1_n30 if r["stratum"] != "android_30s_cheonjiin_indep_1218_r28"]

    q2_n30 = [r for r in REAL30_COHORT_RECORDS if r["task"] == "Q2_paste"]
    q2_n29_no_r28 = []
    for r in q2_n30:
        if r["stratum"] == "q2_android_clipboard_panel_kd1_3_of_30":
            q2_n29_no_r28.append({**r, "n_represented": 2})
        else:
            q2_n29_no_r28.append(r)

    q2_pasteless_n5 = [r for r in q2_n30 if r["paste_count"] == 0]
    q2_pasteless_n4_no_r28 = [r for r in q2_n29_no_r28 if r["paste_count"] == 0]
    q3_n9 = [r for r in REAL30_COHORT_RECORDS if r["task"] in ("Q3_typed_edit", "Q3_voice_ios")]

    tc2_touch, tc2_mic = _load_trackc2_controls()
    cdp_rows = _load_cdp_probe_rows()
    cdp_long18 = [r for r in cdp_rows if r["scenario_group"] == "clip_long18"]
    cdp_short10 = [r for r in cdp_rows if r["scenario_group"] == "clip_short10"]
    cdp_voice_overlap = [r for r in cdp_rows if r["scenario_group"] == "voice_short10_overlap_unflagged"]
    cdp_controls = [r for r in cdp_rows if r["scenario_group"] == "control"]
    trusted_0x800_rows = [
        {
            "n_represented": 1,
            "ua_ios_webkit": 0,
            "touch_session": 1,
            "hangul_cnt": 10,
            "ime_comp_bp": 0,
            "keydown_total": kd,
            "keydown_per_syl_bp": kd * 10,
            "input_events": 1,
            "paste_count": 0,
            "beforeinput_dictation_trusted": 1,
            "bulk_no_kd_fields": 0,
            "voice_dictation": 1,
            "chunk_dictation_candidates": 0,
        }
        for kd in (0, 1, 2)
    ]

    groups: list[tuple[str, str, str, list[dict[str, Any]], str]] = [
        ("real_n30_q1_natural", "real_human_cohort_n30", "fpr_target_0", q1_n30, "Q1 natural typing (iOS 17 + Android 10 + PC 3)"),
        ("real_n29_no_r28_q1_natural", "real_human_cohort_n29_excl_r28", "fpr_target_0", q1_n29_no_r28, "Q1 natural typing excluding R28 sensitivity"),
        ("real_n30_q2_all", "real_human_cohort_n30", "catch_target_100", q2_n30, "Q2 all (25 paste + 5 paste-less clipboard panel)"),
        ("real_n29_no_r28_q2_all", "real_human_cohort_n29_excl_r28", "catch_target_100", q2_n29_no_r28, "Q2 all excluding R28 (25 paste + 4 paste-less)"),
        ("real_n30_q2_pasteless_panel", "real_human_cohort_n30", "catch_target_100", q2_pasteless_n5, "Q2 paste-less only (1 kd=0 + 3 kd=1 incl. R28 + 1 R30 kd=2)"),
        ("real_n29_no_r28_q2_pasteless_panel", "real_human_cohort_n29_excl_r28", "catch_target_100", q2_pasteless_n4_no_r28, "Q2 paste-less excl. R28 (1 kd=0 + 2 kd=1 + 1 R30 kd=2)"),
        ("real_n9_q3_typed_and_ios_voice", "real_human_cohort_n30", "bulk_fp_target_0", q3_n9, "Q3 logged rows (7 typed edits + 2 external iOS streaming voice)"),
        ("synthetic_trackc2_ios_moakey_ctrl", "synthetic_trackc2_edge_cdp", "fpr_target_0", tc2_touch, "Track C-2 synthetic mobile touch controls (iOS 15 + MoaKey 15)"),
        ("synthetic_trackc2_mic_chunks", "synthetic_trackc2_edge_cdp", "bulk_fp_target_0", tc2_mic, "Track C-2 synthetic streaming mic chunks (15; bulk_fp=0%, baseline SG2.1=66.67%)"),
        ("synthetic_edge_cdp_clip_long18", "synthetic_edge_cdp_ime_harness", "catch_target_100", cdp_long18, "Edge+CDP 18-syl paste-less insertText kd=0/1/2 (voice=0)"),
        ("synthetic_edge_cdp_clip_short10", "synthetic_edge_cdp_ime_harness", "catch_target_100", cdp_short10, "Edge+CDP 10-syl paste-less insertText kd=0/1/2 (triggers voice=1)"),
        ("synthetic_edge_cdp_controls", "synthetic_edge_cdp_ime_harness", "fpr_target_0", cdp_controls, "Edge+CDP synthetic controls (Android IME + iOS jamo + 2-chunk voice kd=0..2)"),
        ("synthetic_edge_cdp_voice_short10_oneshot_overlap", "synthetic_edge_cdp_ime_harness", "overlap_risk_boundary", cdp_voice_overlap, "Edge+CDP 10-syl unflagged single-shot voice kd=1..2 (insertDictationResult=0; overlaps clip_short10 at K<=2; no real-human data)"),
        ("synthetic_trusted_0x800_short10_oneshot_kd0_2", "synthetic_unit_0x800_boundary", "fpr_target_0", trusted_0x800_rows, "Synthetic trusted insertDictationResult (0x800) 10-syl single-shot kd=0/1/2 (exempt across K=0/1/2)"),
    ]

    out: list[dict[str, Any]] = []
    for k in (0, 1, 2):
        for group_id, origin, eval_role, recs, note in groups:
            n_tot, n_v20, n_bulk, n_v21 = _score_weighted_group(recs, bulk_max_kd=k)
            out.append(
                {
                    "bulk_max_kd": k,
                    "group_id": group_id,
                    "data_origin": origin,
                    "eval_role": eval_role,
                    "n_rows": n_tot,
                    "sg20_flagged_n": n_v20,
                    "sg20_flagged_pct": round(100.0 * n_v20 / n_tot, 2) if n_tot else 0.0,
                    "sg21_bulk_n": n_bulk,
                    "sg21_bulk_pct": round(100.0 * n_bulk / n_tot, 2) if n_tot else 0.0,
                    "sg21_all_n": n_v21,
                    "sg21_all_pct": round(100.0 * n_v21 / n_tot, 2) if n_tot else 0.0,
                    "diagnostic_note": note,
                }
            )
    return out


def compute_r28_exclusion_sensitivity() -> dict[str, Any]:
    """Compare COH-R30 metrics with R28 (n=30) vs excluding R28 (n=29) without auto-exclusion."""
    layout_rows = build_layout_inference_audit_rows()
    by_item = {r["item_id"]: r for r in layout_rows}
    gate_n30 = by_item["H_KBD1c_overall_verdict_REJECTED_KBD_P1"]

    no_r28 = [r for r in LOCKED_N30_RECORDS if r["obs_id"] != "R28"]
    cji_no_r28 = [round(100.0 * r["cu"] / r["L"], 1) for r in no_r28 if r["os"] != "ios" and r["effective_layout"] == "cheonjiin"]
    b2_no_r28 = [round(100.0 * r["cu"] / r["L"], 1) for r in no_r28 if r["os"] != "ios" and r["effective_layout"] in ("2beolsik", "2beolsik_qwerty")]
    cji_no_r28_sorted = sorted(cji_no_r28)
    mid = len(cji_no_r28_sorted) // 2
    cji_med_no_r28 = round((cji_no_r28_sorted[mid - 1] + cji_no_r28_sorted[mid]) / 2.0, 1) if len(cji_no_r28_sorted) % 2 == 0 else cji_no_r28_sorted[mid]

    return {
        "n_all_with_r28": 30,
        "n_all_excl_r28": 29,
        "n_indep_with_r28": 27,
        "n_indep_excl_r28": 26,
        "n_android_indep_with_r28": 7,
        "n_android_indep_excl_r28": 6,
        "cp95_all_with_r28_pct": round(clopper_pearson_zero_fp_upper(30) * 100.0, 2),
        "cp95_all_excl_r28_pct": round(clopper_pearson_zero_fp_upper(29) * 100.0, 2),
        "cp95_indep_with_r28_pct": round(clopper_pearson_zero_fp_upper(27) * 100.0, 2),
        "cp95_indep_excl_r28_pct": round(clopper_pearson_zero_fp_upper(26) * 100.0, 2),
        "cp95_android_indep_with_r28_pct": round(clopper_pearson_zero_fp_upper(7) * 100.0, 2),
        "cp95_android_indep_excl_r28_pct": round(clopper_pearson_zero_fp_upper(6) * 100.0, 2),
        "kbd_p1_with_r28_status": gate_n30["overlap_pct_or_status"],
        "kbd_p1_excl_r28_cji_med_bp": cji_med_no_r28,
        "kbd_p1_excl_r28_inversions": sum(1 for v in b2_no_r28 if v > cji_med_no_r28),
    }


def run_coh_r30_audit() -> dict[str, Any]:
    bulk_rows = build_bulk_kd_sensitivity_rows()
    _write_csv(OUT_BULK_KD_SENS_CSV, bulk_rows)
    r28_sens = compute_r28_exclusion_sensitivity()
    return {"bulk_rows": bulk_rows, "r28_sensitivity": r28_sens}


def main() -> int:
    res = run_coh_r30_audit()
    print("=== COH-R30 BULK_PASTE_MAX_KEYDOWN SWEEP (K=0/1/2) ===")
    for r in res["bulk_rows"]:
        print(
            f"K<={r['bulk_max_kd']} | {r['group_id']:36s} | n={r['n_rows']:2d} | "
            f"SG2.0={r['sg20_flagged_n']:2d} ({r['sg20_flagged_pct']:6.2f}%) | "
            f"bulk={r['sg21_bulk_n']:2d} ({r['sg21_bulk_pct']:6.2f}%) | "
            f"SG2.1={r['sg21_all_n']:2d} ({r['sg21_all_pct']:6.2f}%)"
        )
    print("\n=== R28-EXCLUSION SENSITIVITY ===")
    print(json.dumps(res["r28_sensitivity"], ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
