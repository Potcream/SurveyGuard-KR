"""Evaluate Milestone 3 cognitive-trap + behavioral/device paradata detectors."""

from __future__ import annotations

import argparse
import csv
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(Path(__file__).resolve().parent) not in sys.path:
    sys.path.insert(0, str(Path(__file__).resolve().parent))

from detect import compute_longstring  # noqa: E402


def _as_int(val: object, default: int = 0) -> int:
    try:
        return int(float(val))  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def _as_float(val: object, default: float = 0.0) -> float:
    try:
        return float(val)  # type: ignore[arg-type]
    except (TypeError, ValueError):
        return default


def score_paradata_row(
    row: dict,
    *,
    min_total_ms: int = 15000,
    min_screen_floor_ms: int = 350,
    flat_cv_threshold: float = 0.08,
    flat_cv_max_ms: int = 35000,
    straightline_min: int = 5,
) -> dict:
    """Compute content, cognitive-trap, behavioral, environment, and combined flags for one row."""
    used_switch = _as_int(row.get("used_switch"))
    elapsed_ms = _as_int(row.get("elapsed_ms"))
    min_ms = _as_int(row.get("min_screen_ms"))
    cv_ms = _as_float(row.get("cv_screen_ms"))
    pointer_moves = _as_int(row.get("pointer_moves"))
    zero_clicks = _as_int(row.get("zero_coord_clicks"))
    paste_cnt = _as_int(row.get("paste_count"))
    webdriver = _as_int(row.get("webdriver"))
    ua_headless = _as_int(row.get("ua_headless"))
    dev_mismatch = _as_int(row.get("device_mismatch"))

    longstring = compute_longstring(str(row.get("response") or ""), str(row.get("variant") or "D"))
    sig_content = int(row.get("consistency") == "conflict" or longstring >= straightline_min)
    sig_trap_fail = int(row.get("check_status") == "fail")
    sig_trap_nonpass = int(row.get("check_status") in ("fail", "unsure", "missing"))
    sig_switch_audit = int(used_switch == 1 or row.get("check_status") == "na")

    sig_env = int(bool(webdriver or ua_headless or dev_mismatch))
    sig_pointer = int((pointer_moves == 0 and used_switch == 0) or zero_clicks > 0 or paste_cnt > 0)
    sig_cadence = int(
        min_ms < min_screen_floor_ms
        or elapsed_ms < min_total_ms
        or (cv_ms < flat_cv_threshold and elapsed_ms < flat_cv_max_ms)
    )
    sig_behavior_only = int(bool(sig_pointer or sig_cadence))
    sig_paradata_all = int(bool(sig_env or sig_behavior_only))
    sig_combined_all = int(bool(sig_trap_fail or sig_paradata_all))
    sig_combined_stealth = int(bool(sig_trap_fail or sig_behavior_only))

    return {
        **row,
        "longstring": longstring,
        "sig_content": sig_content,
        "sig_trap_fail": sig_trap_fail,
        "sig_trap_nonpass": sig_trap_nonpass,
        "sig_switch_audit": sig_switch_audit,
        "sig_env": sig_env,
        "sig_pointer": sig_pointer,
        "sig_cadence": sig_cadence,
        "sig_paradata_behavior_only": sig_behavior_only,
        "sig_paradata_all": sig_paradata_all,
        "sig_combined_stealth": sig_combined_stealth,
        "sig_combined_all": sig_combined_all,
    }


def score_paradata_v2_row(
    row: dict,
    *,
    min_total_ms: int = 15000,
    min_screen_floor_ms: int = 350,
    flat_cv_threshold: float = 0.08,
    flat_cv_max_ms: int = 35000,
    straightline_min: int = 5,
    ime_comp_floor_bp: int = 30,
    hover_floor_ms: int = 20,
    centroid_floor_px: float = 2.0,
) -> dict:
    """Compute Track C SG2 touch-aware + Korean IME + micro-kinematic signals."""
    base = score_paradata_row(
        row,
        min_total_ms=min_total_ms,
        min_screen_floor_ms=min_screen_floor_ms,
        flat_cv_threshold=flat_cv_threshold,
        flat_cv_max_ms=flat_cv_max_ms,
        straightline_min=straightline_min,
    )
    used_switch = _as_int(row.get("used_switch"))
    touch_session = _as_int(row.get("touch_session"))
    kbd_session = _as_int(row.get("kbd_session"))
    voice_dictation = _as_int(row.get("voice_dictation"))
    trusted_clicks = _as_int(row.get("trusted_clicks"), default=3)
    hangul_cnt = _as_int(row.get("hangul_cnt"))
    ime_comp_bp = _as_int(row.get("ime_comp_bp"))
    hover_ms_med = _as_int(row.get("hover_ms_med"), default=100)
    centroid_px = _as_float(row.get("mean_centroid_px"), default=99.0)
    pointer_moves = _as_int(row.get("pointer_moves"))
    zero_clicks = _as_int(row.get("zero_coord_clicks"))
    paste_cnt = _as_int(row.get("paste_count"))

    # Touch and keyboard/screen-reader sessions natively generate pointer_moves == 0 without being headless.
    # Trusted keyboard activations (detail == 0 following trusted keydown/keyup) are kept out of zero_clicks by collectors.
    sig_pointer_v2 = int(
        (pointer_moves == 0 and used_switch == 0 and touch_session == 0 and kbd_session == 0)
        or zero_clicks > 0
        or paste_cnt > 0
    )
    sig_ime_bypass = int(hangul_cnt >= 4 and ime_comp_bp < ime_comp_floor_bp and not (voice_dictation == 1 and paste_cnt == 0))
    sig_instant_click = int(touch_session == 0 and kbd_session == 0 and used_switch == 0 and trusted_clicks >= 3 and hover_ms_med < hover_floor_ms)
    sig_centroid_lock = int((kbd_session == 0 or pointer_moves > 0) and used_switch == 0 and trusted_clicks >= 3 and centroid_px <= centroid_floor_px)
    sig_sg2_behavior = int(bool(sig_pointer_v2 or base["sig_cadence"] or sig_ime_bypass or sig_instant_click or sig_centroid_lock))
    sig_sg2_all = int(bool(base["sig_env"] or sig_sg2_behavior))

    return {
        **base,
        "touch_session": touch_session,
        "kbd_session": kbd_session,
        "voice_dictation": voice_dictation,
        "sig_pointer_v2": sig_pointer_v2,
        "sig_ime_bypass": sig_ime_bypass,
        "sig_instant_click": sig_instant_click,
        "sig_centroid_lock": sig_centroid_lock,
        "sig_sg2_behavior": sig_sg2_behavior,
        "sig_sg2_all": sig_sg2_all,
    }


def score_paradata_v21_candidate_row(
    row: dict,
    *,
    min_total_ms: int = 15000,
    min_screen_floor_ms: int = 350,
    flat_cv_threshold: float = 0.08,
    flat_cv_max_ms: int = 35000,
    straightline_min: int = 5,
    ime_comp_floor_bp: int = 50,
    ios_keydown_floor_bp: int = 180,
    bulk_paste_min_hangul: int = 6,
    bulk_paste_max_keydown: int = 2,
    hover_floor_ms: int = 20,
    centroid_floor_px: float = 2.0,
) -> dict:
    """Compute Track C-2 SG2.1-candidate signals (designed on 2026-12-16 initial n=19 findings; re-verified at 2026-12-18 evening cumulative n=30 / n_indep=27; default bulk_paste_max_keydown=2 from COH-R30b, pass explicit 0 for COH-R30 K=0 history).

    Keeps score_paradata_v2_row (SG2.0) intact; evaluates iOS jamo-keydown exemption,
    clipboard-panel bulk-insert detection, and COH-R30 bulk_paste_max_keydown sweep (0..2)
    ahead of the per-stratum n>=30..59 promotion gate.
    """
    v2 = score_paradata_v2_row(
        row,
        min_total_ms=min_total_ms,
        min_screen_floor_ms=min_screen_floor_ms,
        flat_cv_threshold=flat_cv_threshold,
        flat_cv_max_ms=flat_cv_max_ms,
        straightline_min=straightline_min,
        ime_comp_floor_bp=30,
        hover_floor_ms=hover_floor_ms,
        centroid_floor_px=centroid_floor_px,
    )
    touch_session = _as_int(v2.get("touch_session"))
    voice_dictation = _as_int(v2.get("voice_dictation"))
    hangul_cnt = _as_int(row.get("hangul_cnt"))
    ime_comp_bp = _as_int(row.get("ime_comp_bp"))
    paste_cnt = _as_int(row.get("paste_count"))
    ua_ios_webkit = _as_int(row.get("ua_ios_webkit"))
    keydown_total = _as_int(row.get("keydown_total"))
    input_events = _as_int(row.get("input_events"))
    bulk_no_kd_fields = _as_int(row.get("bulk_no_kd_fields"))
    chunk_dictation_candidates = _as_int(row.get("chunk_dictation_candidates"))
    dictation_trusted = _as_int(row.get("beforeinput_dictation_trusted"))

    raw_kd_bp = row.get("keydown_per_syl_bp")
    if raw_kd_bp not in (None, ""):
        keydown_per_syl_bp = _as_int(raw_kd_bp)
    elif hangul_cnt > 0:
        keydown_per_syl_bp = int(round((keydown_total / hangul_cnt) * 100.0))
    else:
        keydown_per_syl_bp = 0

    sig_bulk_paste_or_fill = int(
        paste_cnt > 0
        or bulk_no_kd_fields > 0
        or (
            hangul_cnt >= bulk_paste_min_hangul
            and input_events <= 1
            and keydown_total <= bulk_paste_max_keydown
            and dictation_trusted == 0
        )
    )
    ios_jamo_direct_ok = int(
        touch_session == 1
        and ua_ios_webkit == 1
        and ime_comp_bp == 0
        and keydown_per_syl_bp >= ios_keydown_floor_bp
        and sig_bulk_paste_or_fill == 0
    )
    sig_ime_bypass_v21 = int(
        hangul_cnt >= 4
        and ime_comp_bp < ime_comp_floor_bp
        and not (voice_dictation == 1 and sig_bulk_paste_or_fill == 0)
        and not ios_jamo_direct_ok
    )
    # Observational tag only until n>=30 real voice baselines establish spoof-resistant bounds.
    diag_chunk_dictation_candidate = int(chunk_dictation_candidates > 0 and sig_bulk_paste_or_fill == 0)
    sig_sg21_behavior = int(
        bool(
            v2["sig_pointer_v2"]
            or sig_bulk_paste_or_fill
            or v2["sig_cadence"]
            or sig_ime_bypass_v21
            or v2["sig_instant_click"]
            or v2["sig_centroid_lock"]
        )
    )
    sig_sg21_all = int(bool(v2["sig_env"] or sig_sg21_behavior))

    return {
        **v2,
        "ua_ios_webkit": ua_ios_webkit,
        "keydown_total": keydown_total,
        "keydown_per_syl_bp": keydown_per_syl_bp,
        "input_events": input_events,
        "bulk_no_kd_fields": bulk_no_kd_fields,
        "sig_bulk_paste_or_fill": sig_bulk_paste_or_fill,
        "ios_jamo_direct_ok": ios_jamo_direct_ok,
        "sig_ime_bypass_v21": sig_ime_bypass_v21,
        "diag_chunk_dictation_candidate": diag_chunk_dictation_candidate,
        "sig_sg21_behavior": sig_sg21_behavior,
        "sig_sg21_all": sig_sg21_all,
    }


def score_m5_kinematics_diagnostic_row(
    row: dict,
    *,
    dt_cv_floor: float = 0.14,
    tail_share_floor: float = 0.55,
) -> dict:
    """Compute observational Roadmap M5 §2-2 phase-2 micro-kinematics signals (never auto-flags ahead of M6 human baseline)."""
    v2 = score_paradata_v2_row(row)
    touch_session = _as_int(v2.get("touch_session"))
    kbd_session = _as_int(v2.get("kbd_session"))
    used_switch = _as_int(row.get("used_switch"))
    pointer_moves = _as_int(row.get("pointer_moves"))

    is_pointer_eligible = int(
        touch_session == 0 and kbd_session == 0 and used_switch == 0 and pointer_moves >= 10
    )
    move_dt_cv = _as_float(row.get("move_dt_cv"), default=1.0)
    fitts_tail = _as_float(row.get("fitts_tail_time_share"), default=0.5)
    click_spread = _as_float(row.get("click_norm_spread"), default=0.1)

    diag_uniform_dt = int(bool(is_pointer_eligible and move_dt_cv < dt_cv_floor))
    diag_non_fitts_tail = int(bool(is_pointer_eligible and fitts_tail < tail_share_floor))
    diag_m5_uniform_kinematics = int(bool(diag_uniform_dt or diag_non_fitts_tail))

    return {
        **v2,
        "move_dt_cv": round(move_dt_cv, 4),
        "fitts_tail_time_share": round(fitts_tail, 4),
        "click_norm_spread": round(click_spread, 4),
        "diag_uniform_dt": diag_uniform_dt,
        "diag_non_fitts_tail": diag_non_fitts_tail,
        "diag_m5_uniform_kinematics": diag_m5_uniform_kinematics,
    }


def summarize_paradata(rows: list[dict], group_key: str = "cohort") -> list[dict]:
    annotated = [score_paradata_row(r) for r in rows]
    groups: list[str] = []
    for r in annotated:
        g = str(r.get(group_key) or "all")
        if g not in groups:
            groups.append(g)

    out: list[dict] = []
    for g in groups:
        sub = [r for r in annotated if str(r.get(group_key) or "all") == g]
        n = len(sub)
        if not n:
            continue

        def pct(col: str) -> float:
            return round(100.0 * sum(int(r[col]) for r in sub) / n, 2)

        fail_rate = sum(int(r["sig_trap_fail"]) for r in sub) / n
        two_trap_proj = round(100.0 * (1.0 - (1.0 - fail_rate) ** 2), 2)
        out.append(
            {
                group_key: g,
                "n": n,
                "content_only_pct": pct("sig_content"),
                "cognitive_trap_fail_pct": pct("sig_trap_fail"),
                "cognitive_trap_nonpass_pct": pct("sig_trap_nonpass"),
                "two_trap_projected_pct": two_trap_proj,
                "paradata_env_pct": pct("sig_env"),
                "paradata_pointer_pct": pct("sig_pointer"),
                "paradata_cadence_pct": pct("sig_cadence"),
                "paradata_behavior_only_pct": pct("sig_paradata_behavior_only"),
                "paradata_all_pct": pct("sig_paradata_all"),
                "combined_stealth_pct": pct("sig_combined_stealth"),
                "combined_hardened_pct": pct("sig_combined_all"),
                "na_switch_audit_count": sum(int(r["sig_switch_audit"]) for r in sub),
            }
        )
    return out


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("paradata_csv", type=Path)
    parser.add_argument("--group-by", default="replay_mode")
    args = parser.parse_args()
    with args.paradata_csv.open("r", encoding="utf-8-sig", newline="") as fh:
        rows = list(csv.DictReader(fh))
    print(json.dumps(summarize_paradata(rows, group_key=args.group_by), ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
