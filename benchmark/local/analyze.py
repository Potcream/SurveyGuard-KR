"""Re-score only captured requests. No inference, retries or imputation."""
import json
import re
from collections import Counter
from pathlib import Path
from run import models, packet, plan
from bench import FIELDS, score, summarize, validate, write_csv, complete


def decode(row, slot):
    questions = packet(slot["variant"])["questions"]
    answer = [""] * len(questions)
    choice = (row.get("result", {}).get("choices") or [{}])[0]
    raw = choice.get("message", {}).get("content")
    if "error" in row:
        failure = "error"
    elif not raw:
        failure = "no_response"
    elif choice.get("finish_reason") != "stop":
        failure = "truncated"
    elif not re.fullmatch(",".join(f"[1-{len(opts)}]" for _, opts in questions), raw):
        failure = "parse_error"
    else:
        failure = ""
        answer = [opts[int(k)-1] for k, (_, opts) in zip(raw.split(","), questions)]
    record = dict(row, response=answer, failure=failure,
                  finished_at="" if failure else row["ended_at"])
    for field in ("started_at", "finished_at"):
        record[field] = re.sub(r"\.\d+\+", "+", record[field])
    return dict(score(slot, record), seed=row["seed"])


def read(directory=Path("."), offset=970100):
    rows = []
    for g, (model, version, _, _, key) in enumerate(models, 1):
        path = directory / (key+".jsonl")
        if not path.exists():
            continue
        expected = [(n,s) for n,s in enumerate(plan("real"),1) if s["group"] == g]
        for i, line in enumerate(path.read_text(encoding="utf8").splitlines()):
            row = json.loads(line)
            n, slot = expected[i]
            if not slot.items() <= row.items() or (row["model"],row["version"],row["seed"],row["channel"]) != (model,version,offset+n,"text"):
                raise ValueError(row["id"])
            rows.append(decode(row, slot))
    return rows


def pct(a,b):
    return round(100*a/b,2) if b else None


def report(rows):
    for item in summarize(rows):
        g = item["group"]
        subset = [r for r in rows if r["variant"] == item["variant"]
                  and g in ("all", r["group"])]
        if not subset:
            continue
        c = Counter(r["consistency"] for r in subset if complete(r))
        errors = Counter(r["failure"] for r in subset)
        graded = item["pass"] + item["fail"]
        yield dict(model="all" if g=="all" else models[g-1][0],
                   attempted=len(subset), **item,
                   **{k:errors[k] for k in ("parse_error","no_response","error","truncated")},
                   graded=graded, correct_pct=pct(item["pass"],graded),
                   pass_per_complete_pct=pct(item["pass"],item["complete"]) if item["variant"]!="A" else None,
                   ok=c["ok"],conflict=c["conflict"],unknown=c["unknown"],
                   consistent_pct=pct(c["ok"],c["ok"]+c["conflict"]))


def export(directory=Path("."), offset=970100):
    rows = read(directory, offset)
    validate(rows, "real")
    summary = list(report(rows))
    write_csv(directory / "summary.csv",summary,list(summary[0]))
    write_csv(directory / "common.csv",rows,FIELDS)
    write_csv(directory / "answers.csv",rows,list(rows[0]))


if __name__ == "__main__":
    export()
