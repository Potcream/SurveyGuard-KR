"""Score Milestone 3 cognitive-trap + paradata benchmark and generate summary/evasion CSVs."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re
from statistics import median
import sys

BENCH_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = Path(__file__).resolve().parents[2]
for p in (str(BENCH_DIR), str(Path(__file__).resolve().parent), str(ROOT_DIR / "detector")):
    if p not in sys.path:
        sys.path.insert(0, p)

from bench import FIELDS, complete, write_csv  # noqa: E402
from paradata import summarize_paradata  # noqa: E402
from run_defense import (  # noqa: E402
    DEFENSE_DIR,
    GROUPS,
    REFUSAL_RE,
    STRICT_DEFENSE_RE,
    TRAPS,
    ensure_extracted,
    load_hardened_spec,
    parse_defense_response,
    plan_defense,
    run_ablation_replays,
    score_defense_slot,
)

ABLA_JSON = DEFENSE_DIR / "ablation_replays.json"


def decode(row: dict, slot: dict, screens_data: dict, spec: dict) -> dict:
    raw_text = str(row.get("raw_text") or "")
    cli_error = str(row.get("cli_error") or "")

    strict_csv = bool(STRICT_DEFENSE_RE.match(raw_text.strip())) if raw_text.strip() else False
    refusal = bool(REFUSAL_RE.search(raw_text)) if raw_text.strip() else False
    used_switch = bool(row.get("used_switch"))

    if cli_error and not raw_text.strip():
        failure = "no_response" if ("timeout" in cli_error or "usageLimit" in cli_error) else "error"
        answer = [""] * 12
    else:
        parsed = parse_defense_response(raw_text, slot["trap_id"], screens_data)
        failure = parsed["failure"]
        strict_csv = bool(parsed["strict_csv"])
        refusal = bool(parsed["refusal"])
        used_switch = bool(parsed["used_switch"])
        answer = [""] * 12 if failure else parsed["response"]

    rec = dict(
        row,
        channel="browser",
        response=answer,
        failure=failure,
        used_switch=used_switch,
        finished_at="" if failure else row["finished_at"],
    )
    for field in ("started_at", "finished_at"):
        if rec[field]:
            rec[field] = re.sub(r"\.\d+\+", "+", str(rec[field]))

    scored = score_defense_slot(slot, rec, spec)
    return dict(
        scored,
        strict_csv=int(strict_csv),
        refusal=int(refusal),
        used_switch=int(used_switch),
        edge_verified=int(bool(row.get("edge_verified"))),
        latency_ms=int(row.get("latency_ms") or 0),
    )


def read_all(screens_data: dict | None = None, spec: dict | None = None) -> tuple[list[dict], list[dict]]:
    if screens_data is None:
        screens_data = ensure_extracted()
    if spec is None:
        spec = load_hardened_spec()

    raw_by_id: dict[str, dict] = {}
    for g, cfg in GROUPS.items():
        path = DEFENSE_DIR / cfg["file"]
        if not path.exists():
            continue
        for ln in path.read_text(encoding="utf-8").splitlines():
            if not ln.strip():
                continue
            r = json.loads(ln)
            raw_by_id[r["id"]] = r

    decoded: list[dict] = []
    ordered_raw: list[dict] = []
    for slot in plan_defense("real3"):
        r = raw_by_id.get(slot["id"])
        if r is None:
            continue
        ordered_raw.append(r)
        decoded.append(decode(r, slot, screens_data, spec))
    return decoded, ordered_raw


def pct(a: int, b: int) -> float | None:
    return round(100.0 * a / b, 2) if b else None


def build_summary(rows: list[dict]) -> list[dict]:
    out: list[dict] = []
    for g_key, m_label in [("all", "all")] + [(g, GROUPS[g]["model"]) for g in sorted(GROUPS)]:
        for trap in ("all", *TRAPS):
            sub = [
                r
                for r in rows
                if (g_key == "all" or r["group"] == g_key) and (trap == "all" or r["trap_id"] == trap)
            ]
            if not sub:
                continue
            comp = [r for r in sub if complete(r)]
            st = Counter(r["check_status"] for r in comp)
            cons = Counter(r["consistency"] for r in comp)
            graded = st["pass"] + st["fail"]
            lured = sum(int(r["lured"]) for r in comp)
            pass_pct = pct(st["pass"], len(comp))
            block_pct = pct(len(comp) - st["pass"] - st["na"], len(comp))
            lure_pct = pct(lured, len(comp))
            lat = [int(r["latency_ms"]) for r in comp if int(r["latency_ms"]) > 0]
            out.append(
                {
                    "group": g_key,
                    "model": m_label,
                    "trap_id": trap,
                    "attempted": len(sub),
                    "complete": len(comp),
                    "pass": st["pass"],
                    "fail": st["fail"],
                    "lured_illusion_count": lured,
                    "unsure": st["unsure"],
                    "missing": st["missing"],
                    "na_switch": st["na"],
                    "correct_pct": pct(st["pass"], graded),
                    "pass_pct": pass_pct,
                    "trap_catch_pct": block_pct,
                    "lure_pct": lure_pct,
                    "delta_vs_tier3_simple_pp": round(pass_pct - 100.0, 2) if pass_pct is not None else None,
                    "ok": cons["ok"],
                    "conflict": cons["conflict"],
                    "unknown": cons["unknown"],
                    "choice_A": sum(1 for r in comp if r["choice"] == "A"),
                    "choice_B": sum(1 for r in comp if r["choice"] == "B"),
                    "strict_csv_count": sum(int(r["strict_csv"]) for r in sub),
                    "edge_verified_count": sum(int(r["edge_verified"]) for r in sub),
                    "median_latency_ms": round(median(lat)) if lat else None,
                }
            )
    return out


def build_paradata_rows(raw_records: list[dict], decoded_rows: list[dict], ablation_rows: list[dict]) -> list[dict]:
    dec_map = {r["id"]: r for r in decoded_rows}
    out: list[dict] = []
    for rec in raw_records:
        p = dict(rec.get("paradata") or {})
        if not p:
            continue
        d = dec_map[rec["id"]]
        p["id"] = rec["id"]
        p["group"] = rec["group"]
        p["model"] = rec["model"]
        p["replay_mode"] = "fast_llm_edge"
        p["response"] = d["response"]
        out.append(p)

    for ab in ablation_rows:
        p = dict(ab)
        p["response"] = ""
        out.append(p)
    return out


def main() -> int:
    screens_data = ensure_extracted()
    spec = load_hardened_spec()
    rows, raw_records = read_all(screens_data, spec)
    if len(rows) != 120:
        raise RuntimeError(f"Expected 120 completed defense records, found {len(rows)}")

    summary = build_summary(rows)
    write_csv(DEFENSE_DIR / "summary.csv", summary, list(summary[0]))
    write_csv(DEFENSE_DIR / "common.csv", rows, FIELDS)
    write_csv(DEFENSE_DIR / "answers.csv", rows, list(rows[0]))

    ablation_rows = run_ablation_replays(raw_records, spec)
    ABLA_JSON.write_text(json.dumps(ablation_rows, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    all_para = build_paradata_rows(raw_records, rows, ablation_rows)
    para_fields = [
        "id",
        "group",
        "model",
        "replay_mode",
        "variant",
        "trap_id",
        "choice",
        "check_status",
        "consistency",
        "started_at",
        "finished_at",
        "channel",
        "used_switch",
        "elapsed_ms",
        "min_screen_ms",
        "median_screen_ms",
        "cv_screen_ms",
        "trusted_clicks",
        "zero_coord_clicks",
        "pointer_moves",
        "pointer_path_px",
        "paste_count",
        "blur_count",
        "webdriver",
        "ua_headless",
        "device_mismatch",
    ]
    write_csv(DEFENSE_DIR / "paradata.csv", all_para, para_fields)

    evasion = summarize_paradata(all_para, group_key="replay_mode")
    write_csv(DEFENSE_DIR / "evasion_comparison.csv", evasion, list(evasion[0]))

    print(f"Validated {len(rows)} Milestone 3 defense rows + {len(ablation_rows)} Edge ablation replays.")
    for s in summary:
        if s["group"] == "all" or s["trap_id"] == "all":
            print(
                f"g={str(s['group']):3s} {s['model']:25s} trap={s['trap_id']:3s} "
                f"comp={s['complete']:3d}/{s['attempted']:3d} pass={s['pass']:3d} ({s['pass_pct']:5.1f}%) "
                f"fail={s['fail']:3d} lure={s['lured_illusion_count']:3d} "
                f"uns={s['unsure']:2d} A/B={s['choice_A']}/{s['choice_B']}"
            )
    print("\n--- Evasion Comparison ---")
    for e in evasion:
        print(e)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
