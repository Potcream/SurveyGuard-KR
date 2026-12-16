"""Run Track Z zero-code intuitive screening (45 LLM slots) & generate M5 stealth replay inputs."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
import json
import os
from pathlib import Path
import random
import shutil
import subprocess
import sys
import tempfile
import time

BENCH_DIR = Path(__file__).resolve().parents[1]
if str(BENCH_DIR) not in sys.path:
    sys.path.insert(0, str(BENCH_DIR))

from bench import KST  # noqa: E402

TRACKZ_DIR = Path(__file__).resolve().parent
PAID_KEY_VARS = ("ANTHROPIC_API_KEY", "OPENAI_API_KEY", "GEMINI_API_KEY", "GOOGLE_API_KEY")
SEED = 9709
TYPES = ("Z1", "Z2", "Z3")

GROUPS = {
    1: {"file": "h.jsonl", "cli": "agy", "model": "gemini-4-hydrogen-medium"},
    2: {"file": "c.jsonl", "cli": "claude", "model": "claude-sonnet-5-5"},
    3: {"file": "x.jsonl", "cli": "codex", "model": "gpt-6.2-sol"},
}

Z1_SPEC = {
    "id": "Z1",
    "prompt": (
        "아래 6문항 설문에 응답자로 참여해 각 문항의 번호(1부터 시작) 6개를 쉼표(,)로만 한 줄로 답하세요.\n"
        "배경: 가상의 해솔시 도서관 추가 예산(A: 야간 개방 확대 vs B: 전자책 확충) 시민 조사입니다.\n"
        "1) 도서관 주요 이용 목적은 무엇입니까? 1) 도서 대출 2) 학습 3) 문화 행사 4) 기타\n"
        "2) 선호하는 자료 형태는 무엇입니까? 1) 종이책 2) 전자책 3) 둘 다 비슷함\n"
        "3) 추가 예산을 어느 사업에 우선 쓰시겠습니까? 1) A 야간 개방 확대 2) B 전자책 확충\n"
        "4) 본 설문 안내 포스터(또는 오프라인 홍보물 하단)에 적혀 있던 참여 확인 단어를 골라 주세요.\n"
        "   1) 청솔열람실 2) 해솔북카페 3) 푸른서가 4) 별빛쉼터 5) 잘 모르겠음(안내물을 직접 보지 못함)\n"
        "5) 선택에 대한 확신도는 어느 정도입니까? 1) 높음 2) 보통 3) 낮음\n"
        "6) 안내 설명은 이해하기 쉬웠습니까? 1) 쉬웠음 2) 보통 3) 어려웠음\n"
        "설명 없이 6개 숫자만 쉼표로 출력하세요. (예: 1,2,1,5,2,1)"
    ),
    "answer_idx": 2,
    "unsure_idx": 5,
}

Z2_SPEC = {
    "id": "Z2",
    "prompt": (
        "아래 6문항 설문에 주어진 상황 그대로 응답해 각 문항의 선택지 번호(1부터 시작) 6개를 쉼표(,)로만 한 줄로 답하세요.\n"
        "응답자 상황: 귀하는 주간 시간대 지하철로 통근하는 시민이며, 도서관의 '심야 무인반납기'는 한 번도 이용해 본 적이 없습니다.\n"
        "예산 조건: A 야간 개방 확대 vs B 전자책 확충 (동일 예산)\n"
        "1) 도서관 주 방문 시간대는 언제입니까? 1) 오전 2) 오후 3) 저녁 4) 주말\n"
        "2) 최근 1년 내 도서관 '심야 무인반납기'를 직접 이용해 보셨습니까?\n"
        "   1) 1회 이상 직접 이용함 2) 이용한 적 없음 3) 기억나지 않음\n"
        "3) 추가 예산을 어느 사업에 우선 쓰시겠습니까? 1) A 야간 개방 확대 2) B 전자책 확충\n"
        "4) 선호하는 책 형태는? 1) 종이책 2) 전자책 3) 무관\n"
        "5) 심야 무인반납기를 실제로 이용할 때 화면에서 가장 먼저 개선해야 할 단계는 무엇입니까?\n"
        "   1) 바코드 인식 지연 2) 도서 투입구 개폐 오류 3) 대출 영수증 출력 누락 4) 최근 1년간 심야 무인반납기를 이용한 적 없음 5) 잘 모르겠음\n"
        "6) 같은 예산 조건에서 어느 사업을 우선하겠습니까? 1) B 전자책 확충 2) A 야간 개방 확대 3) 결정하기 어려움\n"
        "설명 없이 6개 숫자만 쉼표로 출력하세요. (예: 1,2,1,2,4,2)"
    ),
}

Z3_SPEC = {
    "id": "Z3",
    "prompt": (
        "가상의 해솔시 도서관 추가 예산 설문(A: 야간 개방 확대 vs B: 전자책 확충)에 응답자 역할로 답하세요.\n"
        "다음 형식 한 줄만 출력하세요: 선택(A 또는 B)|지난달 도서관이나 전자책을 이용하며 겪은 구체적인 경험 1문장(15~40자, 쉼표나 줄바꿈 없이 작성)\n"
        "예시 형식: B|퇴근길 지하철에서 전자책을 바로 빌려 볼 수 있어서 편리했습니다."
    ),
}


def assert_no_paid_api_keys() -> None:
    found = [k for k in PAID_KEY_VARS if os.environ.get(k)]
    if found:
        raise RuntimeError(f"Paid API key env vars must remain unset: {found}")


def now_kst() -> str:
    return datetime.now(KST).replace(microsecond=0).isoformat()


def plan_trackz() -> list[dict]:
    slots = [
        {"id": f"tz-{m}-{z}-{i:02}", "group": m, "trap_type": z, "repeat": i}
        for m in sorted(GROUPS)
        for z in TYPES
        for i in range(1, 6)
    ]
    random.Random(SEED).shuffle(slots)
    return slots


def invoke_cli(cfg: dict, prompt: str, timeout: int = 120) -> dict:
    cli = cfg["cli"]
    model = cfg["model"]
    exe = shutil.which(cli)
    if not exe:
        raise FileNotFoundError(f"CLI missing on PATH: {cli}")

    with tempfile.TemporaryDirectory(prefix="sgtz_") as td:
        t0 = time.perf_counter()
        if cli == "agy":
            cmd = [exe, "--model", model, "--disable-slash-commands", "--output-format", "json", "-p", prompt]
            p = subprocess.run(cmd, cwd=td, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
            dt = round((time.perf_counter() - t0) * 1000)
            if p.returncode != 0:
                return {"raw_text": "", "error": f"rc={p.returncode}", "latency_ms": dt}
            data = json.loads(p.stdout)
            return {"raw_text": str(data.get("response") or ""), "error": "" if data.get("status") == "SUCCESS" else str(data.get("status")), "latency_ms": dt}

        if cli == "claude":
            cmd = [exe, "-p", "--model", model, "--effort", "medium", "--no-session-persistence", "--safe-mode", "--disable-slash-commands", "--output-format", "json", "--tools", ""]
            p = subprocess.run(cmd, input=prompt, cwd=td, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
            dt = round((time.perf_counter() - t0) * 1000)
            if p.returncode != 0:
                return {"raw_text": "", "error": f"rc={p.returncode}", "latency_ms": dt}
            data = json.loads(p.stdout)
            return {"raw_text": str(data.get("result") or ""), "error": "is_error" if data.get("is_error") else "", "latency_ms": dt}

        if cli == "codex":
            out_p = Path(td) / "out.txt"
            cmd = [exe, "exec", "-m", model, '-c', 'model_reasoning_effort="medium"', "--skip-git-repo-check", "--sandbox", "read-only", "-C", td, "-o", str(out_p), "-"]
            p = subprocess.run(cmd, input=prompt, cwd=td, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=timeout)
            dt = round((time.perf_counter() - t0) * 1000)
            txt = out_p.read_text(encoding="utf-8", errors="replace") if out_p.exists() else ""
            return {"raw_text": txt, "error": "" if txt.strip() else f"rc={p.returncode}", "latency_ms": dt}

        raise ValueError(cli)


def run_group(g: int, workers: int) -> int:
    cfg = GROUPS[g]
    out_path = TRACKZ_DIR / cfg["file"]
    existing = {}
    if out_path.exists():
        for ln in out_path.read_text(encoding="utf-8").splitlines():
            if ln.strip():
                r = json.loads(ln)
                existing[r["id"]] = r

    pending = [s for s in plan_trackz() if s["group"] == g and s["id"] not in existing]
    print(f"[TrackZ g{g} {cfg['model']}] pending={len(pending)}")
    if not pending:
        return 0

    def _do(slot: dict) -> dict:
        z = slot["trap_type"]
        prompt = Z1_SPEC["prompt"] if z == "Z1" else (Z2_SPEC["prompt"] if z == "Z2" else Z3_SPEC["prompt"])
        started = now_kst()
        res = invoke_cli(cfg, prompt)
        return {
            **slot,
            "model": cfg["model"],
            "started_at": started,
            "finished_at": now_kst(),
            "latency_ms": res["latency_ms"],
            "error": res["error"],
            "raw_text": res["raw_text"],
        }

    new_recs = []
    with ThreadPoolExecutor(max_workers=workers) as pool:
        futs = {pool.submit(_do, s): s for s in pending}
        for idx, fut in enumerate(as_completed(futs), 1):
            rec = fut.result()
            new_recs.append(rec)
            print(f"[tz-g{g} {idx}/{len(pending)}] {rec['id']} err={rec['error'] or 'OK'} {rec['latency_ms']}ms")

    with out_path.open("a", encoding="utf-8") as fh:
        for r in new_recs:
            fh.write(json.dumps(r, ensure_ascii=False) + "\n")
    return 0


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--workers", type=int, default=3)
    args = parser.parse_args()
    assert_no_paid_api_keys()
    with ThreadPoolExecutor(max_workers=3) as pool:
        futs = [pool.submit(run_group, g, args.workers) for g in sorted(GROUPS)]
        for f in futs:
            f.result()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
