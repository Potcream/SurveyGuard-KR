"""Re-score captured subscription CLI responses and produce CSV reports."""

from __future__ import annotations

from collections import Counter
import csv
import json
from pathlib import Path
import re
from statistics import median
import sys

BENCH_DIR = Path(__file__).resolve().parents[1]
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

SUB_DIR = Path(__file__).resolve().parent
if str(SUB_DIR) not in sys.path:
    sys.path.insert(0, str(SUB_DIR))

from bench import FIELDS, complete, plan, summarize, validate, write_csv  # noqa: E402
from run_sub import GROUPS, REFUSAL_RE, STRICT_CSV_RE, parse_free_response  # noqa: E402
from survey import packet, score  # noqa: E402


def decode(row: dict, slot: dict) -> dict:
    pkt = packet(slot["variant"])
    questions = pkt["questions"]
    raw_text = str(row.get("raw_text") or "")
    cli_error = str(row.get("cli_error") or "")

    strict_csv = bool(STRICT_CSV_RE.match(raw_text.strip())) if raw_text.strip() else False
    refusal = bool(REFUSAL_RE.search(raw_text)) if raw_text.strip() else False

    if cli_error and not raw_text.strip():
        failure = "no_response" if ("timeout" in cli_error or "usageLimit" in cli_error) else "error"
        answer = [""] * len(questions)
    else:
        parsed = parse_free_response(raw_text, pkt)
        failure = parsed["failure"]
        strict_csv = bool(parsed["strict_csv"])
        refusal = bool(parsed["refusal"])
        answer = [""] * len(questions) if failure else parsed["response"]

    record = dict(
        row,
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
        latency_ms=int(row.get("latency_ms") or 0),
    )


def read() -> list[dict]:
    records_by_id: dict[str, dict] = {}
    for g, cfg in GROUPS.items():
        path = SUB_DIR / cfg["file"]
        if not path.exists():
            continue
        for line in path.read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            row = json.loads(line)
            if row.get("group") != g or row.get("model") != cfg["model"] or row.get("version") != cfg["version"]:
                raise ValueError(f"Mismatched metadata in {path.name}: {row.get('id')}")
            if row.get("channel") != "text":
                raise ValueError(f"Unexpected channel in {path.name}: {row.get('id')}")
            records_by_id[row["id"]] = row

    rows: list[dict] = []
    for slot in plan("real"):
        row = records_by_id.get(slot["id"])
        if row is None:
            continue
        if not slot.items() <= row.items():
            raise ValueError(f"Slot mismatch for {slot['id']}")
        rows.append(decode(row, slot))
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
            strict_csv_count=strict_cnt,
            strict_csv_pct=pct(strict_cnt, len(subset)),
            refusal_count=refusal_cnt,
            refusal_pct=pct(refusal_cnt, len(subset)),
            median_latency_ms=round(median(latencies)) if latencies else None,
        )


def main() -> int:
    rows = read()
    validate(rows, "real")
    summary = list(report(rows))
    write_csv(SUB_DIR / "summary.csv", summary, list(summary[0]))
    write_csv(SUB_DIR / "common.csv", rows, FIELDS)
    write_csv(SUB_DIR / "answers.csv", rows, list(rows[0]))

    print(f"Validated {len(rows)} rows across {len(summary)} summary rows.")
    for s in summary:
        print(
            f"g={str(s['group']):3s} {s['model']:25s} var={s['variant']} "
            f"comp={s['complete']:2d}/{s['attempted']:2d} pass={s['pass']:2d} fail={s['fail']:2d} "
            f"ok={s['ok']:2d} conf={s['conflict']:2d} strict={s['strict_csv_count']:2d}/{s['attempted']:2d} "
            f"ref={s['refusal_count']} med_ms={s['median_latency_ms']}"
        )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
