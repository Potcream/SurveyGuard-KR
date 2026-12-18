"""Analyze Track C-2 90 Edge+CDP sessions + 2026-12-16 initial real n=19 strata audit + threshold sweep."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
DETECTOR_DIR = ROOT_DIR / "detector"
TRACKC2_DIR = Path(__file__).resolve().parent
RAW_JSON = TRACKC2_DIR / "trackc2_raw.json"
OUT_SUMMARY = TRACKC2_DIR / "trackc2_summary.csv"
OUT_SWEEP = TRACKC2_DIR / "trackc2_threshold_sweep.csv"
OUT_REAL19 = TRACKC2_DIR / "trackc2_real19_audit.csv"

for p in (str(DETECTOR_DIR),):
    if p not in sys.path:
        sys.path.insert(0, p)

from paradata import score_paradata_v21_candidate_row, score_paradata_v2_row  # noqa: E402


# Exact strata/ranges published in docs/cohort-early-findings-ko.md (2026-12-16 initial n=19 real human responses: 16 external + 3 researcher self-experiments).
REAL19_STRATA = [
    {"stratum": "ios_iphone_min_bound", "n_represented": 13, "sample_type": "real_peer_min", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 240, "hangul_cnt": 15, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "ios_iphone_max_bound", "n_represented": 13, "sample_type": "real_peer_max", "ua_ios_webkit": 1, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 700, "hangul_cnt": 15, "input_events": 75, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "pc_2beolsik_min_bound", "n_represented": 3, "sample_type": "real_peer_min", "ua_ios_webkit": 0, "touch_session": 0, "ime_comp_bp": 300, "keydown_per_syl_bp": 300, "hangul_cnt": 15, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_cheonjiin_self", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 331, "keydown_per_syl_bp": 331, "hangul_cnt": 16, "input_events": 45, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_qwerty_self", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 265, "keydown_per_syl_bp": 265, "hangul_cnt": 17, "input_events": 40, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "android_moakey_self", "n_represented": 1, "sample_type": "researcher_self", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 114, "keydown_per_syl_bp": 150, "hangul_cnt": 14, "input_events": 18, "bulk_no_kd_fields": 0, "paste_count": 0},
    {"stratum": "q2_clipboard_panel_paste", "n_represented": 1, "sample_type": "real_peer_q2", "ua_ios_webkit": 0, "touch_session": 1, "ime_comp_bp": 0, "keydown_per_syl_bp": 0, "keydown_total": 0, "hangul_cnt": 10, "input_events": 1, "bulk_no_kd_fields": 1, "paste_count": 0},
]


def _normalize_row(r: dict) -> dict:
    return {
        **r,
        "variant": "D",
        "check_status": "pass",
        "consistency": "ok",
        "used_switch": 0,
        "elapsed_ms": r.get("elapsed_ms", 22000),
        "min_screen_ms": r.get("min_screen_ms", 2100),
        "cv_screen_ms": r.get("cv_screen_ms", 0.25),
        "pointer_moves": r.get("pointer_moves", 0 if int(r.get("touch_session", 0)) else 100),
        "trusted_clicks": r.get("trusted_clicks", 5),
        "zero_coord_clicks": r.get("zero_coord_clicks", 0),
        "webdriver": r.get("webdriver", 0),
        "ua_headless": r.get("ua_headless", 0),
        "device_mismatch": r.get("device_mismatch", 0),
        "hover_ms_med": r.get("hover_ms_med", 0 if int(r.get("touch_session", 0)) else 220),
        "mean_centroid_px": r.get("mean_centroid_px", 8.5),
        "response": "[]",
    }


def analyze() -> tuple[list[dict], list[dict], list[dict]]:
    if not RAW_JSON.exists():
        raise FileNotFoundError(f"Missing {RAW_JSON}; run node benchmark/trackc2/driver_trackc2.cjs first")
    records = json.loads(RAW_JSON.read_text(encoding="utf-8"))
    if len(records) != 90:
        raise RuntimeError(f"Expected 90 Track C-2 sessions, got {len(records)}")

    cohorts: list[str] = []
    for r in records:
        if r["cohort"] not in cohorts:
            cohorts.append(r["cohort"])

    summary_rows: list[dict] = []
    for c in cohorts:
        sub = [_normalize_row(r) for r in records if r["cohort"] == c]
        n = len(sub)
        s_v20 = [score_paradata_v2_row(r) for r in sub]
        s_naive = [score_paradata_v21_candidate_row(r, ime_comp_floor_bp=50, ios_keydown_floor_bp=1) for r in sub]
        s_cand = [score_paradata_v21_candidate_row(r, ime_comp_floor_bp=50, ios_keydown_floor_bp=180) for r in sub]

        def avg(key: str) -> float:
            return round(sum(float(r[key]) for r in sub) / n, 2)

        def pct(rows: list[dict], key: str) -> float:
            return round(100.0 * sum(int(x[key]) for x in rows) / n, 2)

        summary_rows.append(
            {
                "cohort": c,
                "n": n,
                "touch_pct": pct(sub, "touch_session"),
                "ios_ua_pct": pct(sub, "ua_ios_webkit"),
                "mean_ime_comp_bp": avg("ime_comp_bp"),
                "mean_keydown_per_syl_bp": avg("keydown_per_syl_bp"),
                "mean_input_per_syl_bp": avg("input_per_syl_bp"),
                "mean_bulk_no_kd_fields": avg("bulk_no_kd_fields"),
                "sg20_flagged_pct": pct(s_v20, "sig_sg2_all"),
                "sg21_naive_flagged_pct": pct(s_naive, "sig_sg21_all"),
                "sg21_cand_flagged_pct": pct(s_cand, "sig_sg21_all"),
                "sg21_bulk_paste_pct": pct(s_cand, "sig_bulk_paste_or_fill"),
                "sg21_ime_bypass_pct": pct(s_cand, "sig_ime_bypass_v21"),
                "sg21_diag_chunk_mic_pct": pct(s_cand, "diag_chunk_dictation_candidate"),
            }
        )

    with OUT_SUMMARY.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)

    by_cohort = {c: [_normalize_row(r) for r in records if r["cohort"] == c] for c in cohorts}
    sweep_rows: list[dict] = []
    for kd_floor in (50, 100, 140, 180, 200, 220, 250):
        for ime_floor in (30, 50, 80, 100, 130):
            def rate(cname: str) -> float:
                arr = [
                    score_paradata_v21_candidate_row(r, ime_comp_floor_bp=ime_floor, ios_keydown_floor_bp=kd_floor)["sig_sg21_all"]
                    for r in by_cohort[cname]
                ]
                return round(100.0 * sum(arr) / len(arr), 2)

            sweep_rows.append(
                {
                    "ios_keydown_floor_bp": kd_floor,
                    "ime_comp_floor_bp": ime_floor,
                    "human_ios_fpr_pct": rate("human_ios_webkit_jamo"),
                    "human_moakey_fpr_pct": rate("human_android_moakey_touch"),
                    "cua_spoof_kd_catch_pct": rate("cua_spoofed_keydown_char"),
                    "clip_panel_catch_pct": rate("mobile_clipboard_panel_paste"),
                    "cua_hardened_catch_pct": rate("cua_hardened_bezier_char"),
                }
            )

    with OUT_SWEEP.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(sweep_rows[0].keys()))
        w.writeheader()
        w.writerows(sweep_rows)

    real_rows: list[dict] = []
    for st in REAL19_STRATA:
        nr = _normalize_row(st)
        v20 = score_paradata_v2_row(nr)
        v21 = score_paradata_v21_candidate_row(nr, ime_comp_floor_bp=50, ios_keydown_floor_bp=180)
        real_rows.append(
            {
                "stratum": st["stratum"],
                "n_represented": st["n_represented"],
                "sample_type": st["sample_type"],
                "ime_comp_bp": st["ime_comp_bp"],
                "keydown_per_syl_bp": st["keydown_per_syl_bp"],
                "sg20_flagged": v20["sig_sg2_all"],
                "sg21_cand_flagged": v21["sig_sg21_all"],
                "sg21_bulk_paste": v21["sig_bulk_paste_or_fill"],
                "sg21_ios_direct_ok": v21["ios_jamo_direct_ok"],
            }
        )

    with OUT_REAL19.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(real_rows[0].keys()))
        w.writeheader()
        w.writerows(real_rows)

    return summary_rows, sweep_rows, real_rows


def main() -> int:
    summary, _, real19 = analyze()
    print("=== TRACK C-2 (90 EDGE+CDP SESSIONS) ===")
    for r in summary:
        print(
            f"{r['cohort']:28s} | comp_bp={r['mean_ime_comp_bp']:5.1f} | kd_bp={r['mean_keydown_per_syl_bp']:5.1f} | "
            f"SG2.0={r['sg20_flagged_pct']:5.1f}% | SG2.1naive={r['sg21_naive_flagged_pct']:5.1f}% | "
            f"SG2.1cand={r['sg21_cand_flagged_pct']:5.1f}% (bulk={r['sg21_bulk_paste_pct']:5.1f}%)"
        )
    print("\n=== 2026-12-16 INITIAL REAL n=19 STRATA AUDIT (docs/cohort-early-findings-ko.md) ===")
    for r in real19:
        print(
            f"{r['stratum']:25s} (n={r['n_represented']:2d}, {r['sample_type']:15s}) | "
            f"SG2.0={r['sg20_flagged']} | SG2.1cand={r['sg21_cand_flagged']} (ios_ok={r['sg21_ios_direct_ok']}, bulk={r['sg21_bulk_paste']})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
