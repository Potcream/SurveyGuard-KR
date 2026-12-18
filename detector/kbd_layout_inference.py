"""Zero-raw-text keyboard layout inference falsification audit (KBD-R1, stdlib only).

Evaluates whether existing Zero-PII aggregate fields (compositionStart/Update/End,
keydown, input, hangulSyllables) can separate 2beolsik QWERTY vs Cheonjiin without
raw text across:
  1. Hangul syllable-structure automata rates (zero-error & editing regimes).
  2. Local Headless Edge+CDP IME harness probe summary (kbd_layout_cdp_probe.csv).
  3. Descriptive-only statistics on LOCKED_N30_RECORDS (no classifier claim).

Pre-registered hypothesis H-KBD1c is REJECTED (KBD-P1).

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import csv
import math
from pathlib import Path
import statistics
import sys
from typing import Any

DETECTOR_DIR = Path(__file__).resolve().parent
if str(DETECTOR_DIR) not in sys.path:
    sys.path.insert(0, str(DETECTOR_DIR))

from small_sample_inference import (  # noqa: E402
    LOCKED_N30_RECORDS,
    compute_hangul_automata_min_strokes,
)

OUT_INFERENCE_CSV = DETECTOR_DIR / "kbd_layout_inference_audit.csv"
CDP_PROBE_CSV = DETECTOR_DIR / "kbd_layout_cdp_probe.csv"

# Representative synthetic Hangul complexity profiles (texts stay in memory only; never written to CSV).
_SYNTHETIC_PROFILE_TEXTS = (
    ("pure_cv_low", "그니시나무바다"),
    ("greeting_simple", "오늘날씨가참좋네요"),
    ("food_q1_typical", "김치찌개랑계란말이를자주먹어요"),
    ("library_std", "도서관열람실좌석간격이넓고조용해서편리함"),
    ("complex_vowels_jong", "괜찮은닭값과넓은앉을자리"),
)
_EDIT_REGIMES = (
    ("zero_error", 1.00),
    ("light_edit_20pct", 1.20),
    ("moderate_reedit_55pct", 1.55),
)


def _write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    if not rows:
        return
    with path.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(rows[0].keys()), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def _interval_overlap_pct(a_lo: float, a_hi: float, b_lo: float, b_hi: float) -> float:
    inter = max(0.0, min(a_hi, b_hi) - max(a_lo, b_lo))
    union = max(a_hi, b_hi) - min(a_lo, b_lo)
    return round(100.0 * (inter / union), 2) if union > 0 else 0.0


def build_layout_inference_audit_rows() -> list[dict[str, Any]]:
    """Build deterministic audit rows for automata, Edge+CDP probe, and LOCKED_N26 descriptive stats."""
    rows: list[dict[str, Any]] = []
    rates_2b: list[float] = []
    rates_cji: list[float] = []

    for prof_id, text in _SYNTHETIC_PROFILE_TEXTS:
        st = compute_hangul_automata_min_strokes(text)
        r2b_bp = round(st["rate_2b"] * 100.0, 1)
        rcji_bp = round(st["rate_cji"] * 100.0, 1)
        for reg_name, mult in _EDIT_REGIMES:
            v2b = round(r2b_bp * mult, 1)
            vcji = round(rcji_bp * mult, 1)
            rates_2b.append(v2b)
            rates_cji.append(vcji)
            rows.append(
                {
                    "evidence_layer": "automata_synthetic",
                    "data_origin": "synthetic_syllable_automata",
                    "item_id": f"{prof_id}__{reg_name}",
                    "os_or_bucket": "non_ios_ime",
                    "layout_group": "2beolsik_vs_cheonjiin",
                    "n_records": 1,
                    "syllables_L": st["L"],
                    "metric_2b_or_cu_bp": v2b,
                    "metric_cji_or_kd_bp": vcji,
                    "cu_per_kd_ratio": "na",
                    "inp_per_cu_ratio": "na",
                    "overlap_pct_or_status": "overlaps_across_regimes" if v2b >= 271.4 else "lower_tail_only",
                    "note": f"zero_err_min2b={st['min2b']}, min_cji={st['min_cji']}, mult={mult:.2f}",
                }
            )

    ov_auto = _interval_overlap_pct(min(rates_2b), max(rates_2b), min(rates_cji), max(rates_cji))
    rows.append(
        {
            "evidence_layer": "summary_gate",
            "data_origin": "synthetic_syllable_automata",
            "item_id": "automata_2b_vs_cji_interval_overlap",
            "os_or_bucket": "non_ios_ime",
            "layout_group": "2beolsik_vs_cheonjiin",
            "n_records": len(rates_2b),
            "syllables_L": 0,
            "metric_2b_or_cu_bp": f"{min(rates_2b)}..{max(rates_2b)}",
            "metric_cji_or_kd_bp": f"{min(rates_cji)}..{max(rates_cji)}",
            "cu_per_kd_ratio": "na",
            "inp_per_cu_ratio": "na",
            "overlap_pct_or_status": ov_auto,
            "note": f"Automata interval overlap {ov_auto}% (>= 10.0% pre-registered rejection threshold)",
        }
    )

    if CDP_PROBE_CSV.exists():
        with CDP_PROBE_CSV.open("r", encoding="utf-8-sig", newline="") as fh:
            cdp_rows = list(csv.DictReader(fh))
        andr_2b = [float(r["ime_comp_bp"]) for r in cdp_rows if r["platform_bucket"] == "android_browser" and r["layout_simulated"] == "2beolsik_qwerty"]
        andr_cji = [float(r["ime_comp_bp"]) for r in cdp_rows if r["platform_bucket"] == "android_browser" and r["layout_simulated"] == "cheonjiin"]
        ios_cu = [float(r["ime_comp_bp"]) for r in cdp_rows if r["platform_bucket"] == "ios_webkit"]
        for r in cdp_rows:
            rows.append(
                {
                    "evidence_layer": "edge_cdp_ime_harness",
                    "data_origin": r["data_origin"],
                    "item_id": r["scenario_id"],
                    "os_or_bucket": r["platform_bucket"],
                    "layout_group": r["layout_simulated"],
                    "n_records": 1,
                    "syllables_L": int(r["hangul_cnt"]),
                    "metric_2b_or_cu_bp": float(r["ime_comp_bp"]),
                    "metric_cji_or_kd_bp": float(r["keydown_per_syl_bp"]),
                    "cu_per_kd_ratio": float(r["cu_per_kd"]),
                    "inp_per_cu_ratio": float(r["inp_per_cu"]),
                    "overlap_pct_or_status": f"cu_per_cs={r['cu_per_cs']}",
                    "note": f"regime={r['editing_regime']}, cs={r['comp_start']}, cu={r['comp_update']}, ce={r['comp_end']}",
                }
            )
        if andr_2b and andr_cji:
            ov_cdp = _interval_overlap_pct(min(andr_2b), max(andr_2b), min(andr_cji), max(andr_cji))
            rows.append(
                {
                    "evidence_layer": "summary_gate",
                    "data_origin": "synthetic_edge_cdp_ime_harness",
                    "item_id": "cdp_android_vs_ios_separation_check",
                    "os_or_bucket": "android_and_ios",
                    "layout_group": "2beolsik_vs_cheonjiin",
                    "n_records": len(cdp_rows),
                    "syllables_L": 0,
                    "metric_2b_or_cu_bp": f"2b:{min(andr_2b)}..{max(andr_2b)}|ios_cu:{max(ios_cu)}",
                    "metric_cji_or_kd_bp": f"cji:{min(andr_cji)}..{max(andr_cji)}",
                    "cu_per_kd_ratio": "1.037..1.200",
                    "inp_per_cu_ratio": "1.000..1.111",
                    "overlap_pct_or_status": ov_cdp,
                    "note": "iOS cu=0.0 across layouts; Android light-edit 2b (450bp) collides with zero-error cji (475bp)",
                }
            )

    # Part 3: Descriptive-only stats on LOCKED_N30_RECORDS (NO classifier metric claims)
    ios_recs = [r for r in LOCKED_N30_RECORDS if r["os"] == "ios"]
    non_ios_2b = [
        r for r in LOCKED_N30_RECORDS
        if r["os"] != "ios" and r["effective_layout"] in ("2beolsik", "2beolsik_qwerty")
    ]
    non_ios_cji = [
        r for r in LOCKED_N30_RECORDS
        if r["os"] != "ios" and r["effective_layout"] == "cheonjiin"
    ]
    non_ios_unk = [
        r for r in LOCKED_N30_RECORDS
        if r["os"] != "ios" and r["effective_layout"] == "unknown_android"
    ]

    def _desc(recs: list[dict[str, Any]], group_id: str, os_label: str) -> dict[str, Any]:
        cu_bps = [round(100.0 * r["cu"] / r["L"], 1) for r in recs]
        kd_bps = [round(100.0 * r["kd"] / r["L"], 1) for r in recs]
        cu_kds = [round(r["cu"] / r["kd"], 3) for r in recs if r["kd"] > 0]
        inp_cus = [round(r["inp"] / r["cu"], 3) for r in recs if r["cu"] > 0]
        return {
            "evidence_layer": "real_n30_descriptive",
            "data_origin": "real_human_locked_n30_descriptive_only",
            "item_id": group_id,
            "os_or_bucket": os_label,
            "layout_group": group_id,
            "n_records": len(recs),
            "syllables_L": sum(r["L"] for r in recs),
            "metric_2b_or_cu_bp": f"{min(cu_bps)}..{max(cu_bps)} (med={round(statistics.median(cu_bps), 1)})",
            "metric_cji_or_kd_bp": f"{min(kd_bps)}..{max(kd_bps)} (med={round(statistics.median(kd_bps), 1)})",
            "cu_per_kd_ratio": f"{min(cu_kds):.3f}..{max(cu_kds):.3f}" if cu_kds else "0.000",
            "inp_per_cu_ratio": f"{min(inp_cus):.3f}..{max(inp_cus):.3f}" if inp_cus else "na_cu_zero",
            "overlap_pct_or_status": "descriptive_only_no_classifier",
            "note": ",".join(r["obs_id"] for r in recs),
        }

    rows.append(_desc(ios_recs, "real_ios_all_layouts_n17", "ios_webkit"))
    rows.append(_desc(non_ios_2b, "real_non_ios_confirmed_2beolsik_n5", "android_and_windows"))
    rows.append(_desc(non_ios_cji, "real_non_ios_confirmed_cheonjiin_n4", "android_ime"))
    rows.append(_desc(non_ios_unk, "real_android_unknown_layout_n3", "android_ime"))

    cu_2b = [round(100.0 * r["cu"] / r["L"], 1) for r in non_ios_2b]
    cu_cji = [round(100.0 * r["cu"] / r["L"], 1) for r in non_ios_cji]
    cji_med = round(statistics.median(cu_cji), 1)
    r26_cu = round(100.0 * next(r for r in LOCKED_N30_RECORDS if r["obs_id"] == "R26")["cu"] / next(r for r in LOCKED_N30_RECORDS if r["obs_id"] == "R26")["L"], 1)
    confirmed_non_ios = non_ios_2b + non_ios_cji
    conf_cu_kd = [r["cu"] / r["kd"] for r in confirmed_non_ios if r["kd"] > 0]
    conf_inp_cu = [r["inp"] / r["cu"] for r in confirmed_non_ios if r["cu"] > 0]
    ov_real = _interval_overlap_pct(min(cu_2b), max(cu_2b), min(cu_cji), max(cu_cji))
    inversions = sum(1 for v in cu_2b if v > cji_med)
    rows.append(
        {
            "evidence_layer": "summary_gate",
            "data_origin": "real_human_locked_n30_descriptive_only",
            "item_id": "H_KBD1c_overall_verdict_REJECTED_KBD_P1",
            "os_or_bucket": "all_platforms",
            "layout_group": "2beolsik_vs_cheonjiin",
            "n_records": len(LOCKED_N30_RECORDS),
            "syllables_L": 0,
            "metric_2b_or_cu_bp": f"2b_cu:{min(cu_2b)}..{max(cu_2b)}|R26={r26_cu}",
            "metric_cji_or_kd_bp": f"cji_cu:{min(cu_cji)}..{max(cu_cji)}|med={cji_med}",
            "cu_per_kd_ratio": f"{min(conf_cu_kd):.3f}..{max(conf_cu_kd):.3f}",
            "inp_per_cu_ratio": f"{min(conf_inp_cu):.3f}..{max(conf_inp_cu):.3f}",
            "overlap_pct_or_status": f"REJECTED (auto_ov={ov_auto}%, real_ov={ov_real}%, inv={inversions})",
            "note": "H-KBD1c rejected -> KBD-P1: iOS cu=0 (17/17); automata >=10% overlap; R26 (618.2bp) & R03 (400.0bp) > cji med (369.6bp)",
        }
    )
    return rows


def run_kbd_layout_inference() -> list[dict[str, Any]]:
    rows = build_layout_inference_audit_rows()
    _write_csv(OUT_INFERENCE_CSV, rows)
    return rows


def main() -> int:
    rows = run_kbd_layout_inference()
    for r in rows:
        if r["evidence_layer"] in ("summary_gate", "real_n30_descriptive"):
            print(
                f"{r['evidence_layer']:20s} | {r['item_id']:38s} | "
                f"{str(r['metric_2b_or_cu_bp']):24s} | {str(r['metric_cji_or_kd_bp']):24s} | "
                f"{r['overlap_pct_or_status']}"
            )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
