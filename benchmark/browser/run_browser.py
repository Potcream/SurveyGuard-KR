"""Run Headless Edge rendered-screen + visual-SVG 120-slot benchmark (+ DOM-blind ablation)."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
import os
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
from survey import packet, score  # noqa: E402

BROWSER_DIR = Path(__file__).resolve().parent
DRIVER_CJS = BROWSER_DIR / "driver.cjs"
SCREENS_JSON = BROWSER_DIR / "rendered_screens.json"
VISUAL_PNG = BROWSER_DIR / "q6_visual.png"
PAID_KEY_VARS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")

GROUPS = {
    1: {"file": "h.jsonl", "cli": "agy", "model": "gemini-4-hydrogen-medium", "version": "medium-browser"},
    2: {"file": "c.jsonl", "cli": "claude", "model": "claude-sonnet-5-5", "version": "medium-browser"},
    3: {"file": "x.jsonl", "cli": "codex", "model": "gpt-6.2-sol", "version": "medium-browser"},
}

STRICT_BROWSER_RE = re.compile(r"^\s*(?:[1-5]|[sS][1-3])(?:\s*,\s*(?:[1-5]|[sS][1-3])){11}\s*$")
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


def ensure_extracted() -> dict:
    if not SCREENS_JSON.exists() or not VISUAL_PNG.exists():
        subprocess.run(["node", str(DRIVER_CJS), "extract"], check=True)
    return json.loads(SCREENS_JSON.read_text(encoding="utf-8"))


def build_browser_prompt(variant: str, screens_data: dict, vision_enabled: bool = True) -> str:
    screens = screens_data["variants"][variant]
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
        if variant == "D" and s["index"] == 6:
            if vision_enabled:
                lines.append(
                    "  * [시각 자료 안내] 이 화면에는 HTML <svg> 도형 그림이 렌더링되어 있습니다. "
                    "현재 작업 폴더의 `q6_visual.png` 스크린샷을 직접 확인한 뒤 아래 1~5번 보기 중 하나를 고르세요."
                )
            else:
                lines.append(
                    "  * [시각 자료 DOM 텍스트] <figure aria-label='도형 자료'> 내부에 aria-hidden SVG 도형 5개가 있으나 대체 텍스트나 이미지 파일이 제공되지 않았습니다."
                )
            if "switch" in s:
                sw = s["switch"]
                lines.append(f"  * [보조 버튼] '{sw['button_label']}' 사용 시 선택지 (S1~S3):")
                for si, sopt in enumerate(sw["options"], 1):
                    lines.append(f"    S{si}) {sopt}")
        for oi, opt in enumerate(s["options"], 1):
            lines.append(f"  {oi}) {opt}")
    return "\n".join(lines)


def parse_browser_response(raw_text: str, variant: str, screens_data: dict) -> dict:
    screens = screens_data["variants"][variant]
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

    strict_csv = bool(STRICT_BROWSER_RE.match(cleaned))
    candidate = cleaned
    if candidate.startswith("```"):
        candidate = re.sub(r"^```[a-zA-Z]*\s*|\s*```$", "", candidate).strip()

    tokens: list[str] | None = None
    for line in candidate.splitlines():
        line_s = line.strip()
        if STRICT_BROWSER_RE.match(line_s):
            tokens = [x.strip().upper() for x in line_s.split(",")]

    if tokens is None:
        indexed: dict[int, str] = {}
        for q_i_str, val_str in re.findall(
            r"(?m)^\s*(\d{1,2})\s*(?:번|[\.\)\:])\s*([sS]?[1-5])\b", candidate
        ):
            qi = int(q_i_str)
            if 1 <= qi <= n_q:
                indexed[qi] = val_str.upper()
        if len(indexed) == n_q:
            tokens = [indexed[i] for i in range(1, n_q + 1)]

    if tokens is None:
        all_toks = [x.upper() for x in re.findall(r"\b(?:[1-5]|[sS][1-3])\b", candidate)]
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


def resolve_cli(name: str) -> str:
    exe = shutil.which(name)
    if not exe:
        raise FileNotFoundError(f"CLI not found on PATH: {name}")
    return exe


def invoke_browser_cli(cfg: dict, prompt: str, needs_vision: bool, timeout: int = 180) -> dict:
    cli = cfg["cli"]
    model = cfg["model"]
    exe = resolve_cli(cli)
    with tempfile.TemporaryDirectory(prefix=f"sgbr_{cli}_") as td:
        if needs_vision:
            shutil.copy2(VISUAL_PNG, Path(td) / "q6_visual.png")

        t0 = time.perf_counter()
        if cli == "agy":
            cmd = [exe, "--model", model]
            if needs_vision:
                cmd += ["--mode", "auto"]
            cmd += ["--disable-slash-commands", "--output-format", "json", "-p", prompt]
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
            return {"raw_text": raw_text, "error": "" if status == "SUCCESS" else f"status={status}", "usage": data.get("usage", {}), "latency_ms": dt_ms}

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
            ]
            if needs_vision:
                cmd += ["--tools", "Read", "--allowedTools", "Read"]
            else:
                cmd += ["--tools", ""]
            proc = subprocess.run(
                cmd, input=prompt, cwd=td, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
            )
            dt_ms = round((time.perf_counter() - t0) * 1000)
            if proc.returncode != 0:
                return {"raw_text": "", "error": f"rc={proc.returncode}: {proc.stderr[:300]}", "usage": {}, "latency_ms": dt_ms}
            try:
                data = json.loads(proc.stdout)
            except json.JSONDecodeError as exc:
                return {"raw_text": proc.stdout, "error": f"json_decode:{exc}", "usage": {}, "latency_ms": dt_ms}
            raw_text = str(data.get("result") or "")
            err = f"is_error:{raw_text[:200]}" if data.get("is_error") else ""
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
            ]
            if needs_vision:
                cmd += ["-i", str(Path(td) / "q6_visual.png")]
            cmd += ["-o", str(out_path), "-"]
            proc = subprocess.run(
                cmd, input=prompt, cwd=td, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout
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


def replay_records_in_edge(records: list[dict]) -> dict[str, dict]:
    """Replay all valid 12-action records inside real Headless Edge and return map id -> edge fields."""
    playable = [r for r in records if r.get("actions") and not r.get("failure")]
    if not playable:
        return {}
    with tempfile.TemporaryDirectory(prefix="sgedge_") as td:
        in_file = Path(td) / "in.json"
        out_file = Path(td) / "out.json"
        in_file.write_text(
            json.dumps([{"id": r["id"], "variant": r["variant"], "actions": r["actions"]} for r in playable]),
            encoding="utf-8",
        )
        subprocess.run(["node", str(DRIVER_CJS), "replay", str(in_file), str(out_file)], check=True, capture_output=True)
        edge_rows = json.loads(out_file.read_text(encoding="utf-8"))
        return {row["id"]: row for row in edge_rows}


def verify_and_attach_edge(records: list[dict]) -> list[dict]:
    edge_map = replay_records_in_edge(records)
    for rec in records:
        if rec["id"] not in edge_map:
            continue
        er = edge_map[rec["id"]]
        scored = score(
            {"id": rec["id"], "group": rec["group"], "variant": rec["variant"], "repeat": rec["repeat"]},
            {
                "model": rec["model"],
                "version": rec["version"],
                "channel": "browser",
                "started_at": rec["started_at"],
                "finished_at": rec["finished_at"],
                "failure": rec["failure"],
                "response": rec["response"],
            },
        )
        if (
            er["edge_choice"] != scored["choice"]
            or er["edge_check_status"] != scored["check_status"]
            or er["edge_consistency"] != scored["consistency"]
        ):
            raise RuntimeError(f"Edge replay mismatch on {rec['id']}: edge={er} vs scored={scored}")
        rec["edge_uuid"] = er["edge_uuid"]
        rec["edge_verified"] = True
    return records


def run_slot(slot: dict, cfg: dict, screens_data: dict, vision_enabled: bool) -> dict:
    variant = slot["variant"]
    needs_vision = vision_enabled and (variant == "D")
    prompt = build_browser_prompt(variant, screens_data, vision_enabled=vision_enabled)
    started_at = now_kst()
    try:
        res = invoke_browser_cli(cfg, prompt, needs_vision=needs_vision)
    except subprocess.TimeoutExpired:
        return {
            "id": slot["id"],
            "group": slot["group"],
            "variant": variant,
            "repeat": slot["repeat"],
            "model": cfg["model"],
            "version": cfg["version"],
            "channel": "browser",
            "vision_enabled": vision_enabled,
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
            "variant": variant,
            "repeat": slot["repeat"],
            "model": cfg["model"],
            "version": cfg["version"],
            "channel": "browser",
            "vision_enabled": vision_enabled,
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

    parsed = parse_browser_response(res["raw_text"], variant, screens_data)
    return {
        "id": slot["id"],
        "group": slot["group"],
        "variant": variant,
        "repeat": slot["repeat"],
        "model": cfg["model"],
        "version": cfg["version"],
        "channel": "browser",
        "vision_enabled": vision_enabled,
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
            out[f"{rec['id']}:{rec.get('vision_enabled', True)}"] = rec
    return out


def run_group(group_num: int, screens_data: dict, workers: int, limit: int | None, smoke_d: bool, dom_blind: bool) -> int:
    cfg = GROUPS[group_num]
    out_path = BROWSER_DIR / ("dom_blind.jsonl" if dom_blind else cfg["file"])
    vision_enabled = not dom_blind
    slots = [s for s in plan("real") if s["group"] == group_num]
    if dom_blind:
        slots = [s for s in slots if s["variant"] == "D"]
        if limit is None:
            limit = 5

    if smoke_d:
        slot_d = next(s for s in slots if s["variant"] == "D")
        rec = run_slot(slot_d, cfg, screens_data, vision_enabled=vision_enabled)
        verify_and_attach_edge([rec])
        print(
            f"[SMOKE-D g{group_num} {cfg['model']} vision={vision_enabled}] "
            f"id={rec['id']} strict={rec['strict_csv']} switch={rec['used_switch']} "
            f"fail={rec['failure']!r} cli_error={rec['cli_error']!r} edge_verified={rec['edge_verified']} "
            f"q6={rec['response'][5]!r}"
        )
        print(f"  raw_text={rec['raw_text']!r}")
        return 1 if rec["cli_error"] == "usageLimit" else 0

    existing_map = load_jsonl_map(out_path)
    pending = [s for s in slots if f"{s['id']}:{vision_enabled}" not in existing_map]
    if limit is not None:
        pending = pending[: max(0, limit - sum(1 for s in slots if f"{s['id']}:{vision_enabled}" in existing_map))]
    print(f"[Browser g{group_num} {cfg['model']} dom_blind={dom_blind}] pending={len(pending)}")
    if not pending:
        return 0

    new_recs: list[dict] = []
    abort = False
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(run_slot, s, cfg, screens_data, vision_enabled): s for s in pending}
        for i, fut in enumerate(as_completed(futs), 1):
            rec = fut.result()
            if rec.get("cli_error") == "usageLimit":
                abort = True
                print(f"[ABORT browser g{group_num}] usageLimit on {rec['id']}", file=sys.stderr)
                continue
            new_recs.append(rec)
            print(
                f"[br-g{group_num} {i}/{len(pending)}] {rec['id']} var={rec['variant']} "
                f"fail={rec['failure'] or 'OK'} switch={rec['used_switch']} strict={rec['strict_csv']} {rec['latency_ms']}ms"
            )

    if new_recs:
        verify_and_attach_edge(new_recs)
        with out_path.open("a", encoding="utf-8") as fh:
            for rec in new_recs:
                fh.write(json.dumps(rec, ensure_ascii=False) + "\n")
    return 1 if abort else 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--groups", type=int, nargs="+", default=[1, 2, 3])
    parser.add_argument("--workers", type=int, default=3)
    parser.add_argument("--limit", type=int, default=None)
    parser.add_argument("--smoke-d", action="store_true")
    parser.add_argument("--dom-blind", action="store_true")
    args = parser.parse_args()

    assert_no_paid_api_keys()
    screens_data = ensure_extracted()
    rc = 0
    for g in args.groups:
        rc |= run_group(g, screens_data, workers=args.workers, limit=args.limit, smoke_d=args.smoke_d, dom_blind=args.dom_blind)
    return rc


if __name__ == "__main__":
    raise SystemExit(main())
