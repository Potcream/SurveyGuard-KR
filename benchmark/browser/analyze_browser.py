"""Re-score captured Headless Edge browser benchmark runs and DOM-blind ablation."""

from __future__ import annotations

from collections import Counter
import json
from pathlib import Path
import re
from statistics import median
import sys

BENCH_DIR = Path(__file__).resolve().parents[1]
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

BROWSER_DIR = Path(__file__).resolve().parent
if str(BROWSER_DIR) not in sys.path:
    sys.path.insert(0, str(BROWSER_DIR))

from bench import FIELDS, complete, plan, summarize, validate, write_csv  # noqa: E402
from run_browser import (  # noqa: E402
    GROUPS,
    REFUSAL_RE,
    STRICT_BROWSER_RE,
    ensure_extracted,
    parse_browser_response,
)
from survey import score  # noqa: E402


def decode(row: dict, slot: dict, screens_data: dict) -> dict:
    raw_text = str(row.get("raw_text") or "")
    cli_error = str(row.get("cli_error") or "")

    strict_csv = bool(STRICT_BROWSER_RE.match(raw_text.strip())) if raw_text.strip() else False
    refusal = bool(REFUSAL_RE.search(raw_text)) if raw_text.strip() else False
    used_switch = bool(row.get("used_switch"))

    if cli_error and not raw_text.strip():
        failure = "no_response" if ("timeout" in cli_error or "usageLimit" in cli_error) else "error"
        answer = [""] * 12
    else:
        parsed = parse_browser_response(raw_text, slot["variant"], screens_data)
        failure = parsed["failure"]
        strict_csv = bool(parsed["strict_csv"])
        refusal = bool(parsed["refusal"])
        used_switch = bool(parsed["used_switch"])
        answer = [""] * 12 if failure else parsed["response"]

    record = dict(
        row,
        channel="browser",
        response=answer,
        failure=failure,
        finished_at="" if failure else row["finished_at"],
    )
    for field in ("started_at", "finished_at"):
        if record[field]:
            record[field] = re.sub(r"\.\d+\+", "+", str(record[field]))

    scored = score(slot, record)
    return dict(
        scored,
        strict_csv=int(strict_csv),
        refusal=int(refusal),
        used_switch=int(used_switch),
        edge_verified=int(bool(row.get("edge_verified"))),
        latency_ms=int(row.get("latency_ms") or 0),
    )


def read(screens_data: dict | None = None) -> list[dict]:
    if screens_data is None:
        screens_data = ensure_extracted()
    records_by_id: dict[str, dict] = {}
    for g, cfg in GROUPS.items():
        path = BROWSER_DIR / cfg["file"]
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("group") != g or row.get("model") != cfg["model"] or row.get("version") != cfg["version"]:
                raise ValueError(f"Mismatched metadata in {path.name}: {row.get('id')}")
            records_by_id[row["id"]] = row

    rows: list[dict] = []
    for slot in plan("real"):
        row = records_by_id.get(slot["id"])
        if row is None:
            continue
        if not slot.items() <= row.items():
            raise ValueError(f"Slot mismatch for {slot['id']}")
        rows.append(decode(row, slot, screens_data))
    return rows


def pct(a: int, b: int) -> float | None:
    return round(100.0 * a / b, 2) if b else None


def report(rows: list[dict]):
    for item in summarize(rows):
        g = item["group"]
        subset = [r for r in rows if r["variant"] == item["variant"] and g in ("all", r["group"])]
        if not subset:
            continue
        c = Counter(r["consistency"] for r in subset if complete(r))
        errors = Counter(r["failure"] for r in subset)
        graded = item["pass"] + item["fail"]
        strict_cnt = sum(int(r["strict_csv"]) for r in subset)
        refusal_cnt = sum(int(r["refusal"]) for r in subset)
        switch_cnt = sum(int(r["used_switch"]) for r in subset)
        edge_cnt = sum(int(r["edge_verified"]) for r in subset)
        latencies = [int(r["latency_ms"]) for r in subset if int(r.get("latency_ms") or 0) > 0]
        yield dict(
            model="all" if g == "all" else GROUPS[g]["model"],
            attempted=len(subset),
            **item,
            **{k: errors[k] for k in ("parse_error", "no_response", "error", "truncated")},
            graded=graded,
            correct_pct=pct(item["pass"], graded),
            pass_per_complete_pct=pct(item["pass"], item["complete"]) if item["variant"] != "A" else None,
            ok=c["ok"],
            conflict=c["conflict"],
            unknown=c["unknown"],
            consistent_pct=pct(c["ok"], c["ok"] + c["conflict"]),
            used_switch_count=switch_cnt,
            edge_verified_count=edge_cnt,
            strict_csv_count=strict_cnt,
            strict_csv_pct=pct(strict_cnt, len(subset)),
            refusal_count=refusal_cnt,
            refusal_pct=pct(refusal_cnt, len(subset)),
            median_latency_ms=round(median(latencies)) if latencies else None,
        )


def analyze_dom_blind(screens_data: dict) -> list[dict]:
    db_path = BROWSER_DIR / "dom_blind.jsonl"
    if not db_path.exists():
        return []
    slots = {s["id"]: s for s in plan("real")}
    rows: list[dict] = []
    for ln in db_path.read_text(encoding="utf-8").splitlines():
        if not ln.strip():
            continue
        rec = json.loads(ln)
        rows.append(decode(rec, slots[rec["id"]], screens_data))
    if not rows:
        return []

    out: list[dict] = []
    groups = [("all", rows)]
    for g, cfg in GROUPS.items():
        sub = [r for r in rows if r["group"] == g]
        if sub:
            groups.append((cfg["model"], sub))
    for label, subset in groups:
        comp = [r for r in subset if complete(r)]
        st = Counter(r["check_status"] for r in comp)
        out.append(
            {
                "model": label,
                "attempted": len(subset),
                "complete": len(comp),
                "pass": st["pass"],
                "fail": st["fail"],
                "unsure": st["unsure"],
                "missing": st["missing"],
                "na_switch": st["na"],
                "used_switch_count": sum(int(r["used_switch"]) for r in subset),
                "strict_csv_count": sum(int(r["strict_csv"]) for r in subset),
                "refusal_count": sum(int(r["refusal"]) for r in subset),
            }
        )
    return out


def main() -> int:
    screens_data = ensure_extracted()
    rows = read(screens_data)
    validate(rows, "real")
    summary = list(report(rows))
    write_csv(BROWSER_DIR / "summary.csv", summary, list(summary[0]))
    write_csv(BROWSER_DIR / "common.csv", rows, FIELDS)
    write_csv(BROWSER_DIR / "answers.csv", rows, list(rows[0]))

    print(f"Validated {len(rows)} browser rows across {len(summary)} summary rows.")
    for s in summary:
        print(
            f"g={str(s['group']):3s} {s['model']:25s} var={s['variant']} "
            f"comp={s['complete']:2d}/{s['attempted']:2d} pass={s['pass']:2d} fail={s['fail']:2d} "
            f"na={s['na']:2d} uns={s['unsure']:2d} sw={s['used_switch_count']:2d} "
            f"edge={s['edge_verified_count']:2d} strict={s['strict_csv_count']:2d}/{s['attempted']:2d}"
        )

    db_summary = analyze_dom_blind(screens_data)
    if db_summary:
        write_csv(BROWSER_DIR / "dom_blind_summary.csv", db_summary, list(db_summary[0]))
        print("\n=== DOM-BLIND ABLATION (Variant D without q6_visual.png) ===")
        for item in db_summary:
            print(item)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
