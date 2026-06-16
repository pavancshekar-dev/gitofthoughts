"""Fast architecture-iteration harness on a FIXED 20-problem GPQA set.

Plug in named solver fns (problem -> letter); evaluate all on the SAME problems with
paired deltas vs `single`. Direct vLLM calls (vLLM `n` param for cheap self-consistency),
problems run concurrently for speed. No gold ever in the prompt; scored post-hoc.

  python benchmarks/iterate_gpqa.py --n 20 --solvers single,sc8,argue,revise
"""
from __future__ import annotations

import argparse
import json
import os
import re
import sys
import time
import urllib.request
from collections import Counter
from concurrent.futures import ThreadPoolExecutor, as_completed

V2 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
for p in (V2, "/workspace/retreval_git", os.path.join(V2, "benchmarks")):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("HF_HUB_CACHE", "/home/node/.cache/huggingface/hub")
os.environ.setdefault("HF_DATASETS_CACHE", "/workspace/.cache/hf_datasets")
os.environ.setdefault("HF_HUB_DISABLE_XET", "1")

from src.utils.mcq_utils import extract_mc_letter  # noqa: E402

BASE = os.environ.get("VLLM_BASE_URL", "http://localhost:8000/v1").rstrip("/")
MODEL = os.environ.get("VLLM_MODEL", "Qwen/Qwen3.5-9B")
_TOK = {"prompt": 0, "completion": 0}


def chat(prompt, n=1, max_tokens=600, temperature=0.3):
    payload = {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
               "temperature": temperature, "max_tokens": max_tokens, "n": n,
               "chat_template_kwargs": {"enable_thinking": False}}
    req = urllib.request.Request(f"{BASE}/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=240) as r:
        b = json.loads(r.read().decode())
    u = b.get("usage", {}) or {}
    _TOK["prompt"] += u.get("prompt_tokens", 0); _TOK["completion"] += u.get("completion_tokens", 0)
    return [c["message"]["content"] or "" for c in b["choices"]]


def letter(text):
    return extract_mc_letter(text) or _json_letter(text) or ""


def _json_letter(text):
    m = re.findall(r'"?answer"?\s*[:=]\s*"?\(?([A-Da-d])\)?', text or "")
    return m[-1].upper() if m else ""


def _force(question, reasoning):
    """Recover a letter from cut-off/unparseable reasoning via one short call."""
    if not (reasoning or "").strip():
        return ""
    out = chat(f"{question}\n\nA solution attempt said:\n{reasoning[-1500:]}\n\n"
               f"Based on this, what is the final answer? Reply with ONLY one letter: A, B, C, or D.",
               max_tokens=8, temperature=0.0)[0]
    return extract_mc_letter(out) or (out.strip()[:1].upper() if out.strip()[:1].upper() in "ABCD" else "")


def decide(text, question):
    return letter(text) or _force(question, text)


def vote(letters):
    nz = [x for x in letters if x]
    return Counter(nz).most_common(1)[0][0] if nz else ""


# ---------------------------------------------------------------------------
# solvers: problem dict -> letter
# ---------------------------------------------------------------------------
INSTR = ("\n\nReason step by step, then end with exactly: 'Answer: X' "
         "(X is one of A, B, C, D).")


def s_single(p):
    return decide(chat(p["question"] + INSTR, max_tokens=1200)[0], p["question"])


def _sc(p, n):
    outs = chat(p["question"] + INSTR, n=n, max_tokens=1200, temperature=0.8)
    return vote([decide(o, p["question"]) for o in outs])


def s_sc4(p):
    return _sc(p, 4)


def s_sc8(p):
    return _sc(p, 8)


def s_single0(p):  # true greedy
    return decide(chat(p["question"] + INSTR, max_tokens=1200, temperature=0.0)[0], p["question"])


def s_sc6_lt(p):   # low-temp self-consistency (does the SC harm vanish?)
    outs = chat(p["question"] + INSTR, n=6, max_tokens=1200, temperature=0.4)
    return vote([decide(o, p["question"]) for o in outs])


def s_verify6_lt(p):  # low-temp best-of-N, verifier extracts (not majority)
    outs = chat(p["question"] + INSTR, n=6, max_tokens=1200, temperature=0.4)
    cand = [(decide(o, p["question"]), o) for o in outs]
    distinct = {}
    for lt, o in cand:
        if lt and lt not in distinct:
            distinct[lt] = o
    if len(distinct) <= 1:
        return vote([c[0] for c in cand])
    blocks = "\n\n".join(f"Reasoning concluding {lt}:\n{o[:600]}" for lt, o in distinct.items())
    v = chat(f"{p['question']}\n\nIndependent attempts disagree:\n{blocks}\n\n"
             f"Judge which reasoning is soundest and give the correct option. End with 'Answer: X'.",
             max_tokens=900)[0]
    return decide(v, p["question"]) or vote([c[0] for c in cand])


def s_argue(p):
    """MCQ-argue-each-option: argue for each of A/B/C/D, then adjudicate (retreval trick)."""
    q = p["question"]
    args = {}
    for opt in "ABCD":
        a = chat(f"{q}\n\nGive the strongest scientific case that option {opt} is the correct "
                 f"answer, then note any flaw in that case. Be concise.", max_tokens=400)[0]
        args[opt] = a[:600]
    summary = "\n\n".join(f"Case for {o}:\n{args[o]}" for o in "ABCD")
    verdict = chat(f"{q}\n\nHere are arguments for each option:\n{summary}\n\n"
                   f"Weigh them and decide the single correct option. End with 'Answer: X'.",
                   max_tokens=900)[0]
    return decide(verdict, q)


def s_revise(p):
    """Single-revision-step (token-efficient win): answer, then self-check once."""
    first = chat(p["question"] + INSTR, max_tokens=1200)[0]
    rev = chat(f"{p['question']}\n\nA first attempt concluded:\n{first[:1200]}\n\n"
               f"Critically check it for reasoning or unit errors, then give the final "
               f"answer. End with 'Answer: X'.", max_tokens=900)[0]
    return decide(rev, p["question"]) or decide(first, p["question"])


def s_verify_sc(p):
    """Self-consistency candidates, then an LLM verifier adjudicates (not majority)."""
    outs = chat(p["question"] + INSTR, n=5, max_tokens=1200, temperature=0.8)
    cand = [(decide(o, p["question"]), o) for o in outs]
    distinct = {}
    for lt, o in cand:
        if lt and lt not in distinct:
            distinct[lt] = o
    if len(distinct) <= 1:
        return vote([c[0] for c in cand])
    blocks = "\n\n".join(f"Candidate answer {lt} reasons:\n{o[:500]}" for lt, o in distinct.items())
    v = chat(f"{p['question']}\n\nIndependent attempts disagree:\n{blocks}\n\n"
             f"Decide which is correct. End with 'Answer: X'.", max_tokens=500)[0]
    return letter(v) or vote([c[0] for c in cand])


SOLVERS = {"single": s_single, "sc4": s_sc4, "sc8": s_sc8, "argue": s_argue,
           "revise": s_revise, "verify_sc": s_verify_sc,
           "single0": s_single0, "sc6_lt": s_sc6_lt, "verify6_lt": s_verify6_lt}


def load20(n):
    from benchmarks.bench_common import load_problems
    return load_problems("gpqa", n)


def eval_solver(name, fn, problems, workers=6):
    preds = {}
    t0 = time.time()
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(fn, p): p["id"] for p in problems}
        for f in as_completed(futs):
            pid = futs[f]
            try:
                preds[pid] = f.result()
            except Exception as e:
                preds[pid] = ""
    correct = {p["id"]: (preds.get(p["id"], "").upper() == p["expected"].upper()) for p in problems}
    acc = 100 * sum(correct.values()) / len(problems)
    return acc, correct, round(time.time() - t0, 1)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=20)
    ap.add_argument("--solvers", default="single,sc8,argue,revise")
    ap.add_argument("--workers", type=int, default=6)
    args = ap.parse_args()
    problems = load20(args.n)
    print(f"[iterate] {len(problems)} GPQA problems; solvers={args.solvers}")
    names = [s.strip() for s in args.solvers.split(",") if s.strip()]
    base_correct = None
    results = {}
    for nm in names:
        _TOK["prompt"] = _TOK["completion"] = 0
        acc, correct, wall = eval_solver(nm, SOLVERS[nm], problems, args.workers)
        results[nm] = (acc, correct)
        delta = ""
        if nm == "single":
            base_correct = correct
        elif base_correct:
            both = [i for i in correct if i in base_correct]
            gain = sum(1 for i in both if correct[i] and not base_correct[i])
            loss = sum(1 for i in both if base_correct[i] and not correct[i])
            delta = f"  Δ vs single: net {gain-loss:+d}/{len(both)} (fixed {gain}, broke {loss})"
        print(f"  {nm:10s} acc={acc:5.1f}%  {wall:5.1f}s  ctok={_TOK['completion']}{delta}")


if __name__ == "__main__":
    main()
