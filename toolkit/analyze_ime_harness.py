"""SurveyGuard-KR Zero-PII real-device Korean IME & voice calibration analyzer (stdlib only).

Copyright (c) 2026 Potcream (SurveyGuard-KR).
Academic & Korean Public-Sector Direct Official Use Only (LICENSE / CC BY-NC-ND 4.0).
"""

from __future__ import annotations

import argparse
from collections import defaultdict
import csv
import io
import json
from pathlib import Path
import statistics
import sys
from typing import Any

TOOLKIT_DIR = Path(__file__).resolve().parent
if str(TOOLKIT_DIR) not in sys.path:
    sys.path.insert(0, str(TOOLKIT_DIR))

from surveyguard_cli import decode_sg2_token  # noqa: E402

ALLOWED_COHORT_LAYOUTS = frozenset(
    {"2벌식", "천지인", "모아키", "나랏글", "스와이프·자동완성 위주", "잘 모름"}
)


def _as_int(val: Any, default: int = 0) -> int:
    try:
        return int(float(val))
    except (TypeError, ValueError):
        return default


def _as_float(val: Any, default: float = 0.0) -> float:
    try:
        return float(val)
    except (TypeError, ValueError):
        return default


def _classify_ua_to_bucket(ua_raw: str, touch_flag: int) -> tuple[str, int]:
    """Map raw UA string solely to coarse platform bucket and iOS WebKit flag; never store raw UA."""
    ua = ua_raw or ""
    if "iPhone" in ua or "iPad" in ua or "iPod" in ua:
        return "ios_webkit", 1
    if "Android" in ua:
        return "android_browser", 0
    if touch_flag:
        return "other_touch", 0
    return "desktop_browser", 0


def _decode_csv_bytes(raw: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp949", "euc-kr"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    return raw.decode("utf-8", errors="replace")


def sanitize_cohort_json_payload(data: dict[str, Any], source_label: str = "cohort-json") -> dict[str, Any]:
    """Strip raw answers and raw User-Agent immediately from human-cohort-sample/v1 JSON."""
    dev = data.get("device") if isinstance(data.get("device"), dict) else {}
    ua_raw = str(data.get("user_agent") or dev.get("userAgent") or "")
    touch_flag = 1 if (data.get("touch_device") or dev.get("touch")) else 0
    bucket, ua_ios = _classify_ua_to_bucket(ua_raw, touch_flag)

    metrics = data.get("metrics") or data.get("telemetry") or {}
    q1 = metrics.get("q1") if isinstance(metrics.get("q1"), dict) else {}
    q2 = metrics.get("q2") if isinstance(metrics.get("q2"), dict) else {}
    q3 = metrics.get("q3") if isinstance(metrics.get("q3"), dict) else {}

    def _kd_bp(qm: dict[str, Any]) -> int:
        hc = _as_int(qm.get("hangulSyllables"))
        kd = _as_int(qm.get("keydownCount"))
        return min(999, int(round((kd / hc) * 100.0))) if hc > 0 else 0

    def _comp_bp(qm: dict[str, Any]) -> int:
        if qm.get("compositionPerSyllableBp") is not None:
            return min(999, _as_int(qm.get("compositionPerSyllableBp")))
        hc = _as_int(qm.get("hangulSyllables"))
        cu = _as_int(qm.get("compositionUpdateCount"))
        return min(999, int(round((cu / hc) * 100.0))) if hc > 0 else 0

    def _bulk_no_kd(qm: dict[str, Any]) -> int:
        hc = _as_int(qm.get("hangulSyllables"))
        inp = _as_int(qm.get("inputCount"))
        kd = _as_int(qm.get("keydownCount"))
        dict_tr = _as_int(qm.get("dictationTrustedCount"))
        return 1 if (hc >= 6 and inp == 1 and kd <= 2 and dict_tr == 0) else 0

    q3_hc = _as_int(q3.get("hangulSyllables"))
    q3_kd = _as_int(q3.get("keydownCount"))
    q3_inp = _as_int(q3.get("inputCount"))
    q3_comp = _as_int(q3.get("compositionUpdateCount"))
    q3_dict_tr = _as_int(q3.get("dictationTrustedCount"))
    q3_paste = _as_int(q3.get("pasteCount")) + _as_int(q3.get("insertFromPasteCount"))

    ans = data.get("answers") if isinstance(data.get("answers"), dict) else {}
    raw_q6 = str(ans.get("q6") or "").strip()
    kbd_layout = raw_q6 if raw_q6 in ALLOWED_COHORT_LAYOUTS else "cohort_unspecified"

    # Note: NEVER retain data['answers'] or raw userAgent strings
    return {
        "schema": "sg2-ime-harness/v1-from-cohort",
        "session_id": f"sanitized-{abs(hash(source_label)) & 0xffffff:06x}",
        "platform_bucket": bucket,
        "ua_ios_webkit": ua_ios,
        "touch_session": touch_flag,
        "os_family": bucket,
        "kbd_layout": kbd_layout,
        "voice_source": "unknown",
        "webdriver": 0,
        "ua_headless": 0,
        "device_mismatch": 0,
        "elapsed_ms": _as_int(data.get("durationMs"), 22000),
        "min_screen_ms": 2000,
        "cv_screen_ms": 0.25,
        "pointer_moves": 0 if touch_flag else 50,
        "trusted_clicks": 5,
        "zero_coord_clicks": 0,
        "hover_ms_med": 0 if touch_flag else 120,
        "mean_centroid_px": 8.0,
        "session_sg2_token": "",
        "t2_skipped": 1 if q3_hc == 0 else 0,
        "t1_hangul_cnt": _as_int(q1.get("hangulSyllables")),
        "t1_comp_update": _as_int(q1.get("compositionUpdateCount")),
        "t1_ime_comp_bp": _comp_bp(q1),
        "t1_keydown_total": _as_int(q1.get("keydownCount")),
        "t1_keydown_per_syl_bp": _kd_bp(q1),
        "t1_input_events": _as_int(q1.get("inputCount")),
        "t1_paste_events": _as_int(q1.get("pasteCount")),
        "t1_beforeinput_paste": _as_int(q1.get("insertFromPasteCount")),
        "t1_bulk_no_kd": _bulk_no_kd(q1),
        "t1_voice_dictation_sg2": 1 if (_as_int(q1.get("dictationTrustedCount")) > 0 and _as_int(q1.get("pasteCount")) == 0) else 0,
        "t1_chunk_dictation_candidates": 0,
        "t1_sg2_token": "",
        "t2_hangul_cnt": q3_hc,
        "t2_comp_update": q3_comp,
        "t2_ime_comp_bp": _comp_bp(q3),
        "t2_keydown_total": q3_kd,
        "t2_keydown_per_syl_bp": _kd_bp(q3),
        "t2_input_events": q3_inp,
        "t2_paste_events": _as_int(q3.get("pasteCount")),
        "t2_beforeinput_paste": _as_int(q3.get("insertFromPasteCount")),
        "t2_beforeinput_dictation_trusted": q3_dict_tr,
        "t2_beforeinput_dictation_untrusted": max(0, _as_int(q3.get("dictationCount")) - q3_dict_tr),
        "t2_bulk_no_kd": _bulk_no_kd(q3),
        "t2_voice_dictation_sg2": 1 if (q3_dict_tr > 0 and q3_paste == 0) else 0,
        "t2_chunk_dictation_candidates": 1 if (q3_hc >= 4 and q3_comp == 0 and q3_inp >= 2 and q3_dict_tr == 0 and q3_paste == 0) else 0,
        "t2_sg2_token": "",
        "t3_hangul_cnt": _as_int(q2.get("hangulSyllables")),
        "t3_comp_update": _as_int(q2.get("compositionUpdateCount")),
        "t3_ime_comp_bp": _comp_bp(q2),
        "t3_keydown_total": _as_int(q2.get("keydownCount")),
        "t3_keydown_per_syl_bp": _kd_bp(q2),
        "t3_input_events": _as_int(q2.get("inputCount")),
        "t3_paste_events": _as_int(q2.get("pasteCount")),
        "t3_beforeinput_paste": _as_int(q2.get("insertFromPasteCount")),
        "t3_bulk_no_kd": _bulk_no_kd(q2),
        "t3_voice_dictation_sg2": 0,
        "t3_chunk_dictation_candidates": 0,
        "t3_sg2_token": "",
    }


def _expand_input_paths(paths: list[Path]) -> list[Path]:
    expanded: list[Path] = []
    for p in paths:
        if p.is_dir():
            expanded.extend(sorted(p.glob("*.csv")))
            expanded.extend(sorted(p.glob("*.json")))
        else:
            expanded.append(p)
    return expanded


def load_harness_records(paths: list[Path]) -> list[dict[str, Any]]:
    """Load ime-harness CSV files and/or sanitized human-cohort JSON files without retaining PII/raw text."""
    out: list[dict[str, Any]] = []
    for p in _expand_input_paths(paths):
        if p.suffix.lower() == ".json":
            obj = json.loads(p.read_text(encoding="utf-8"))
            items = obj if isinstance(obj, list) else [obj]
            for idx, item in enumerate(items):
                if isinstance(item, dict):
                    out.append(sanitize_cohort_json_payload(item, source_label=f"{p.name}:{idx}"))
        else:
            txt = _decode_csv_bytes(p.read_bytes())
            sensitive_cols = {
                "answers",
                "answers_json",
                "payload_json",
                "telemetry_json",
                "click_positions_json",
                "token",
                "user_agent",
                "userAgent",
                "raw_text",
            }
            for row_idx, r in enumerate(csv.DictReader(io.StringIO(txt))):
                if not r:
                    continue
                payload_raw = str(r.get("payload_json") or "").strip()
                tele_raw = str(r.get("telemetry_json") or "").strip()
                if payload_raw.startswith("{") and payload_raw.endswith("}"):
                    try:
                        payload = json.loads(payload_raw)
                    except json.JSONDecodeError:
                        payload = None
                    if isinstance(payload, dict):
                        src = str(payload.get("source") or r.get("source") or "").strip().lower()
                        if src == "selftest":
                            continue
                        if payload.get("durationMs") is None and r.get("duration_ms"):
                            payload = {**payload, "durationMs": r.get("duration_ms")}
                        out.append(sanitize_cohort_json_payload(payload, source_label=f"{p.name}:{row_idx}"))
                        continue
                if tele_raw.startswith("{") and tele_raw.endswith("}"):
                    try:
                        tele = json.loads(tele_raw)
                    except json.JSONDecodeError:
                        tele = None
                    if isinstance(tele, dict):
                        has_activity = any(
                            isinstance(tele.get(q), dict)
                            and (_as_int(tele[q].get("hangulSyllables")) > 0 or _as_int(tele[q].get("inputCount")) > 0)
                            for q in ("q1", "q2", "q3")
                        )
                        if not has_activity:
                            continue
                        q6_val = ""
                        ans_raw = str(r.get("answers_json") or "").strip()
                        if ans_raw.startswith("{") and ans_raw.endswith("}"):
                            try:
                                ans_obj = json.loads(ans_raw)
                                if isinstance(ans_obj, dict):
                                    cand_q6 = str(ans_obj.get("q6") or "").strip()
                                    if cand_q6 in ALLOWED_COHORT_LAYOUTS:
                                        q6_val = cand_q6
                            except json.JSONDecodeError:
                                q6_val = ""
                        touch_str = str(r.get("touch_device") or "").strip().lower()
                        payload = {
                            "user_agent": r.get("user_agent", ""),
                            "touch_device": touch_str in ("true", "1", "yes"),
                            "metrics": tele,
                            "answers": {"q6": q6_val} if q6_val else {},
                        }
                        out.append(sanitize_cohort_json_payload(payload, source_label=f"{p.name}:{row_idx}"))
                        continue
                # Defensive scrub: drop any accidental free-text/UA column if fed external file
                cleaned = {k: v for k, v in r.items() if k not in sensitive_cols}
                out.append(cleaned)
    return out


def score_harness_row(
    row: dict[str, Any],
    *,
    ime_comp_floor_bp: int = 50,
    ios_keydown_floor_bp: int = 180,
    bulk_paste_min_hangul: int = 6,
    bulk_paste_max_keydown: int = 2,
) -> dict[str, Any]:
    """Compare SG2.0 vs SG2.1-candidate per task for one harness record without auto-excluding rows."""
    tok_raw = str(row.get("session_sg2_token") or "").strip()
    tok_valid = True
    tok_status = "absent"
    if tok_raw:
        dec = decode_sg2_token(tok_raw)
        tok_valid = bool(dec.get("valid"))
        tok_status = "valid" if tok_valid else str(dec.get("reason") or "invalid")

    touch = _as_int(row.get("touch_session"))
    ua_ios = _as_int(row.get("ua_ios_webkit"))

    def _eval_text_task(prefix: str) -> dict[str, int]:
        hc = _as_int(row.get(f"{prefix}_hangul_cnt"))
        comp_bp = _as_int(row.get(f"{prefix}_ime_comp_bp"))
        kd_total = _as_int(row.get(f"{prefix}_keydown_total"))
        kd_bp = _as_int(row.get(f"{prefix}_keydown_per_syl_bp"))
        inp = _as_int(row.get(f"{prefix}_input_events"))
        paste_any = _as_int(row.get(f"{prefix}_paste_events")) + _as_int(row.get(f"{prefix}_beforeinput_paste"))
        dict_trusted = _as_int(row.get(f"{prefix}_beforeinput_dictation_trusted"))
        raw_bulk = _as_int(row.get(f"{prefix}_bulk_no_kd")) or int(
            hc >= bulk_paste_min_hangul and inp == 1 and kd_total <= bulk_paste_max_keydown
        )
        bulk_no_kd = int(raw_bulk > 0 and dict_trusted == 0)
        voice_sg2 = _as_int(row.get(f"{prefix}_voice_dictation_sg2"))

        sg20_flag = int((paste_any > 0) or (hc >= 4 and comp_bp < 30 and not (voice_sg2 == 1 and paste_any == 0)))
        sig_bulk = int((paste_any > 0) or (bulk_no_kd > 0))
        ios_jamo_ok = int(touch == 1 and ua_ios == 1 and comp_bp == 0 and kd_bp >= ios_keydown_floor_bp and sig_bulk == 0)
        sg21_ime = int(hc >= 4 and comp_bp < ime_comp_floor_bp and not (voice_sg2 == 1 and sig_bulk == 0) and not ios_jamo_ok)
        sg21_flag = int(bool(sig_bulk or sg21_ime))
        return {
            "sg20_flag": sg20_flag,
            "sg21_flag": sg21_flag,
            "sig_bulk": sig_bulk,
            "ios_jamo_ok": ios_jamo_ok,
        }

    t1 = _eval_text_task("t1")
    t2_skip = _as_int(row.get("t2_skipped"))
    t2 = _eval_text_task("t2") if not t2_skip else {"sg20_flag": 0, "sg21_flag": 0, "sig_bulk": 0, "ios_jamo_ok": 0}
    t3 = _eval_text_task("t3")

    t2_chunk_cand = _as_int(row.get("t2_chunk_dictation_candidates"))
    t2_0x800 = _as_int(row.get("t2_voice_dictation_sg2"))

    # Per-task token verification summary
    task_tok_invalid = 0
    for tid in ("t1", "t2", "t3"):
        tt = str(row.get(f"{tid}_sg2_token") or "").strip()
        if tt and not decode_sg2_token(tt).get("valid"):
            task_tok_invalid += 1

    return {
        "session_id": str(row.get("session_id") or ""),
        "platform_bucket": str(row.get("platform_bucket") or "unknown"),
        "kbd_layout": str(row.get("kbd_layout") or "unknown"),
        "ua_ios_webkit": ua_ios,
        "touch_session": touch,
        "session_token_status": tok_status,
        "task_token_invalid_count": task_tok_invalid,
        "t1_hangul_cnt": _as_int(row.get("t1_hangul_cnt")),
        "t1_ime_comp_bp": _as_int(row.get("t1_ime_comp_bp")),
        "t1_keydown_per_syl_bp": _as_int(row.get("t1_keydown_per_syl_bp")),
        "t1_sg20_flagged": t1["sg20_flag"],
        "t1_sg21_cand_flagged": t1["sg21_flag"],
        "t1_ios_jamo_direct_ok": t1["ios_jamo_ok"],
        "t2_skipped": t2_skip,
        "t2_voice_0x800": t2_0x800,
        "t2_chunk_candidate": int(t2_chunk_cand > 0),
        "t2_sg21_cand_flagged": t2["sg21_flag"],
        "t3_bulk_no_kd": _as_int(row.get("t3_bulk_no_kd")) or int(t3["sig_bulk"] > 0 and _as_int(row.get("t3_paste_events")) == 0),
        "t3_sg20_caught": t3["sg20_flag"],
        "t3_sg21_cand_caught": t3["sg21_flag"],
    }


def summarize_harness_records(
    records: list[dict[str, Any]],
    *,
    promotion_min_n: int = 30,
) -> dict[str, Any]:
    """Score all rows non-destructively and compute per-stratum calibration summaries & promotion gate status."""
    scored = [score_harness_row(r) for r in records]
    groups: dict[tuple[str, str], list[dict[str, Any]]] = defaultdict(list)
    for r in scored:
        groups[(r["platform_bucket"], r["kbd_layout"])].append(r)

    strata: list[dict[str, Any]] = []
    for (bucket, layout), sub in sorted(groups.items()):
        n = len(sub)
        comps = [r["t1_ime_comp_bp"] for r in sub]
        kds = [r["t1_keydown_per_syl_bp"] for r in sub]
        voice_sub = [r for r in sub if r["t2_skipped"] == 0]
        vn = len(voice_sub)
        gate = "READY" if n >= promotion_min_n else f"HOLD_NEEDS_{promotion_min_n - n}_MORE"
        strata.append(
            {
                "platform_bucket": bucket,
                "kbd_layout": layout,
                "n": n,
                "promotion_gate_status": gate,
                "t1_ime_comp_bp_min": min(comps),
                "t1_ime_comp_bp_med": round(float(statistics.median(comps)), 2),
                "t1_ime_comp_bp_max": max(comps),
                "t1_kd_bp_min": min(kds),
                "t1_kd_bp_med": round(float(statistics.median(kds)), 2),
                "t1_kd_bp_max": max(kds),
                "t1_sg20_fpr_pct": round(100.0 * sum(r["t1_sg20_flagged"] for r in sub) / n, 2),
                "t1_sg21_cand_fpr_pct": round(100.0 * sum(r["t1_sg21_cand_flagged"] for r in sub) / n, 2),
                "t2_voice_tested_n": vn,
                "t2_sg20_0x800_pct": round(100.0 * sum(r["t2_voice_0x800"] for r in voice_sub) / vn, 2) if vn else 0.0,
                "t2_chunk_candidate_pct": round(100.0 * sum(r["t2_chunk_candidate"] for r in voice_sub) / vn, 2) if vn else 0.0,
                "t3_paste_sg20_catch_pct": round(100.0 * sum(r["t3_sg20_caught"] for r in sub) / n, 2),
                "t3_paste_sg21_cand_catch_pct": round(100.0 * sum(r["t3_sg21_cand_caught"] for r in sub) / n, 2),
            }
        )

    valid_tok = sum(1 for r in scored if r["session_token_status"] == "valid")
    invalid_tok = sum(1 for r in scored if r["session_token_status"] not in ("valid", "absent"))
    return {
        "total_records": len(scored),
        "valid_token_count": valid_tok,
        "invalid_token_count": invalid_tok,
        "promotion_min_n": promotion_min_n,
        "annotated_rows": scored,
        "stratum_summary": strata,
    }


def write_harness_outputs(result: dict[str, Any], out_dir: Path) -> dict[str, Path]:
    out_dir.mkdir(parents=True, exist_ok=True)
    ann_path = out_dir / "ime_harness_annotated.csv"
    sum_path = out_dir / "ime_harness_stratum_summary.csv"
    rep_path = out_dir / "ime_harness_report.md"

    ann_rows = result["annotated_rows"]
    if ann_rows:
        with ann_path.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(ann_rows[0].keys()))
            w.writeheader()
            w.writerows(ann_rows)

    sum_rows = result["stratum_summary"]
    if sum_rows:
        with sum_path.open("w", encoding="utf-8-sig", newline="") as fh:
            w = csv.DictWriter(fh, fieldnames=list(sum_rows[0].keys()))
            w.writeheader()
            w.writerows(sum_rows)

    md_lines = [
        "# SurveyGuard-KR 한글 입력·음성 캘리브레이션 요약 (Zero-PII)",
        "",
        f"- 분석 표본 수: `{result['total_records']}건` (유효 SG2 세션토큰 `{result['valid_token_count']}건`, 무효 `{result['invalid_token_count']}건`)",
        f"- 정식 규칙 전환 게이트: 층당 `n >= {result['promotion_min_n']}건` (원문·원본 UA 비저장 · 자동 배제 금지)",
        "",
        "|플랫폼 범주|입력 방식|n|승격 게이트|T1 조합(중앙 bp)|T1 키다운(중앙 bp)|T1 SG2.0 오탐|T1 SG2.1후보 오탐|T2 0x800|T3 SG2.0 포착|T3 SG2.1후보 포착|",
        "|---|---|---:|---|---:|---:|---:|---:|---:|---:|---:|",
    ]
    for s in sum_rows:
        md_lines.append(
            f"|{s['platform_bucket']}|{s['kbd_layout']}|{s['n']}|{s['promotion_gate_status']}|"
            f"{s['t1_ime_comp_bp_med']}|{s['t1_kd_bp_med']}|{s['t1_sg20_fpr_pct']}%|"
            f"{s['t1_sg21_cand_fpr_pct']}%|{s['t2_sg20_0x800_pct']}%|{s['t3_paste_sg20_catch_pct']}%|"
            f"{s['t3_paste_sg21_cand_catch_pct']}%|"
        )
    rep_path.write_text("\n".join(md_lines) + "\n", encoding="utf-8")
    return {"annotated_csv": ann_path, "summary_csv": sum_path, "report_md": rep_path}


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description="Analyze Zero-PII SurveyGuard-KR IME calibration harness files")
    ap.add_argument("inputs", nargs="+", type=Path, help="Harness CSV and/or sanitized cohort JSON files")
    ap.add_argument("--out-dir", type=Path, default=None)
    ap.add_argument("--promotion-min-n", type=int, default=30)
    args = ap.parse_args(argv)

    records = load_harness_records(args.inputs)
    result = summarize_harness_records(records, promotion_min_n=args.promotion_min_n)
    payload: dict[str, Any] = {
        "total_records": result["total_records"],
        "valid_token_count": result["valid_token_count"],
        "invalid_token_count": result["invalid_token_count"],
        "stratum_summary": result["stratum_summary"],
    }
    if args.out_dir:
        paths = write_harness_outputs(result, args.out_dir)
        payload["outputs"] = {k: str(v) for k, v in paths.items()}
    print(json.dumps(payload, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
