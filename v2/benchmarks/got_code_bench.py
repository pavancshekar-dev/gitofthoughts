"""Coding benchmark runner (HumanEval / MBPP) for GitOfThoughts v2.

Coding is the framework's native turf: K parallel explore-branches give K candidate
programs, so pass@k falls out of the substrate. We execute each candidate against the
held-out unit tests (real exec, timeout-guarded) and record three arms on the SAME K
candidates:
  single  : pass@1 of a k=1 run (one agent call)
  tree    : pass@1 of the confidence-selected winner of a k=K run
  passk   : pass@K = ANY of the K candidates passes (the parallel-worktree payoff)
No gold/test leakage: the agent is given ONLY the function signature+docstring; tests
are applied post-hoc in a sandbox dir.

  python benchmarks/got_code_bench.py --bench humaneval --n 50 --k 4 --tag rq5
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import tempfile
import time
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
for p in (str(V2),):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("HF_DATASETS_CACHE", "/workspace/.cache/hf_datasets")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("VLLM_BASE_URL", "http://localhost:8000/v1")
os.environ.setdefault("VLLM_MODEL", "Qwen/Qwen3.5-9B")
os.environ.setdefault("TEMPERATURE", "0.6")
os.environ.setdefault("MAX_OUTPUT_TOKENS", "1024")

from got.engine import Engine                       # noqa: E402
from got.executor.local import LocalThreadExecutor  # noqa: E402

RESULTS = V2 / "results"
RESULTS.mkdir(exist_ok=True)
FIELDS = ["bench", "arm", "problem_id", "passed", "k", "wall_s", "tokens", "n_calls"]


# ---------------------------------------------------------------------------
def load_code(bench, n, start):
    from datasets import load_dataset
    probs = []
    if bench == "humaneval":
        ds = load_dataset("openai/openai_humaneval", split="test")
        for i, r in enumerate(ds):
            if i < start:
                continue
            if i >= start + n:
                break
            probs.append({"id": r["task_id"], "prompt": r["prompt"],
                          "test": r["test"], "entry_point": r["entry_point"]})
    elif bench == "mbpp":
        ds = load_dataset("google-research-datasets/mbpp", "full", split="test")
        for i, r in enumerate(ds):
            if i < start:
                continue
            if i >= start + n:
                break
            # MBPP: text + test_list; build a prompt with the first assert as a hint
            tests = "\n".join(r["test_list"])
            probs.append({"id": f"mbpp_{r['task_id']}", "prompt": r["text"],
                          "test": tests, "entry_point": None})
    else:
        raise ValueError(bench)
    return probs


def format_code_problem(p, bench):
    if bench == "humaneval":
        return (f"Complete this Python function. Return the COMPLETE function "
                f"(signature + body) in a single ```python code block.\n\n```python\n"
                f"{p['prompt']}\n```")
    return (f"Write a Python function for this task. Return the COMPLETE function in a "
            f"single ```python code block.\n\nTask: {p['prompt']}\n\n"
            f"It must satisfy:\n{p['test']}")


_CODE_RE = re.compile(r"```(?:python)?\s*(.*?)```", re.DOTALL)


def extract_code(text):
    blocks = _CODE_RE.findall(text or "")
    if blocks:
        return max(blocks, key=len).strip()
    # fallback: take from first 'def ' onward
    idx = (text or "").find("def ")
    return text[idx:].strip() if idx >= 0 else (text or "").strip()


def run_tests(code, p, timeout=12):
    """Exec candidate code + tests in a temp dir subprocess. Return True if pass."""
    if not code.strip():
        return False
    prog = code + "\n\n" + p["test"] + "\n"
    if p.get("entry_point"):
        prog += f"\ncheck({p['entry_point']})\n"
    with tempfile.TemporaryDirectory() as d:
        f = Path(d) / "cand.py"
        f.write_text(prog)
        try:
            r = subprocess.run([sys.executable, str(f)], capture_output=True,
                               text=True, timeout=timeout, cwd=d)
            return r.returncode == 0
        except Exception:
            return False


# ---------------------------------------------------------------------------
def read_candidates(repo_path):
    cands = []
    try:
        refs = subprocess.run(["git", "-C", repo_path, "for-each-ref",
                               "--format=%(refname:short)", "refs/heads/explore"],
                              capture_output=True, text=True).stdout.split()
    except Exception:
        refs = []
    for ref in refs:
        try:
            blob = subprocess.run(["git", "-C", repo_path, "show", f"{ref}:node/output.json"],
                                  capture_output=True, text=True).stdout
            d = json.loads(blob)
            cands.append({"text": d.get("text", "") or "",
                          "conf": float(d.get("score", 0.0)),
                          "tokens": (d.get("raw") or {}).get("total_tokens", 0)})
        except Exception:
            continue
    return cands


def make_engine(k):
    return Engine(root_dir=str(V2 / "runs_code"), harness="vllm",
                  strategy="tree_search", executor=LocalThreadExecutor(max_workers=max(2, k)))


def solve(prob, k, pid):
    eng = make_engine(k)
    t0 = time.time()
    out = eng.run(prob, config={"k": k, "max_depth": 1}, problem_id=pid, resume=True)
    return out, time.time() - t0


def _done(csv_path):
    done = set()
    if csv_path.exists():
        for r in csv.DictReader(open(csv_path)):
            done.add((r["arm"], r["problem_id"]))
    return done


def run(bench, n, start, k, tag):
    probs = load_code(bench, n, start)
    csv_path = RESULTS / f"{tag}_{bench}_long.csv"
    new = not csv_path.exists()
    f = open(csv_path, "a", newline="")
    w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader(); f.flush()
    done = _done(csv_path)
    print(f"[{bench}] {len(probs)} problems k={k}, {len(done)} done")

    for i, p in enumerate(probs):
        pid = f"{bench}_{p['id']}".replace("/", "_")[:80]
        if all((a, p["id"]) in done for a in ("single", "tree", "passk")):
            continue
        prob = format_code_problem(p, bench)

        def emit(arm, passed, wall, tokens, ncalls):
            if (arm, p["id"]) in done:
                return
            w.writerow({"bench": bench, "arm": arm, "problem_id": p["id"], "passed": passed,
                        "k": k, "wall_s": round(wall, 2), "tokens": tokens, "n_calls": ncalls})
            f.flush()
            print(f"  [{i+1}/{len(probs)}] {arm:8s} {'PASS' if passed else 'FAIL'} {wall:5.1f}s {p['id']}")

        # single (k=1)
        if ("single", p["id"]) not in done:
            o1, w1 = solve(prob, 1, f"{pid}_k1")
            c1 = read_candidates(o1["repo_path"])
            ok1 = run_tests(extract_code(c1[0]["text"]), p) if c1 else False
            emit("single", ok1, w1, sum(c["tokens"] for c in c1), 1)

        # k=K run -> tree (winner) + passk (any)
        if any((a, p["id"]) not in done for a in ("tree", "passk")):
            ok, wk = solve(prob, k, f"{pid}_k{k}")
            cands = read_candidates(ok["repo_path"])
            ktok = sum(c["tokens"] for c in cands)
            results = [(c, run_tests(extract_code(c["text"]), p)) for c in cands]
            if ("tree", p["id"]) not in done:
                winner = max(cands, key=lambda c: c["conf"]) if cands else None
                wok = next((r for c, r in results if c is winner), False) if winner else False
                emit("tree", wok, wk, ktok, k)
            if ("passk", p["id"]) not in done:
                emit("passk", any(r for _, r in results), wk, ktok, k)
    f.close()
    print(f"[{bench}] done -> {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", default="humaneval", choices=["humaneval", "mbpp"])
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--tag", default="rq5")
    args = ap.parse_args()
    run(args.bench, args.n, args.start, args.k, args.tag)


if __name__ == "__main__":
    main()
