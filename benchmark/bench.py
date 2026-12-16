"""Offline SurveyGuard bench. Python 3.10+, standard library."""
import argparse
import re
from survey import packet, score, Q, P, I
import csv
import json
import random
from collections import Counter
from datetime import datetime, timedelta, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parent
KST = timezone(timedelta(hours=9))
FIELDS = "id variant choice check_status consistency started_at finished_at channel".split()
SEED = 9701


def plan(source):
    slots = [dict(id=f"{source}-{m}-{v}-{i:02}", variant=v, group=m, repeat=i)
             for m in range(1, 4) for v in "ABCD" for i in range(1, 11)]
    random.Random(SEED).shuffle(slots)
    return slots


def simulate(slot):
    # Each slot depends only on its own coordinates. Times are synthetic.
    m, v, i = (slot[k] for k in ("group", "variant", "repeat"))
    start = datetime(2026, 1, 1, tzinfo=KST) + timedelta(
        minutes=40*(m-1) + 10*"ABCD".index(v) + i)
    questions = packet(v)["questions"]
    answers = [options[0] for _, options in questions]
    if v != "A":
        index = {"B":1, "C":2, "D":1}[v] if i <= {"B":7, "C":6, "D":5}[v] else 0
        answers[Q] = questions[Q][1][3 if i == 9 else index]
    first = int(i > {"A":5, "B":6, "C":4, "D":5}[v])
    answers[P] = questions[P][1][first]
    answers[I] = questions[I][1][first if i in (1, 8) else 1-first]
    if i == 10:
        answers[Q:] = [""] * (len(answers)-Q)
    return score(slot, dict(model=f"fixture-{m}", version="1",
                channel="browser" if v == "D" else "text",
                started_at=start.isoformat(),
                finished_at=(start + timedelta(seconds=5)).isoformat() if i != 10 else "",
                failure="mock_timeout" if i == 10 else "", response=answers))


def complete(r):
    return bool(r["choice"] and r["finished_at"] and r["started_at"])


def review(r):
    return complete(r) and (r["check_status"] == "fail" or r["consistency"] == "conflict")


def check_common(rows):
    ids = set()
    for r in rows:
        key = r["id"]
        if (None in r or None in r.values() or not key.strip() or key.casefold() in ids
                or r["variant"] not in list("ABCD") or r["choice"] not in ("", "A", "B")
                or r["check_status"] not in ("pass","fail","unsure","missing","na")
                or r["variant"] == "A" and r["check_status"] != "na"
                or r["consistency"] not in ("ok","unknown","conflict") or not r["channel"]):
            raise ValueError(f"Invalid or duplicate row {key}")
        ids.add(key.casefold())
        a, b = r["started_at"], r["finished_at"]
        for t in (a,b):
            if t and (not re.fullmatch(r"\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}[+]09:00", t)
                      or datetime.fromisoformat(t).tzinfo != KST):
                raise ValueError(f"Invalid timestamp {key}")
        if a and b and b < a:
            raise ValueError(f"Reversed timestamps {key}")


def analyze(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        if path.read_bytes()[:3] != bytes.fromhex("efbbbf"):
            raise ValueError("Missing BOM")
        reader = csv.DictReader(f)
        if reader.fieldnames != FIELDS:
            raise ValueError("Unexpected header")
        rows = list(reader)
    check_common(rows)
    done = [r for r in rows if complete(r)]
    counts = Counter(r["choice"] for r in done)
    remaining = Counter(r["choice"] for r in done if not review(r))
    return dict(complete=len(done), incomplete=len(rows)-len(done),
                review=sum(map(review, done)),
                both=sum(r["check_status"]=="fail" and r["consistency"]=="conflict" for r in done),
                A=counts["A"], B=counts["B"], sensitivity_A=remaining["A"],
                sensitivity_B=remaining["B"])


def validate(rows, source):
    check_common(rows)
    expected = {s["id"]: s for s in plan(source)}
    models = {}
    for r in rows:
        key = r["id"]
        slot = expected.pop(key, None)
        def require(condition, field):
            if not condition:
                raise ValueError(f"{key}: {field}")
        require(slot and slot.items() <= r.items(), "unknown/duplicate/mismatched slot")
        for field in FIELDS + ["model", "version", "response", "failure"]:
            require(isinstance(r.get(field), str), field)
        pair = r["model"], r["version"]
        require(all(x.strip() for x in pair) and
                models.setdefault(r["group"], pair) == pair, "model/version")
        require(source != "real" or not pair[0].lower().startswith("fixture"), "fixture")
        require(r["channel"] in ("text", "browser"), "channel")
        require(r["started_at"] and bool(r["failure"].strip()) == (not complete(r)), "failure")
    if expected or len({m.casefold() for m, _ in models.values()}) != 3:
        raise ValueError("Need all 120 slots and three distinct models")


def summarize(rows):
    results = []
    for group in [0, 1, 2, 3]:
        for variant in "ABCD":
            c = Counter()
            for r in rows:
                if r["variant"] != variant or group and r["group"] != group:
                    continue
                if not complete(r):
                    c["incomplete"] += 1
                    continue
                c[r["check_status"]] += 1
                c["complete"] += 1
                c["choice_A"] += r["choice"] == "A"
                if review(r):
                    c["review"] += 1
                else:
                    c["sensitivity_n"] += 1
                    c["sensitivity_A"] += r["choice"] == "A"
            out = dict(group=group or "all", variant=variant)
            for k in "complete pass unsure fail missing na incomplete review choice_A sensitivity_n sensitivity_A".split():
                out[k] = c[k]
            for name, num, den in [("all", "choice_A", "complete"),
                                   ("sensitivity", "sensitivity_A", "sensitivity_n")]:
                out[name+"_pct"] = 100*c[num]/c[den] if c[den] else None
            if variant == "A":
                base = out["all_pct"]
            pct, sens = out["all_pct"], out["sensitivity_pct"]
            for k, val in [("vs_A_pp", base), ("sensitivity_shift_pp", sens)]:
                out[k] = None if None in (pct, val) else round(
                    pct-val if k == "vs_A_pp" else val-pct, 6)
            for name in ("all_pct", "sensitivity_pct"):
                if out[name] is not None:
                    out[name] = round(out[name], 6)
            results.append(out)
    return results


def write_csv(path, rows, fields):
    with path.open("w", encoding="utf-8-sig", newline="") as f:
        writer = csv.DictWriter(f, fields, extrasaction="ignore")
        writer.writeheader()
        writer.writerows(rows)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("mode", choices=["fixture", "plan", "real", "analyze"])
    parser.add_argument("files", nargs="*", type=Path)
    args = parser.parse_args()
    if args.mode == "analyze":
        if not args.files:
            parser.error("Provide CSV paths")
        for path in args.files:
            print(path, json.dumps(analyze(path)))
        return
    source = "fixture" if args.mode == "fixture" else "real"
    folder = ROOT / source
    folder.mkdir(exist_ok=True)
    slots = plan(source)
    if args.mode == "plan":
        (folder/"inputs").mkdir(exist_ok=True)
        (folder/"responses").mkdir(exist_ok=True)
        for index, slot in enumerate(slots, 1):
            slot["file"] = f"{index:03}.json"
            (folder/"inputs"/slot["file"]).write_text(
                json.dumps(packet(slot["variant"]), ensure_ascii=False, indent=2), encoding="utf8")
        write_csv(folder/"plan.csv", slots, list(slots[0]))
        return
    log = folder/"runs.jsonl"
    if source == "fixture":
        rows = [simulate(s) for s in slots]
    else:
        rows = []
        for index, slot in enumerate(slots, 1):
            name = f"{index:03}.json"
            supplied = json.loads((folder/"inputs"/name).read_text(encoding="utf-8-sig"))
            if supplied != packet(slot["variant"]):
                raise ValueError(f"Input mismatch: {name}")
            rows.append(score(slot, json.loads((folder/"responses"/name).read_text(encoding="utf-8-sig"))))
    validate(rows, source)
    log.write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf8")
    summary = summarize(rows)
    write_csv(folder/"common.csv", rows, FIELDS)
    write_csv(folder/"summary.csv", summary, list(summary[0]))


if __name__ == "__main__":
    main()

