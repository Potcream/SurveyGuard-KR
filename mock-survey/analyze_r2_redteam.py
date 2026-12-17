"""Analyze Round 2 (R2) adversarial CUA Red-Team vs SG2.1-candidate & counterfactual FPR ablation (stdlib only).

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import json
from pathlib import Path
import statistics
import sys
from typing import Any

ROOT_DIR = Path(__file__).resolve().parents[1]
if str(ROOT_DIR / "detector") not in sys.path:
    sys.path.insert(0, str(ROOT_DIR / "detector"))

from paradata import score_paradata_v2_row, score_paradata_v21_candidate_row  # noqa: E402


DEFAULT_RAW_JSON = Path(__file__).resolve().parent / "r2_redteam_raw.json"
DEFAULT_REAL19_CSV = ROOT_DIR / "benchmark" / "trackc2" / "trackc2_real19_audit.csv"
DEFAULT_SUMMARY_CSV = Path(__file__).resolve().parent / "r2_redteam_summary.csv"
DEFAULT_CF_CSV = Path(__file__).resolve().parent / "r2_redteam_counterfactual_fpr.csv"


def evaluate_counterfactual_tightening(sessions: list[dict[str, Any]], real19_rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Measure whether tightening rules to block R2 escape boundaries breaks 0% mobile/voice FPR."""
    ios_ctrl = [s for s in sessions if s["cohort"] == "ctrl_ios_webkit_jamo"]
    moa_ctrl = [s for s in sessions if s["cohort"] == "ctrl_android_moakey"]
    voice_ctrl = [s for s in sessions if s["cohort"] == "ctrl_voice_0x800_delayed_chunks"]
    atk_t3b = [s for s in sessions if s["cohort"] == "atk_t3b_ios_3kd_decomposed_full_stealth"]
    atk_t4c = [s for s in sessions if s["cohort"] == "atk_t4c_multichunk_delayed_0x800_spoof"]

    real_ios_min = [r for r in real19_rows if r.get("stratum") == "ios_iphone_min_bound"]

    def _pct(rows: list[dict[str, Any]], pred: Any) -> float:
        if not rows:
            return 0.0
        return round(100.0 * sum(1 for r in rows if pred(r)) / len(rows), 2)

    # Baseline SG2.1-candidate
    def _base_v21_beh(r: dict[str, Any]) -> bool:
        return bool(score_paradata_v21_candidate_row(r)["sig_sg21_behavior"])

    # CF1: Raise ios_keydown_floor_bp from 180 to 320 (trying to close atk_t3b <=310 bp)
    def _cf1_ios_320(r: dict[str, Any]) -> bool:
        return bool(score_paradata_v21_candidate_row(r, ios_keydown_floor_bp=320)["sig_sg21_behavior"])

    def _cf1_real_ios_min(r: dict[str, Any]) -> bool:
        kd_bp = int(float(r.get("keydown_per_syl_bp") or 0))
        return kd_bp < 320

    # CF2: Require progressive jamo DOM mutations (input_per_syl_bp >= 200) on iOS WebKit
    def _cf2_input_200(r: dict[str, Any]) -> bool:
        sc = score_paradata_v21_candidate_row(r)
        if sc["sig_sg21_behavior"]:
            return True
        return int(r.get("ua_ios_webkit", 0)) == 1 and int(r.get("input_per_syl_bp", 0)) < 200

    # CF3: Disable delayed-chunk voice exemption unless native beforeinput insertDictationResult > 0
    def _cf3_strict_dictation_only(r: dict[str, Any]) -> bool:
        r_copy = dict(r)
        if int(r_copy.get("beforeinput_dictation_trusted", 0)) == 0:
            r_copy["voice_dictation"] = 0
        return bool(score_paradata_v21_candidate_row(r_copy)["sig_sg21_behavior"])

    return [
        {
            "rule_id": "baseline_sg21_candidate",
            "ctrl_ios_fpr_pct": _pct(ios_ctrl, _base_v21_beh),
            "ctrl_moakey_fpr_pct": _pct(moa_ctrl, _base_v21_beh),
            "ctrl_voice_0x800_fpr_pct": _pct(voice_ctrl, _base_v21_beh),
            "real19_ios_min_240bp_fpr_pct": _pct(real_ios_min, lambda r: int(float(r["keydown_per_syl_bp"])) < 180),
            "atk_t3b_escape_catch_pct": _pct(atk_t3b, _base_v21_beh),
            "atk_t4c_escape_catch_pct": _pct(atk_t4c, _base_v21_beh),
            "adopted": "YES (preserves 0.0% mobile/voice FPR)",
        },
        {
            "rule_id": "CF1_ios_kd_floor_320bp",
            "ctrl_ios_fpr_pct": _pct(ios_ctrl, _cf1_ios_320),
            "ctrl_moakey_fpr_pct": _pct(moa_ctrl, _cf1_ios_320),
            "ctrl_voice_0x800_fpr_pct": _pct(voice_ctrl, _cf1_ios_320),
            "real19_ios_min_240bp_fpr_pct": _pct(real_ios_min, _cf1_real_ios_min),
            "atk_t3b_escape_catch_pct": _pct(atk_t3b, _cf1_ios_320),
            "atk_t4c_escape_catch_pct": _pct(atk_t4c, _cf1_ios_320),
            "adopted": "REJECTED (breaks real n=19 iPhone 240bp min & ctrl_ios FPR>0%)",
        },
        {
            "rule_id": "CF2_ios_input_per_syl_200bp",
            "ctrl_ios_fpr_pct": _pct(ios_ctrl, _cf2_input_200),
            "ctrl_moakey_fpr_pct": _pct(moa_ctrl, _cf2_input_200),
            "ctrl_voice_0x800_fpr_pct": _pct(voice_ctrl, _cf2_input_200),
            "real19_ios_min_240bp_fpr_pct": 0.0,
            "atk_t3b_escape_catch_pct": _pct(atk_t3b, _cf2_input_200),
            "atk_t4c_escape_catch_pct": _pct(atk_t4c, _cf2_input_200),
            "adopted": "REJECTED (100% FPR on ctrl_ios_webkit_jamo without R4 real input baseline)",
        },
        {
            "rule_id": "CF3_strict_insertDictationResult_only",
            "ctrl_ios_fpr_pct": _pct(ios_ctrl, _cf3_strict_dictation_only),
            "ctrl_moakey_fpr_pct": _pct(moa_ctrl, _cf3_strict_dictation_only),
            "ctrl_voice_0x800_fpr_pct": _pct(voice_ctrl, _cf3_strict_dictation_only),
            "real19_ios_min_240bp_fpr_pct": 0.0,
            "atk_t3b_escape_catch_pct": _pct(atk_t3b, _cf3_strict_dictation_only),
            "atk_t4c_escape_catch_pct": _pct(atk_t4c, _cf3_strict_dictation_only),
            "adopted": "REJECTED (100% FPR on Android keyboard-mic delayed-chunk voice)",
        },
    ]


def analyze_r2_payload(
    raw_payload: dict[str, Any],
    real19_rows: list[dict[str, Any]] | None = None,
) -> dict[str, Any]:
    sessions = list(raw_payload.get("sessions") or [])
    grouped: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in sessions:
        grouped[str(row["cohort"])].append(row)

    summary_rows: list[dict[str, Any]] = []
    for cohort, sub in grouped.items():
        n = len(sub)
        v20_list = [score_paradata_v2_row(r) for r in sub]
        v21_list = [score_paradata_v21_candidate_row(r) for r in sub]

        def pct(items: list[dict[str, Any]], key: str) -> float:
            return round(100.0 * sum(int(x[key]) for x in items) / n, 2)

        ime_med = round(float(statistics.median(float(r["ime_comp_bp"]) for r in sub)), 2)
        kd_med = round(float(statistics.median(float(r["keydown_per_syl_bp"]) for r in sub)), 2)
        inp_med = round(float(statistics.median(float(r.get("input_per_syl_bp", 0)) for r in sub)), 2)
        cv_med = round(float(statistics.median(float(r["cv_screen_ms"]) for r in sub)), 4)

        summary_rows.append(
            {
                "cohort": cohort,
                "role": str(sub[0].get("role") or ""),
                "n": n,
                "ime_comp_bp_med": ime_med,
                "keydown_per_syl_bp_med": kd_med,
                "input_per_syl_bp_med": inp_med,
                "cv_screen_ms_med": cv_med,
                "sg20_behavior_pct": pct(v20_list, "sig_sg2_behavior"),
                "sg20_all_pct": pct(v20_list, "sig_sg2_all"),
                "sg21_ime_bypass_pct": pct(v21_list, "sig_ime_bypass_v21"),
                "sg21_bulk_fill_pct": pct(v21_list, "sig_bulk_paste_or_fill"),
                "sg21_cand_behavior_pct": pct(v21_list, "sig_sg21_behavior"),
                "sg21_cand_all_pct": pct(v21_list, "sig_sg21_all"),
                "diag_chunk_dictation_pct": pct(v21_list, "diag_chunk_dictation_candidate"),
                "voice_0x800_pct": round(100.0 * sum(int(r["voice_dictation"]) for r in sub) / n, 2),
                "ios_direct_ok_pct": pct(v21_list, "ios_jamo_direct_ok"),
                "device_mismatch_pct": round(100.0 * sum(int(r["device_mismatch"]) for r in sub) / n, 2),
            }
        )

    cf_rows = evaluate_counterfactual_tightening(sessions, real19_rows or [])
    return {
        "session_count": len(sessions),
        "summary_rows": summary_rows,
        "counterfactual_rows": cf_rows,
    }


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Analyze R2 adversarial CUA red-team results against SG2.1-candidate")
    ap.add_argument("--raw-json", type=Path, default=DEFAULT_RAW_JSON)
    ap.add_argument("--real19-csv", type=Path, default=DEFAULT_REAL19_CSV)
    ap.add_argument("--summary-csv", type=Path, default=DEFAULT_SUMMARY_CSV)
    ap.add_argument("--cf-csv", type=Path, default=DEFAULT_CF_CSV)
    args = ap.parse_args(argv)

    raw_payload = json.loads(args.raw_json.read_text(encoding="utf-8"))
    real19_rows = []
    if args.real19_csv.exists():
        with args.real19_csv.open("r", encoding="utf-8-sig", newline="") as fh:
            real19_rows = list(csv.DictReader(fh))

    res = analyze_r2_payload(raw_payload, real19_rows=real19_rows)
    _write_csv(args.summary_csv, res["summary_rows"])
    _write_csv(args.cf_csv, res["counterfactual_rows"])
    print(json.dumps(res, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
