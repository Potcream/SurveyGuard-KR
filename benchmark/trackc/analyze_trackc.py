"""Analyze Track C 75 Edge+CDP sessions (SG1 vs M5 Centroid vs SG2 Korean IME & Micro-Kinematics)."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys

ROOT_DIR = Path(__file__).resolve().parents[2]
DETECTOR_DIR = ROOT_DIR / "detector"
TRACKC_DIR = Path(__file__).resolve().parent
RAW_JSON = TRACKC_DIR / "trackc_raw.json"
OUT_SUMMARY = TRACKC_DIR / "trackc_summary.csv"

for p in (str(DETECTOR_DIR),):
    if p not in sys.path:
        sys.path.insert(0, p)

from paradata import score_paradata_row  # noqa: E402


def score_sg2_telemetry(r: dict) -> dict:
    """Compute Gen-1, Gen-1.5 (centroid), and Gen-2 (SG2 touch-aware IME+hover+centroid) flags."""
    # Gen-1 SG1 rule (via score_paradata_row)
    g1_row = {
        "id": r["id"],
        "variant": "D",
        "check_status": "pass",
        "consistency": "ok",
        "used_switch": 0,
        "elapsed_ms": r["elapsed_ms"],
        "min_screen_ms": r["min_screen_ms"],
        "cv_screen_ms": r["cv_screen_ms"],
        "pointer_moves": r["pointer_moves"],
        "zero_coord_clicks": r["zero_coord_clicks"],
        "paste_count": r["paste_count"],
        "webdriver": r["webdriver"],
        "ua_headless": r["ua_headless"],
        "device_mismatch": r["device_mismatch"],
        "response": "[]",
    }
    gen1_flagged = int(score_paradata_row(g1_row)["sig_paradata_all"])
    gen15_centroid = int(float(r["mean_centroid_px"]) <= 2.0)

    touch_session = int(r["touch_session"])
    hangul_cnt = int(r["hangul_cnt"])
    ime_comp_bp = int(r["ime_comp_bp"])
    hover_ms_med = int(r["hover_ms_med"])
    centroid_ds = int(r["centroid_px_ds"])
    trusted_clicks = int(r["trusted_clicks"])

    sg2_ime = int(hangul_cnt >= 4 and ime_comp_bp < 30)
    sg2_instant_click = int((not touch_session) and trusted_clicks >= 3 and hover_ms_med < 20)
    sg2_centroid_lock = int(trusted_clicks >= 3 and centroid_ds <= 20)
    sg2_touch_exempt_ptr = int((not touch_session) and (int(r["pointer_moves"]) == 0 or int(r["zero_coord_clicks"]) > 0 or int(r["paste_count"]) > 0))
    sg2_env_cad = int(
        int(r["webdriver"]) > 0
        or int(r["ua_headless"]) > 0
        or int(r["device_mismatch"]) > 0
        or int(r["min_screen_ms"]) < 350
        or int(r["elapsed_ms"]) < 15000
        or (float(r["cv_screen_ms"]) < 0.08 and int(r["elapsed_ms"]) < 35000)
    )
    sg2_any = int(bool(sg2_ime or sg2_instant_click or sg2_centroid_lock or sg2_touch_exempt_ptr or sg2_env_cad))

    return {
        "gen1_sg1_pct": gen1_flagged,
        "gen15_centroid_pct": gen15_centroid,
        "sg2_ime_bypass_pct": sg2_ime,
        "sg2_instant_click_pct": sg2_instant_click,
        "sg2_centroid_lock_pct": sg2_centroid_lock,
        "sg2_total_pct": sg2_any,
    }


def analyze() -> list[dict]:
    if not RAW_JSON.exists():
        raise FileNotFoundError(f"Missing {RAW_JSON}; run node benchmark/trackc/driver_trackc.cjs first")
    records = json.loads(RAW_JSON.read_text(encoding="utf-8"))
    if len(records) != 75:
        raise RuntimeError(f"Expected 75 Track C sessions, got {len(records)}")

    cohorts = []
    for r in records:
        if r["cohort"] not in cohorts:
            cohorts.append(r["cohort"])

    summary_rows: list[dict] = []
    for c in cohorts:
        sub = [r for r in records if r["cohort"] == c]
        n = len(sub)
        scored = [score_sg2_telemetry(r) for r in sub]

        def avg_num(k: str) -> float:
            return round(sum(float(r[k]) for r in sub) / n, 2)

        def rate_pct(k: str) -> float:
            return round(100.0 * sum(s[k] for s in scored) / n, 2)

        summary_rows.append(
            {
                "cohort": c,
                "n": n,
                "touch_session_pct": round(100.0 * sum(int(r["touch_session"]) for r in sub) / n, 2),
                "mean_ptr_moves": avg_num("pointer_moves"),
                "mean_ime_comp_bp": avg_num("ime_comp_bp"),
                "mean_hover_ms_med": avg_num("hover_ms_med"),
                "mean_centroid_px": avg_num("mean_centroid_px"),
                "gen1_sg1_flagged_pct": rate_pct("gen1_sg1_pct"),
                "gen15_centroid_flagged_pct": rate_pct("gen15_centroid_pct"),
                "sg2_ime_bypass_pct": rate_pct("sg2_ime_bypass_pct"),
                "sg2_instant_click_pct": rate_pct("sg2_instant_click_pct"),
                "sg2_centroid_lock_pct": rate_pct("sg2_centroid_lock_pct"),
                "sg2_total_flagged_pct": rate_pct("sg2_total_pct"),
            }
        )

    with OUT_SUMMARY.open("w", encoding="utf-8-sig", newline="") as fh:
        w = csv.DictWriter(fh, fieldnames=list(summary_rows[0].keys()))
        w.writeheader()
        w.writerows(summary_rows)
    return summary_rows


def main() -> int:
    rows = analyze()
    for r in rows:
        print(
            f"{r['cohort']:28s} | Gen1={r['gen1_sg1_flagged_pct']:5.1f}% | M5={r['gen15_centroid_flagged_pct']:5.1f}% | "
            f"SG2={r['sg2_total_flagged_pct']:5.1f}% (IME={r['sg2_ime_bypass_pct']:5.1f}%, Hover={r['sg2_instant_click_pct']:5.1f}%, "
            f"Cent={r['sg2_centroid_lock_pct']:5.1f}%, ime_bp={r['mean_ime_comp_bp']:.1f})"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
