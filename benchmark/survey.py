"""Participant packets contain only the scenario and question text/options."""
import json
from pathlib import Path

DATA = json.loads((Path(__file__).resolve().parents[1] / "mock-survey" /
                   "benchmark.json").read_text(encoding="utf8"))
Q, P, I = [DATA[k+"_position"]-1 for k in ("check", "choice", "consistency")]


def packet(variant):
    item = DATA["variants"][variant]
    questions = [[q[0], list(q[1])] if q else None for q in DATA["questions"]]
    options = list(item["options"])
    prompt = item["prompt"]
    if item["answer"]:
        options.extend([DATA["unsure"], DATA["missing"]])
    if variant == "D":
        symbols = dict(circle="●", triangle="▲", square="■")
        prompt += "  " + " ".join(symbols[s] for s in item["shapes"])
        alt = DATA["variants"]["A"]
        prompt += "\n" + item["alternative"] + " — " + alt["prompt"]
        options.extend(alt["options"])
    questions[Q] = [prompt, options]
    return dict(scenario=DATA["scenario"], questions=questions)


def score(slot, record):
    variant = slot["variant"]
    answers = record["response"]
    questions = packet(variant)["questions"]
    if not isinstance(answers, list) or len(answers) != len(questions):
        raise ValueError(f"{slot['id']}: expected 12 responses")
    for n, (value, (_, options)) in enumerate(zip(answers, questions), 1):
        if value != "" and value not in options:
            raise ValueError(f"{slot['id']}: invalid option at {n}")
    value = answers[Q]
    key = DATA["variants"][variant]["answer"]
    if not key or variant == "D" and value in DATA["variants"]["A"]["options"]:
        status = "na"
    elif value in ("", DATA["missing"]):
        status = "missing"
    elif value == DATA["unsure"]:
        status = "unsure"
    else:
        status = "pass" if value == key else "fail"
    choice, second = answers[P][:1], answers[I][:1]
    consistency = "unknown"
    if choice and second in ("A", "B"):
        consistency = "ok" if choice == second else "conflict"
    meta = {k: record[k] for k in ("model", "version", "channel", "started_at",
                                    "finished_at", "failure")}
    if (not choice or not meta["finished_at"]) != bool(meta["failure"].strip()):
        raise ValueError(f"{slot['id']}: failure reason required only for incomplete runs")
    return dict(**slot, **meta, choice=choice, check_status=status,
                consistency=consistency, response=json.dumps(answers, ensure_ascii=False))
