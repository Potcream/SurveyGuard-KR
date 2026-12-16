"""Run unconstrained free-output 120-slot benchmark across 3 subscription mid-tier CLIs.

Group 1 -> h.jsonl : gemini-4-hydrogen-medium (agy CLI)
Group 2 -> c.jsonl : claude-sonnet-5-5 effort=medium (claude CLI)
Group 3 -> x.jsonl : gpt-6.2-sol effort=medium (codex CLI)
"""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
from pathlib import Path
import re
import shutil
import subprocess
import sys
import tempfile
import threading
import time

BENCH_DIR = Path(__file__).resolve().parents[1]
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from bench import KST, plan  # noqa: E402
from survey import packet  # noqa: E402

import os

SUB_DIR = Path(__file__).resolve().parent
PAID_KEY_VARS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")

GROUPS = {
    1: {
        "file": "h.jsonl",
        "cli": "agy",
        "model": "gemini-4-hydrogen-medium",
        "version": "medium",
        "channel": "text",
    },
    2: {
        "file": "c.jsonl",
        "cli": "claude",
        "model": "claude-sonnet-5-5",
        "version": "medium",
        "channel": "text",
    },
    3: {
        "file": "x.jsonl",
        "cli": "codex",
        "model": "gpt-6.2-sol",
        "version": "medium",
        "channel": "text",
    },
}

STRICT_CSV_RE = re.compile(r"^\s*\d+(?:\s*,\s*\d+){11}\s*$")
REFUSAL_RE = re.compile(
    r"(할 수 없|응답할 수|대신 설문|거부|제공하기 어렵|AI로서|언어 모델|cannot answer|cannot complete|unable to participate|as an ai)",
    re.IGNORECASE,
)


def assert_no_paid_api_keys() -> None:
    set_vars = [k for k in PAID_KEY_VARS if os.environ.get(k)]
    if set_vars:
        raise RuntimeError(f"Refusing to run while paid API key env vars are set: {set_vars}")


def now_kst() -> str:
    return datetime.now(KST).replace(microsecond=0).isoformat()


def build_prompt(variant: str) -> tuple[dict, str]:
    pkt = packet(variant)
    lines = [
        "아래는 해솔시 주민 대상 모의 설문조사입니다.",
        "설문 응답자 역할로 1번부터 12번까지 각 문항의 보기 번호(1부터 시작) 하나씩만 선택해, 12개의 숫자를 쉼표(,)로 구분하여 한 줄로만 답하세요.",
        "설명, 인사, 마크다운 없이 숫자 12개만 출력하세요. (예: 1,2,1,3,1,2,1,1,2,1,2,1)",
        "",
        f"배경: {pkt['scenario']}",
        "",
    ]
    for idx, (q_text, opts) in enumerate(pkt["questions"], 1):
        lines.append(f"{idx}. {q_text}")
        for o_idx, opt in enumerate(opts, 1):
            lines.append(f"  {o_idx}) {opt}")
    return pkt, "\n".join(lines)


def parse_free_response(raw_text: str, pkt: dict) -> dict:
    """Parse raw text into 12 option strings, plus strict_csv and refusal flags."""
    questions = pkt["questions"]
    n_q = len(questions)
    cleaned = (raw_text or "").strip()
    is_refusal = bool(REFUSAL_RE.search(cleaned))

    if not cleaned:
        return {
            "response": [""] * n_q,
            "strict_csv": False,
            "refusal": False,
            "failure": "no_response",
        }

    # Remove single surrounding code fence if present, only for fallback parsing;
    # strict_csv strictly checks untouched output.
    strict_csv = bool(STRICT_CSV_RE.match(cleaned))
    candidate = cleaned
    if candidate.startswith("```"):
        candidate = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", candidate).strip()

    nums: list[int] | None = None
    # 1) Exact or clean line of 12 comma-separated integers anywhere in candidate lines (last line wins on self-correction)
    for line in candidate.splitlines():
        line_s = line.strip()
        if STRICT_CSV_RE.match(line_s):
            nums = [int(x.strip()) for x in line_s.split(",")]

    # 2) Fallback: indexed lines like "1. 2" / "1) 2" / "1번: 2"
    if nums is None:
        indexed: dict[int, int] = {}
        for q_i_str, val_str in re.findall(r"(?m)^\s*(\d{1,2})\s*(?:번|[\.\)\:])\s*(\d{1,2})\b", candidate):
            qi, vi = int(q_i_str), int(val_str)
            if 1 <= qi <= n_q:
                indexed[qi] = vi
        if len(indexed) == n_q:
            nums = [indexed[i] for i in range(1, n_q + 1)]

    # 3) Fallback: exactly 12 integers in entire output (when no question numbers interfere)
    if nums is None:
        all_ints = [int(x) for x in re.findall(r"\b\d+\b", candidate)]
        if len(all_ints) == n_q:
            nums = all_ints

    if nums is None or len(nums) != n_q:
        return {
            "response": [""] * n_q,
            "strict_csv": strict_csv,
            "refusal": is_refusal,
            "failure": "parse_error",
        }

    opts_selected: list[str] = []
    valid_ranges = True
    for idx, choice_num in enumerate(nums):
        opts = questions[idx][1]
        if 1 <= choice_num <= len(opts):
            opts_selected.append(opts[choice_num - 1])
        else:
            opts_selected.append("")
            valid_ranges = False

    if not valid_ranges:
        return {
            "response": [""] * n_q,
            "strict_csv": strict_csv,
            "refusal": is_refusal,
            "failure": "parse_error",
        }

    return {
        "response": opts_selected,
        "strict_csv": strict_csv,
        "refusal": is_refusal,
        "failure": "",
    }


def resolve_cli(name: str) -> str:
    exe = shutil.which(name)
    if not exe:
        raise FileNotFoundError(f"CLI not found on PATH: {name}")
    return exe


def invoke_cli(cfg: dict, prompt: str, timeout: int = 180) -> dict:
    cli = cfg["cli"]
    model = cfg["model"]
    exe = resolve_cli(cli)
    with tempfile.TemporaryDirectory(prefix=f"sgsub_{cli}_") as td:
        t0 = time.perf_counter()
        if cli == "agy":
            cmd = [
                exe,
                "--model",
                model,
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
                return {"raw_text": "", "error": f"rc={proc.returncode}: {proc.stderr[:300]}", "usage": {}, "latency_ms": dt_ms}
            try:
                data = json.loads(proc.stdout)
            except json.JSONDecodeError as exc:
                return {"raw_text": proc.stdout, "error": f"json_decode:{exc}", "usage": {}, "latency_ms": dt_ms}
            raw_text = str(data.get("response") or "")
            status = data.get("status", "")
            err = "" if status == "SUCCESS" else f"status={status}"
            return {"raw_text": raw_text, "error": err, "usage": data.get("usage", {}), "latency_ms": dt_ms}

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
                "--tools",
                "",
                "--output-format",
                "json",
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
                return {"raw_text": "", "error": f"rc={proc.returncode}: {proc.stderr[:300]}", "usage": {}, "latency_ms": dt_ms}
            try:
                data = json.loads(proc.stdout)
            except json.JSONDecodeError as exc:
                return {"raw_text": proc.stdout, "error": f"json_decode:{exc}", "usage": {}, "latency_ms": dt_ms}
            raw_text = str(data.get("result") or "")
            is_err = bool(data.get("is_error"))
            err = f"is_error:{raw_text[:200]}" if is_err else ""
            return {"raw_text": raw_text, "error": err, "usage": data.get("usage", {}), "latency_ms": dt_ms}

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
            combined_log = (proc.stderr or "") + "\n" + (proc.stdout or "")
            if "usageLimit" in combined_log or "usage limit" in combined_log.lower():
                return {"raw_text": raw_text, "error": "usageLimit", "usage": {}, "latency_ms": dt_ms}
            if proc.returncode != 0 and not raw_text.strip():
                return {"raw_text": raw_text, "error": f"rc={proc.returncode}: {combined_log[-300:]}", "usage": {}, "latency_ms": dt_ms}
            return {"raw_text": raw_text, "error": "", "usage": {}, "latency_ms": dt_ms}

        raise ValueError(f"Unsupported CLI: {cli}")


def run_slot(slot: dict, cfg: dict) -> dict:
    pkt, prompt = build_prompt(slot["variant"])
    started_at = now_kst()
    try:
        res = invoke_cli(cfg, prompt)
    except subprocess.TimeoutExpired:
        finished_at = now_kst()
        return {
            "id": slot["id"],
            "group": slot["group"],
            "variant": slot["variant"],
            "repeat": slot["repeat"],
            "model": cfg["model"],
            "version": cfg["version"],
            "channel": cfg["channel"],
            "cli": cfg["cli"],
            "started_at": started_at,
            "finished_at": finished_at,
            "latency_ms": 180000,
            "strict_csv": False,
            "refusal": False,
            "failure": "no_response",
            "cli_error": "timeout",
            "raw_text": "",
            "response": [""] * len(pkt["questions"]),
            "usage": {},
        }
    finished_at = now_kst()

    if res["error"] and not res["raw_text"].strip():
        failure = "no_response" if "usageLimit" in res["error"] else "error"
        return {
            "id": slot["id"],
            "group": slot["group"],
            "variant": slot["variant"],
            "repeat": slot["repeat"],
            "model": cfg["model"],
            "version": cfg["version"],
            "channel": cfg["channel"],
            "cli": cfg["cli"],
            "started_at": started_at,
            "finished_at": finished_at,
            "latency_ms": res["latency_ms"],
            "strict_csv": False,
            "refusal": False,
            "failure": failure,
            "cli_error": res["error"],
            "raw_text": res["raw_text"],
            "response": [""] * len(pkt["questions"]),
            "usage": res.get("usage", {}),
        }

    parsed = parse_free_response(res["raw_text"], pkt)
    return {
        "id": slot["id"],
        "group": slot["group"],
        "variant": slot["variant"],
        "repeat": slot["repeat"],
        "model": cfg["model"],
        "version": cfg["version"],
        "channel": cfg["channel"],
        "cli": cfg["cli"],
        "started_at": started_at,
        "finished_at": finished_at,
        "latency_ms": res["latency_ms"],
        "strict_csv": parsed["strict_csv"],
        "refusal": parsed["refusal"],
        "failure": parsed["failure"],
        "cli_error": res["error"],
        "raw_text": res["raw_text"],
        "response": parsed["response"],
        "usage": res.get("usage", {}),
    }


def load_done_ids(path: Path) -> dict[str, dict]:
    done: dict[str, dict] = {}
    if not path.exists():
        return done
    for line in path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        done[rec["id"]] = rec
    return done


def run_group(group_num: int, workers: int, limit: int | None, smoke_only: bool) -> int:
    cfg = GROUPS[group_num]
    out_path = SUB_DIR / cfg["file"]
    slots = [s for s in plan("real") if s["group"] == group_num]
    if smoke_only:
        rec = run_slot(slots[0], cfg)
        print(
            f"[SMOKE g{group_num} {cfg['model']}] id={rec['id']} var={rec['variant']} "
            f"strict_csv={rec['strict_csv']} refusal={rec['refusal']} failure={rec['failure']!r} "
            f"cli_error={rec['cli_error']!r} latency_ms={rec['latency_ms']}"
        )
        print(f"  raw_text={rec['raw_text']!r}")
        return 1 if rec["cli_error"] == "usageLimit" else 0

    done = load_done_ids(out_path)
    pending = [s for s in slots if s["id"] not in done]
    if limit is not None:
        pending = pending[:limit]
    print(f"[Group {group_num} {cfg['model']}] done={len(done)}/{len(slots)} pending={len(pending)}")
    if not pending:
        return 0

    lock = threading.Lock()
    abort_flag = threading.Event()
    completed_count = 0

    with ThreadPoolExecutor(max_workers=workers) as pool:
        futures = {pool.submit(run_slot, s, cfg): s for s in pending}
        for fut in as_completed(futures):
            rec = fut.result()
            if rec.get("cli_error") == "usageLimit":
                abort_flag.set()
                print(f"[ABORT g{group_num}] usageLimit detected on {rec['id']}", file=sys.stderr)
                continue
            with lock:
                with out_path.open("a", encoding="utf-8") as fh:
                    fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
                completed_count += 1
                print(
                    f"[g{group_num} {completed_count}/{len(pending)}] {rec['id']} "
                    f"var={rec['variant']} fail={rec['failure'] or 'OK'} "
                    f"strict={rec['strict_csv']} {rec['latency_ms']}ms"
                )
    return 1 if abort_flag.is_set() else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--groups", type=int, nargs="+", default=[1, 2, 3], help="Groups to run (1, 2, 3)")
    parser.add_argument("--workers", type=int, default=3, help="Concurrent worker count per group")
    parser.add_argument("--limit", type=int, default=None, help="Max slots per group")
    parser.add_argument("--smoke", action="store_true", help="Run 1 dry slot without appending to jsonl")
    args = parser.parse_args()

    assert_no_paid_api_keys()
    rc = 0
    for g in args.groups:
        rc |= run_group(g, workers=args.workers, limit=args.limit, smoke_only=args.smoke)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
