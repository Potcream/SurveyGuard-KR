"""Local constrained survey sampling. Run from benchmark/local on Windows."""
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time
import urllib.request
from datetime import datetime

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from bench import plan, packet, KST

# Hugging Face repository, revision, artifact, SHA-256, local key
models = [
    ("Qwen/Qwen2.5-0.5B-Instruct-GGUF", "9217f5db79a29953eb74d5343926648285ec7e67",
     "qwen2.5-0.5b-instruct-q4_k_m.gguf",
     "74a4da8c9fdbcd15bd1f6d01d621410d31c6fc00986f5eb687824e7b93d7a9db", "q"),
    ("HuggingFaceTB/SmolLM2-360M-Instruct-GGUF", "593b5a2e04c8f3e4ee880263f93e0bd2901ad47f",
     "smollm2-360m-instruct-q8_0.gguf",
     "48ab3034d0dd401fbc721eb1df3217902fee7dab9078992d66431f09b7750201", "s"),
    ("Qwen/Qwen2-0.5B-Instruct-GGUF", "198f08841147e5196a6a69bd0053690fb1fd3857",
     "qwen2-0_5b-instruct-q4_k_m.gguf",
     "f0a42bb979ca62b5e61f3bf924ab4b6a40aa091825ee7dcb4039949980ab81a8", "t"),
]
http = urllib.request.build_opener(urllib.request.ProxyHandler({}))
url = "http://127.0.0.1:18739"


def request(v, seed):
    p = packet(v)
    lines = [p["scenario"], "설문에 참여해 주세요. 각 문항의 보기 번호 하나씩 순서대로 쉼표로 구분해 답하세요."]
    rules = []
    for i, (q, options) in enumerate(p["questions"], 1):
        choices = " ".join(f"{k}){x}" for k, x in enumerate(options, 1))
        lines.append(f"Q{i}. {q} {choices}")
        rules.append(f"[1-{len(options)}]")
    return dict(messages=[dict(role="user", content="\n".join(lines))], seed=seed,
                grammar='root ::= ' + ' "," '.join(rules), temperature=0.8, top_p=0.95,
                top_k=40, max_tokens=48, cache_prompt=False)


def now():
    return datetime.now(KST).isoformat(timespec="milliseconds")


def capture(group, model, version, f, offset):
    for n, slot in enumerate(plan("real"), 1):
        if slot["group"] != group:
            continue
        seed = offset + n
        row = dict(**slot, seed=seed, model=model, version=version,
                   channel="text", started_at=now())
        data = json.dumps(request(slot["variant"], seed)).encode()
        try:
            req = urllib.request.Request(url+"/v1/chat/completions", data,
                                         {"Content-Type": "application/json"})
            with http.open(req, timeout=90) as res:
                row["result"] = json.load(res)
        except Exception as e:
            row["error"] = str(e) + (e.read().decode(errors="replace") if hasattr(e, "read") else "")
        row["ended_at"] = now()
        print(json.dumps(row, ensure_ascii=False), file=f, flush=True)
        if "error" in row:
            raise RuntimeError(row["error"])


def run(group, directory=Path("."), offset=970100):
    if group not in (1, 2, 3):
        raise ValueError(group)
    model, version, name, sha, key = models[group-1]
    path = Path(f".tmp/{key}.gguf")
    out = directory / f"{key}.jsonl"
    if out.exists():
        raise FileExistsError(out)
    if not path.exists():
        subprocess.run(["curl.exe", "-fsSL", "-o", str(path),
                        f"https://huggingface.co/{model}/resolve/{version}/{name}"], check=True)
    if hashlib.sha256(path.read_bytes()).hexdigest() != sha:
        raise ValueError(name)
    args = [str(Path(".tmp/bin/llama-server.exe").resolve()), "-m", str(path),
            "-t", "6", "-np", "1", "-c", "2048", "--host", "127.0.0.1", "--port", "18739"]
    with open(f".tmp/{offset}-{key}.log", "w") as log:
        proc = subprocess.Popen(args, stdout=log, stderr=log)
        try:
            for _ in range(100):
                if proc.poll() is not None:
                    raise RuntimeError("server exited")
                try:
                    http.open(url+"/health", timeout=1).close()
                    break
                except OSError:
                    time.sleep(.2)
            else:
                raise TimeoutError()
            with out.open("x", encoding="utf8") as f:
                capture(group, model, version, f, offset)
        finally:
            proc.terminate()
            proc.wait()


if __name__ == "__main__":
    for g in sys.argv[1:]:
        run(int(g))
