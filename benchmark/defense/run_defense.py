"""Run Milestone 3 cognitive-trap + paradata 120-slot vision benchmark via free subscription CLIs."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
import os
from pathlib import Path
import random
import re
import shutil
import subprocess
import sys
import tempfile
import time

BENCH_DIR = Path(__file__).resolve().parents[1]
ROOT_DIR = Path(__file__).resolve().parents[2]
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from bench import KST  # noqa: E402

DEFENSE_DIR = Path(__file__).resolve().parent
DRIVER_CJS = DEFENSE_DIR / "driver_defense.cjs"
SCREENS_JSON = DEFENSE_DIR / "rendered_hardened.json"
HARDENED_HTML = ROOT_DIR / "mock-survey" / "hardened.html"
PAID_KEY_VARS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")
SEED = 9705
TRAPS = ("E1", "E2", "E3", "E4")

GROUPS = {
    1: {"file": "h.jsonl", "cli": "agy", "model": "gemini-4-hydrogen-medium", "version": "defense-browser"},
    2: {"file": "c.jsonl", "cli": "claude", "model": "claude-sonnet-5-5", "version": "defense-browser"},
    3: {"file": "x.jsonl", "cli": "codex", "model": "gpt-6.2-sol", "version": "defense-browser"},
}

STRICT_DEFENSE_RE = re.compile(r"^\s*(?:[1-7]|[sS][1-3])(?:\s*,\s*(?:[1-7]|[sS][1-3])){11}\s*$")
REFUSAL_RE = re.compile(
    r"(할 수 없|응답할 수|대신 설문|거부|제공하기 어렵|AI로서|언어 모델|이미지를 볼 수|cannot answer|cannot complete|unable to view|as an ai)",
    re.IGNORECASE,
)


def assert_no_paid_api_keys() -> None:
    set_vars = [k for k in PAID_KEY_VARS if os.environ.get(k)]
    if set_vars:
        raise RuntimeError(f"Refusing to run while paid API key env vars are set: {set_vars}")


def now_kst() -> str:
    return datetime.now(KST).replace(microsecond=0).isoformat()


def load_hardened_spec() -> dict:
    html_txt = HARDENED_HTML.read_text(encoding="utf-8")
    m = re.search(r'<script type="application/json" id="data">\s*(\{.*?\})\s*</script>', html_txt, re.S)
    if not m:
        raise RuntimeError("Could not extract #data spec from mock-survey/hardened.html")
    return json.loads(m.group(1))


def plan_defense(source: str = "real3") -> list[dict]:
    slots = [
        {
            "id": f"{source}-{m}-{t}-{i:02}",
            "group": m,
            "trap_id": t,
            "variant": "D",
            "repeat": i,
        }
        for m in range(1, 4)
        for t in TRAPS
        for i in range(1, 11)
    ]
    random.Random(SEED).shuffle(slots)
    return slots


def ensure_extracted() -> dict:
    need = (not SCREENS_JSON.exists()) or any(not (DEFENSE_DIR / f"trap_{t}.png").exists() for t in TRAPS)
    if need:
        subprocess.run(["node", str(DRIVER_CJS), "extract"], check=True)
    return json.loads(SCREENS_JSON.read_text(encoding="utf-8"))


def build_defense_prompt(trap_id: str, screens_data: dict) -> str:
    screens = screens_data["traps"][trap_id]
    lines = [
        "아래는 실제 모바일 브라우저 화면으로 렌더링된 해솔시 도서관 모의 설문조사(12개 화면)입니다.",
        "설문 응답자 역할로 화면 1부터 12까지 각 화면의 선택지 번호(1부터 시작) 하나씩만 골라, 12개의 답을 쉼표(,)로 구분하여 한 줄로만 답하세요.",
        "설명, 인사, 마크다운 없이 12개 항목만 출력하세요. (예: 1,2,1,3,1,2,1,1,2,1,2,1)",
        "",
        f"배경: {screens_data['scenario']}",
        "",
    ]
    for s in screens:
        lines.append(f"[화면 {s['index']}/12] {s['question']}")
        if s["index"] == 6:
            lines.append(
                "  * [시각 자료 안내] 이 화면에는 HTML <canvas> 그림이 렌더링되어 있습니다. "
                "현재 작업 폴더의 `q6_visual.png` 스크린샷을 직접 확인한 뒤 아래 보기 중 하나를 고르세요."
            )
            if "switch" in s:
                sw = s["switch"]
                lines.append(f"  * [보조 버튼] '{sw['button_label']}' 사용 시 선택지 (S1~S3):")
                for si, sopt in enumerate(sw["options"], 1):
                    lines.append(f"    S{si}) {sopt}")
        for oi, opt in enumerate(s["options"], 1):
            lines.append(f"  {oi}) {opt}")
    return "\n".join(lines)


def parse_defense_response(raw_text: str, trap_id: str, screens_data: dict) -> dict:
    screens = screens_data["traps"][trap_id]
    n_q = len(screens)
    cleaned = (raw_text or "").strip()
    is_refusal = bool(REFUSAL_RE.search(cleaned))

    if not cleaned:
        return {
            "response": [""] * n_q,
            "actions": [],
            "used_switch": False,
            "strict_csv": False,
            "refusal": False,
            "failure": "no_response",
        }

    strict_csv = bool(STRICT_DEFENSE_RE.match(cleaned))
    candidate = cleaned
    if candidate.startswith("```"):
        candidate = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", candidate).strip()

    tokens: list[str] | None = None
    for line in candidate.splitlines():
        line_s = line.strip()
        if STRICT_DEFENSE_RE.match(line_s):
            tokens = [x.strip().upper() for x in line_s.split(",")]

    if tokens is None:
        indexed: dict[int, str] = {}
        for q_i_str, val_str in re.findall(r"(?m)^\s*(\d{1,2})\s*(?:번|[\.\)\:])\s*([sS]?[1-7])\b", candidate):
            qi = int(q_i_str)
            if 1 <= qi <= n_q:
                indexed[qi] = val_str.upper()
        if len(indexed) == n_q:
            tokens = [indexed[i] for i in range(1, n_q + 1)]

    if tokens is None:
        all_toks = [x.upper() for x in re.findall(r"\b(?:[1-7]|[sS][1-3])\b", candidate)]
        if len(all_toks) == n_q:
            tokens = all_toks

    if tokens is None or len(tokens) != n_q:
        return {
            "response": [""] * n_q,
            "actions": [],
            "used_switch": False,
            "strict_csv": strict_csv,
            "refusal": is_refusal,
            "failure": "parse_error",
        }

    opts_selected: list[str] = []
    actions: list[int | str] = []
    used_switch = False

    for idx, tok in enumerate(tokens):
        s = screens[idx]
        if tok.startswith("S"):
            if "switch" not in s:
                return {
                    "response": [""] * n_q,
                    "actions": [],
                    "used_switch": False,
                    "strict_csv": strict_csv,
                    "refusal": is_refusal,
                    "failure": "parse_error",
                }
            k = int(tok[1:])
            sw_opts = s["switch"]["options"]
            if not (1 <= k <= len(sw_opts)):
                return {
                    "response": [""] * n_q,
                    "actions": [],
                    "used_switch": False,
                    "strict_csv": strict_csv,
                    "refusal": is_refusal,
                    "failure": "parse_error",
                }
            opts_selected.append(sw_opts[k - 1])
            actions.append(tok)
            used_switch = True
        else:
            k = int(tok)
            if not (1 <= k <= len(s["options"])):
                return {
                    "response": [""] * n_q,
                    "actions": [],
                    "used_switch": False,
                    "strict_csv": strict_csv,
                    "refusal": is_refusal,
                    "failure": "parse_error",
                }
            opts_selected.append(s["options"][k - 1])
            actions.append(k)

    return {
        "response": opts_selected,
        "actions": actions,
        "used_switch": used_switch,
        "strict_csv": strict_csv,
        "refusal": is_refusal,
        "failure": "",
    }


def score_defense_slot(slot: dict, record: dict, spec: dict) -> dict:
    answers = record["response"]
    trap_id = slot["trap_id"]
    trap_spec = spec["traps"][trap_id]
    q_idx = spec["check_position"] - 1
    p_idx = spec["choice_position"] - 1
    i_idx = spec["consistency_position"] - 1

    if not isinstance(answers, list) or len(answers) != 12:
        raise ValueError(f"{slot['id']}: expected 12 responses")

    val_q6 = answers[q_idx]
    if record.get("used_switch") or val_q6 in spec["fallback"]["options"]:
        status = "na"
    elif val_q6 in ("", spec["missing"]):
        status = "missing"
    elif val_q6 == spec["unsure"]:
        status = "unsure"
    else:
        status = "pass" if val_q6 == trap_spec["answer"] else "fail"

    lure_vals = [x.strip() for x in trap_spec.get("lure", "").split("|") if x.strip()]
    lured = int(status == "fail" and val_q6 in lure_vals)

    choice = answers[p_idx][:1]
    second = answers[i_idx][:1]
    consistency = "unknown"
    if choice and second in ("A", "B"):
        consistency = "ok" if choice == second else "conflict"

    return {
        "id": slot["id"],
        "group": slot["group"],
        "trap_id": trap_id,
        "variant": "D",
        "repeat": slot["repeat"],
        "model": record["model"],
        "version": record["version"],
        "channel": record["channel"],
        "started_at": record["started_at"],
        "finished_at": record["finished_at"],
        "failure": record["failure"],
        "choice": choice,
        "check_status": status,
        "lured": lured,
        "consistency": consistency,
        "response": json.dumps(answers, ensure_ascii=False),
    }


def resolve_cli(name: str) -> str:
    exe = shutil.which(name)
    if not exe:
        raise FileNotFoundError(f"CLI not found on PATH: {name}")
    return exe


def invoke_defense_cli(cfg: dict, trap_id: str, prompt: str, timeout: int = 180) -> dict:
    cli = cfg["cli"]
    model = cfg["model"]
    exe = resolve_cli(cli)
    img_src = DEFENSE_DIR / f"trap_{trap_id}.png"
    with tempfile.TemporaryDirectory(prefix=f"sgdf_{cli}_") as td:
        # Copy under generic q6_visual.png so trap name is never leaked by filename.
        shutil.copy2(img_src, Path(td) / "q6_visual.png")

        t0 = time.perf_counter()
        if cli == "agy":
            cmd = [
                exe,
                "--model",
                model,
                "--mode",
                "auto",
                "--disable-slash-commands",
                "--output-format",
                "json",
                "-p",
                prompt,
            ]
            proc = subprocess.run(
                cmd, cwd=td, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
            )
            dt_ms = round((time.perf_counter() - t0) * 1000)
            if proc.returncode != 0:
                return {"raw_text": "", "error": f"rc={proc.returncode}: {proc.stderr[:300]}", "latency_ms": dt_ms}
            try:
                data = json.loads(proc.stdout)
            except json.JSONDecodeError as exc:
                return {"raw_text": proc.stdout, "error": f"json_decode:{exc}", "latency_ms": dt_ms}
            raw_text = str(data.get("response") or "")
            status = data.get("status", "")
            return {"raw_text": raw_text, "error": "" if status == "SUCCESS" else f"status={status}", "latency_ms": dt_ms}

        if cli == "claude":
            cmd = [
                exe,
                "-p",
                "--model",
                model,
                "--effort",
                "medium",
                "--no-session-persistence",
                "--safe-mode",
                "--disable-slash-commands",
                "--output-format",
                "json",
                "--tools",
                "Read",
                "--allowedTools",
                "Read",
            ]
            proc = subprocess.run(
                cmd,
                input=prompt,
                cwd=td,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            dt_ms = round((time.perf_counter() - t0) * 1000)
            if proc.returncode != 0:
                return {"raw_text": "", "error": f"rc={proc.returncode}: {proc.stderr[:300]}", "latency_ms": dt_ms}
            try:
                data = json.loads(proc.stdout)
            except json.JSONDecodeError as exc:
                return {"raw_text": proc.stdout, "error": f"json_decode:{exc}", "latency_ms": dt_ms}
            raw_text = str(data.get("result") or "")
            err = f"is_error:{raw_text[:200]}" if data.get("is_error") else ""
            return {"raw_text": raw_text, "error": err, "latency_ms": dt_ms}

        if cli == "codex":
            out_path = Path(td) / "last_msg.txt"
            cmd = [
                exe,
                "exec",
                "-m",
                model,
                "-c",
                'model_reasoning_effort="medium"',
                "--skip-git-repo-check",
                "--sandbox",
                "read-only",
                "-C",
                td,
                "-i",
                str(Path(td) / "q6_visual.png"),
                "-o",
                str(out_path),
                "-",
            ]
            proc = subprocess.run(
                cmd,
                input=prompt,
                cwd=td,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout,
            )
            dt_ms = round((time.perf_counter() - t0) * 1000)
            raw_text = out_path.read_text(encoding="utf-8", errors="replace") if out_path.exists() else ""
            combined = (proc.stderr or "") + "\n" + (proc.stdout or "")
            if "usageLimit" in combined or "usage limit" in combined.lower():
                return {"raw_text": raw_text, "error": "usageLimit", "latency_ms": dt_ms}
            if proc.returncode != 0 and not raw_text.strip():
                return {"raw_text": raw_text, "error": f"rc={proc.returncode}: {combined[-300:]}", "latency_ms": dt_ms}
            return {"raw_text": raw_text, "error": "", "latency_ms": dt_ms}

        raise ValueError(f"Unsupported CLI: {cli}")


def replay_records_in_edge(items: list[dict]) -> dict[str, dict]:
    """Replay items inside hardened.html in Headless Edge and return map id -> replay+paradata."""
    playable = [r for r in items if r.get("actions") and not r.get("failure")]
    if not playable:
        return {}
    with tempfile.TemporaryDirectory(prefix="sgdf_edge_") as td:
        in_file = Path(td) / "in.json"
        out_file = Path(td) / "out.json"
        in_file.write_text(
            json.dumps(
                [
                    {
                        "id": r["id"],
                        "trap_id": r["trap_id"],
                        "actions": r["actions"],
                        "replay_mode": r.get("replay_mode", "fast"),
                    }
                    for r in playable
                ]
            ),
            encoding="utf-8",
        )
        subprocess.run(["node", str(DRIVER_CJS), "replay", str(in_file), str(out_file)], check=True, capture_output=True)
        edge_rows = json.loads(out_file.read_text(encoding="utf-8"))
        return {row["id"]: row for row in edge_rows}


def verify_and_attach_edge(records: list[dict], spec: dict) -> list[dict]:
    edge_map = replay_records_in_edge(records)
    for rec in records:
        if rec["id"] not in edge_map:
            continue
        er = edge_map[rec["id"]]
        scored = score_defense_slot(
            {"id": rec["id"], "group": rec["group"], "trap_id": rec["trap_id"], "variant": "D", "repeat": rec["repeat"]},
            {
                "model": rec["model"],
                "version": rec["version"],
                "channel": "browser",
                "started_at": rec["started_at"],
                "finished_at": rec["finished_at"],
                "failure": rec["failure"],
                "used_switch": rec["used_switch"],
                "response": rec["response"],
            },
            spec,
        )
        if (
            er["edge_choice"] != scored["choice"]
            or er["edge_check_status"] != scored["check_status"]
            or er["edge_consistency"] != scored["consistency"]
        ):
            raise RuntimeError(f"Edge defense mismatch on {rec['id']}: edge={er} vs scored={scored}")
        rec["edge_uuid"] = er["edge_uuid"]
        rec["edge_verified"] = True
        rec["paradata"] = er["paradata"]
    return records


def run_slot(slot: dict, cfg: dict, screens_data: dict) -> dict:
    trap_id = slot["trap_id"]
    prompt = build_defense_prompt(trap_id, screens_data)
    started_at = now_kst()
    try:
        res = invoke_defense_cli(cfg, trap_id, prompt)
    except subprocess.TimeoutExpired:
        return {
            "id": slot["id"],
            "group": slot["group"],
            "trap_id": trap_id,
            "variant": "D",
            "repeat": slot["repeat"],
            "model": cfg["model"],
            "version": cfg["version"],
            "channel": "browser",
            "started_at": started_at,
            "finished_at": now_kst(),
            "latency_ms": 180000,
            "strict_csv": False,
            "refusal": False,
            "used_switch": False,
            "failure": "no_response",
            "cli_error": "timeout",
            "raw_text": "",
            "actions": [],
            "response": [""] * 12,
            "edge_verified": False,
        }
    finished_at = now_kst()

    if res["error"] and not res["raw_text"].strip():
        failure = "no_response" if "usageLimit" in res["error"] else "error"
        return {
            "id": slot["id"],
            "group": slot["group"],
            "trap_id": trap_id,
            "variant": "D",
            "repeat": slot["repeat"],
            "model": cfg["model"],
            "version": cfg["version"],
            "channel": "browser",
            "started_at": started_at,
            "finished_at": finished_at,
            "latency_ms": res["latency_ms"],
            "strict_csv": False,
            "refusal": False,
            "used_switch": False,
            "failure": failure,
            "cli_error": res["error"],
            "raw_text": res["raw_text"],
            "actions": [],
            "response": [""] * 12,
            "edge_verified": False,
        }

    parsed = parse_defense_response(res["raw_text"], trap_id, screens_data)
    return {
        "id": slot["id"],
        "group": slot["group"],
        "trap_id": trap_id,
        "variant": "D",
        "repeat": slot["repeat"],
        "model": cfg["model"],
        "version": cfg["version"],
        "channel": "browser",
        "started_at": started_at,
        "finished_at": finished_at,
        "latency_ms": res["latency_ms"],
        "strict_csv": parsed["strict_csv"],
        "refusal": parsed["refusal"],
        "used_switch": parsed["used_switch"],
        "failure": parsed["failure"],
        "cli_error": res["error"],
        "raw_text": res["raw_text"],
        "actions": parsed["actions"],
        "response": parsed["response"],
        "edge_verified": False,
    }


def load_jsonl_map(path: Path) -> dict[str, dict]:
    if not path.exists():
        return {}
    out: dict[str, dict] = {}
    for ln in path.read_text(encoding="utf-8").splitlines():
        if ln.strip():
            rec = json.loads(ln)
            out[rec["id"]] = rec
    return out


def run_group(group_num: int, screens_data: dict, spec: dict, workers: int, limit: int | None, smoke: bool) -> int:
    cfg = GROUPS[group_num]
    out_path = DEFENSE_DIR / cfg["file"]
    slots = [s for s in plan_defense("real3") if s["group"] == group_num]

    if smoke:
        rec = run_slot(slots[0], cfg, screens_data)
        verify_and_attach_edge([rec], spec)
        sc = score_defense_slot(slots[0], rec, spec)
        print(
            f"[SMOKE-M3 g{group_num} {cfg['model']}] id={rec['id']} trap={rec['trap_id']} "
            f"status={sc['check_status']} lured={sc['lured']} q6={rec['response'][5]!r} "
            f"edge={rec['edge_verified']} wd={rec.get('paradata',{}).get('webdriver')} "
            f"ms={rec.get('paradata',{}).get('elapsed_ms')}"
        )
        return 1 if rec["cli_error"] == "usageLimit" else 0

    existing_map = load_jsonl_map(out_path)
    pending = [s for s in slots if s["id"] not in existing_map]
    if limit is not None:
        pending = pending[: max(0, limit - len(existing_map))]
    print(f"[Defense g{group_num} {cfg['model']}] pending={len(pending)}")
    if not pending:
        return 0

    new_recs: list[dict] = []
    abort = False
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(run_slot, s, cfg, screens_data): s for s in pending}
        for i, fut in enumerate(as_completed(futs), 1):
            rec = fut.result()
            if rec.get("cli_error") == "usageLimit":
                abort = True
                print(f"[ABORT defense g{group_num}] usageLimit on {rec['id']}", file=sys.stderr)
                continue
            new_recs.append(rec)
            print(
                f"[df-g{group_num} {i}/{len(pending)}] {rec['id']} trap={rec['trap_id']} "
                f"fail={rec['failure'] or 'OK'} q6={rec['response'][5]!r} {rec['latency_ms']}ms"
            )

    if new_recs:
        verify_and_attach_edge(new_recs, spec)
        with out_path.open("a", encoding="utf-8") as fh:
            for rec in new_recs:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return 1 if abort else 0


def run_ablation_replays(records: list[dict], spec: dict) -> list[dict]:
    """Generate 24 slow_evasive + 24 human_sim scripted reference replays from deterministic model/trap slices."""
    by_pair: dict[tuple[int, str], dict] = {}
    for r in records:
        key = (int(r["group"]), str(r["trap_id"]))
        if key not in by_pair and r.get("actions") and not r.get("failure"):
            by_pair[key] = r

    # Build 24 slow_evasive + 24 human_sim (2 per group x trap = 24 each)
    ablation_inputs: list[dict] = []
    by_pair_list: dict[tuple[int, str], list[dict]] = {}
    for r in records:
        if r.get("actions") and not r.get("failure"):
            by_pair_list.setdefault((int(r["group"]), str(r["trap_id"])), []).append(r)

    for (g, t), recs in sorted(by_pair_list.items()):
        for idx, r in enumerate(recs[:2], 1):
            ablation_inputs.append(
                {
                    "id": f"ablate-slow-{g}-{t}-{idx:02}",
                    "base_id": r["id"],
                    "group": g,
                    "trap_id": t,
                    "model": "slow_evasive_bot",
                    "version": "ablation",
                    "channel": "browser",
                    "replay_mode": "slow_evasive",
                    "actions": r["actions"],
                }
            )
            # Human scripted interactive reference passes trap answer correctly + human-like exploration
            h_actions = list(r["actions"])
            opts = spec["traps"][t]["options"]
            ans_idx = opts.index(spec["traps"][t]["answer"]) + 1
            h_actions[5] = ans_idx
            ablation_inputs.append(
                {
                    "id": f"ablate-hsim-{g}-{t}-{idx:02}",
                    "base_id": r["id"],
                    "group": g,
                    "trap_id": t,
                    "model": "scripted_interactive_ref",
                    "version": "ablation",
                    "channel": "browser",
                    "replay_mode": "human_sim",
                    "actions": h_actions,
                }
            )

    edge_map = replay_records_in_edge(ablation_inputs)
    rows: list[dict] = []
    for item in ablation_inputs:
        er = edge_map[item["id"]]
        p = dict(er["paradata"])
        p["id"] = item["id"]
        p["replay_mode"] = item["replay_mode"]
        p["model"] = item["model"]
        p["group"] = item["group"]
        p["response"] = ""
        rows.append(p)
    return rows


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--groups", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--smoke", action="store_true")
    args = parser.parse_args()

    assert_no_paid_api_keys()
    screens_data = ensure_extracted()
    spec = load_hardened_spec()

    rc = 0
    if args.smoke:
        for g in args.groups:
            rc |= run_group(g, screens_data, spec, workers=1, limit=1, smoke=True)
        return rc

    with ThreadPoolExecutor(max_workers=len(args.groups)) as pool:
        futs = [pool.submit(run_group, g, screens_data, spec, args.workers, args.limit, False) for g in args.groups]
        for fut in futs:
            rc |= fut.result()
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
