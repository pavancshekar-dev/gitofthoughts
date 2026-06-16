"""Benchmark runner for GitOfThoughts v2.

Drives the `got` Engine over reasoning benchmarks and compares aggregation arms on
IDENTICAL candidate sets (clean paired comparison). No gold is ever passed into the
agent; answers are scored post-hoc (no leakage / no reward hacking).

Arms (per problem):
  single     : tree_search k=1 depth=1  (one agent call, the baseline)
  tree_kK    : tree_search k=K          (merge winner, selected by self-confidence)
  vote_kK    : majority vote over the SAME K explore-branch candidates
  concat_kK  : one synthesis call over the SAME K candidates
The K candidates for tree/vote/concat come from ONE Engine run (read back from the
explore/* branches in the git repo), so the three aggregators are perfectly paired.

Outputs results/<tag>_long.csv (one row per problem×arm) — append-only, resumable.

  python benchmarks/got_bench.py --bench gpqa --n 50 --k 4 --tag rq12
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import re
import subprocess
import sys
import time
from collections import Counter
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
RETREVAL = Path("/workspace/retreval_git")
for p in (str(V2), str(RETREVAL), str(RETREVAL / "benchmarks")):
    if p not in sys.path:
        sys.path.insert(0, p)

os.environ.setdefault("HF_HUB_CACHE", "/home/node/.cache/huggingface/hub")
os.environ.setdefault("HF_DATASETS_CACHE", "/workspace/.cache/hf_datasets")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")
os.environ.setdefault("VLLM_BASE_URL", "http://localhost:8000/v1")
os.environ.setdefault("VLLM_MODEL", "Qwen/Qwen3.5-9B")
os.environ.setdefault("TEMPERATURE", "0.5")
os.environ.setdefault("MAX_OUTPUT_TOKENS", "1536")

from got.engine import Engine                       # noqa: E402
from got.executor.local import LocalThreadExecutor  # noqa: E402
from got.harness.vllm_openai import VLLMHarness      # noqa: E402
from benchmarks.bench_common import load_problems, math_extract, math_match  # noqa: E402
from src.utils.mcq_utils import extract_mc_letter  # noqa: E402


def _force_extract_letter(text):
    """Last-resort MCQ extraction: one cheap LLM call to read the reasoning and
    commit to a letter (handles cut-off responses). Fair (no gold), applied to all arms."""
    if not text.strip():
        return ""
    prompt = ("Below is a worked solution to a multiple-choice question with options "
              "A, B, C, D.\n\n" + text[-1800:] +
              "\n\nWhat is the final answer? Reply with ONLY one letter: A, B, C, or D.")
    try:
        out, _ = _SYNTH._call(prompt, 60)
    except Exception:
        return ""
    lt = extract_mc_letter(out)
    if lt:
        return lt
    s = out.strip()[:1].upper()
    return s if s in "ABCD" else ""


def predict(p, cand):
    """Robust prediction from a candidate. MCQ: parsed answer -> letter-in-text ->
    GOT_RESULT json -> LLM force-extract. Math: boxed/expression -> answer field."""
    text = cand.get("text") or ""
    ans = cand.get("answer") or ""
    if p.get("is_mcq"):
        for src in (ans, text):
            lt = extract_mc_letter(src)
            if lt:
                return lt
        m = re.findall(r'"answer"\s*:\s*"?\(?([A-Da-d])\)?', text)
        if m:
            return m[-1].upper()
        return _force_extract_letter(text)
    return math_extract(text) or math_extract(ans) or ans.strip()


def is_ok(p, pred):
    if not pred:
        return False
    if p.get("is_mcq"):
        return str(pred).upper() == str(p["expected"]).upper()
    ok, _ = math_match(str(pred), p["expected"])
    return ok


def vote_preds(preds):
    nz = [x for x in preds if x]
    if not nz:
        return ""
    return Counter(nz).most_common(1)[0][0]

RESULTS = V2 / "results"
RESULTS.mkdir(exist_ok=True)
FIELDS = ["bench", "arm", "problem_id", "domain", "expected", "predicted",
          "passed", "k", "wall_s", "tokens", "n_calls"]

_SYNTH = VLLMHarness()  # for concat synthesis + single-call fallback


# ---------------------------------------------------------------------------
# read the K candidate answers back from the git substrate (explore/* branches)
# ---------------------------------------------------------------------------
def read_candidates(repo_path: str):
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
            ans = (d.get("structured") or {}).get("answer", "") or ""
            conf = float(d.get("score", 0.0))
            tok = (d.get("raw") or {}).get("total_tokens", 0)
            cands.append({"answer": ans, "conf": conf, "tokens": tok,
                          "text": d.get("text", "") or ""})
        except Exception:
            continue
    return cands


def majority_vote(cands):
    """Vote over normalized answers; ties broken by summed confidence."""
    if not cands:
        return ""
    norm = {}
    conf = Counter()
    cnt = Counter()
    for c in cands:
        key = str(c["answer"]).strip().lower()
        if not key:
            continue
        norm.setdefault(key, c["answer"])
        cnt[key] += 1
        conf[key] += c["conf"]
    if not cnt:
        return cands[0]["answer"]
    best = max(cnt.items(), key=lambda kv: (kv[1], conf[kv[0]]))[0]
    return norm[best]


def concat_synth(problem, cands, timeout_s=120):
    """One synthesis call: reconcile the K candidate answers into a final answer."""
    if not cands:
        return "", 0
    listing = "\n".join(f"Candidate {i+1} (conf {c['conf']:.2f}): {c['answer']}"
                        for i, c in enumerate(cands))
    prompt = (f"{problem}\n\nSeveral independent attempts produced these candidate "
              f"answers:\n{listing}\n\nReconcile them and give the single best final "
              f"answer in the exact format requested above.")
    from got.schema import NodeTask
    res = _SYNTH.run(NodeTask(prompt=prompt, timeout_s=timeout_s), Path("/tmp"))
    return res.text or "", res.structured.get("answer", ""), (res.raw or {}).get("total_tokens", 0)


# ---------------------------------------------------------------------------
def format_problem(p):
    """Task-format instruction, identical across all arms (fair, no gold leak)."""
    q = p["question"]
    if p.get("is_mcq"):
        return (q + "\n\nReason step by step. Your final answer must be ONLY the single "
                "letter (A, B, C, or D) of the correct choice.")
    return (q + "\n\nReason step by step, then give the final answer "
            "(a number or exact expression).")


def make_engine(k):
    return Engine(root_dir=str(V2 / "runs_bench"), harness="vllm",
                  strategy="tree_search", executor=LocalThreadExecutor(max_workers=max(2, k)))


def solve_tree(problem, k, depth, pid):
    eng = make_engine(k)
    t0 = time.time()
    out = eng.run(problem, config={"k": k, "max_depth": depth}, problem_id=pid, resume=True)
    wall = time.time() - t0
    return out, wall


def _done(csv_path):
    done = set()
    if csv_path.exists():
        for r in csv.DictReader(open(csv_path)):
            done.add((r["arm"], r["problem_id"]))
    return done


def run(bench, n, start, k, depth, tag, arms):
    problems = load_problems(bench, n, start)
    csv_path = RESULTS / f"{tag}_{bench}_long.csv"
    new = not csv_path.exists()
    f = open(csv_path, "a", newline="")
    w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader(); f.flush()
    done = _done(csv_path)
    print(f"[{bench}] {len(problems)} problems, k={k}, arms={arms}, {len(done)} rows done")

    for i, p in enumerate(problems):
        pid_base = f"{bench}_{p['id']}".replace("/", "_")[:80]

        def emit(arm, pred, wall, tokens, n_calls):
            if (arm, p["id"]) in done:
                return
            ok = is_ok(p, pred)
            row = {"bench": bench, "arm": arm, "problem_id": p["id"], "domain": p["domain"],
                   "expected": p["expected"], "predicted": str(pred)[:120], "passed": ok,
                   "k": k, "wall_s": round(wall, 2), "tokens": tokens, "n_calls": n_calls}
            w.writerow(row); f.flush()
            print(f"  [{i+1}/{len(problems)}] {arm:12s} {'PASS' if ok else 'FAIL'} "
                  f"pred={str(pred)[:14]:14s} exp={p['expected']!s:8.8} {wall:5.1f}s")

        prob = format_problem(p)
        # ---- single (k=1) ----
        if "single" in arms and ("single", p["id"]) not in done:
            out1, w1 = solve_tree(prob, 1, 1, f"{pid_base}_k1")
            c1 = read_candidates(out1["repo_path"])
            tok1 = sum(c["tokens"] for c in c1)
            pred1 = predict(p, c1[0]) if c1 else ""
            emit("single", pred1, w1, tok1, 1)

        # ---- one k=K run -> tree + vote + concat (paired, SAME candidates) ----
        need_multi = any(a in arms for a in ("tree", "vote", "concat")) and \
            any((a, p["id"]) not in done for a in ("tree", "vote", "concat"))
        if need_multi:
            outk, wk = solve_tree(prob, k, depth, f"{pid_base}_k{k}")
            cands = read_candidates(outk["repo_path"])
            ktok = sum(c["tokens"] for c in cands)
            preds = [predict(p, c) for c in cands]
            if "tree" in arms:  # winner = highest self-confidence (what the merge selects)
                winner = max(cands, key=lambda c: c["conf"]) if cands else {}
                emit("tree", predict(p, winner) if winner else "", wk, ktok, k * depth)
            if "vote" in arms:
                emit("vote", vote_preds(preds), wk, ktok, k * depth)
            if "concat" in arms:
                t0 = time.time()
                ctext, cans, ctok = concat_synth(prob, cands)
                cpred = predict(p, {"text": ctext, "answer": cans})
                emit("concat", cpred, wk + (time.time() - t0), ktok + ctok, k * depth + 1)
    f.close()
    print(f"[{bench}] done -> {csv_path}")


def _toks(out):
    # sum tokens across nodes from the dag if present; else 0
    try:
        return sum((nd.get("tokens", 0) for nd in out.get("dag", {}).get("nodes", [])))
    except Exception:
        return 0


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--bench", default="gpqa", choices=["gpqa", "math500"])
    ap.add_argument("--n", type=int, default=50)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--depth", type=int, default=1)
    ap.add_argument("--tag", default="rq12")
    ap.add_argument("--arms", default="single,tree,vote,concat")
    args = ap.parse_args()
    run(args.bench, args.n, args.start, args.k, args.depth, args.tag,
        [a.strip() for a in args.arms.split(",") if a.strip()])


if __name__ == "__main__":
    main()
