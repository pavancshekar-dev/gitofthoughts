"""Recurrence benchmark: does memory help as a function of test<->memory SIMILARITY?

Our prior nulls were all in the "disjoint problems" regime. Real systems that benefit from
memory (support tickets, recurring bugs) have *near-duplicate* past cases. Here we vary the
similarity between the test problem and the single worked example placed in memory, and
measure the accuracy gain vs no-memory at each tier. This locates the threshold (if any)
above which retrieval significantly helps, and explains the null (benchmarks live at the
low-similarity end).

Conditions (each = solve the SAME test problem; only the injected memory item changes):
  none         : no memory (baseline)
  identical    : memory = the test problem itself + its gold worked solution (cosine~1.0,
                 verbatim recurrence -- the memory literally contains the answer; this is the
                 ceiling / "does the model use retrieved memory at all?")
  paraphrase   : memory = original problem + solution; test = reworded same problem (same
                 numbers/answer)  [optional, --paraphrase]
  same_subject : memory = a DIFFERENT same-subject problem + solution (cosine~mid)
  unrelated    : memory = a different-subject problem + solution (cosine~low)

We log cosine(testQ, memoryQ) per row (MiniLM) so accuracy-gain can be plotted against
actual similarity. Scored with the sympy-hardened checker; paired bootstrap CI vs none.

  python benchmarks/run_math_recurrence.py --n 200 --tag math_recur_q25
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
for p in (str(V2), "/workspace/retreval_git", str(V2 / "benchmarks")):
    if p not in sys.path:
        sys.path.insert(0, p)

from benchmarks.run_math_memory import (load_rows, _vllm, math_ok, math_extract,  # noqa: E402
                                         SOLVE_TAIL, RESULTS, MODEL)

FIELDS = ["bench", "arm", "problem_id", "domain", "level", "expected", "predicted",
          "passed", "wall_s", "tokens", "n_calls", "cosine"]
_EMB = None


def cosine(a, b):
    global _EMB
    if _EMB is None:
        from sentence_transformers import SentenceTransformer
        _EMB = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
    va, vb = _EMB.encode([a, b], normalize_embeddings=True)
    return float((va * vb).sum())


def mem_block(rec):
    sol = (rec["solution"] or f"Answer: {rec['expected']}")[:900]
    return (f"Worked example of a previously solved problem:\nProblem: {rec['question'][:500]}\n"
            f"Solution: {sol}\nAnswer: {rec['expected']}")


def paraphrase(rec):
    try:
        outs, _ = _vllm(f"Reword ONLY the prose of this math problem. Keep every number, "
                        f"symbol, and the mathematical content identical (same answer). Output "
                        f"only the reworded problem:\n\n{rec['question']}", max_tokens=400)
        t = outs[0].strip()
        return t if len(t) > 20 else rec["question"]
    except Exception:
        return rec["question"]


def solve(test_q, context):
    prompt = ((f"{context}\n\n---\n\nNow solve THIS problem:\n" if context else "")
              + test_q + SOLVE_TAIL)
    outs, tok = _vllm(prompt, max_tokens=1024)
    return outs[0], tok


def run(n, tag, do_para, workers):
    rows = [r for r in load_rows() if r["solution"]]
    # bias seeds toward hard problems (Level 4-5) so `none` has headroom for memory to help;
    # fall back to all if not enough hard ones.
    hard = [r for r in rows if r["level"] in ("4", "5")]
    seeds = (hard if len(hard) >= n else rows)[:n]
    by_subj = {}
    for r in rows:
        by_subj.setdefault(r["subject"], []).append(r)

    def other_same_subject(seed):
        for r in by_subj.get(seed["subject"], []):
            if r["id"] != seed["id"]:
                return r
        return seed
    def other_subject(seed):
        for r in rows:
            if r["subject"] != seed["subject"]:
                return r
        return seed

    conditions = ["none", "identical", "same_subject", "unrelated"] + (["paraphrase"] if do_para else [])
    csv_path = RESULTS / f"{tag}_long.csv"
    f = open(csv_path, "w", newline=""); w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); f.flush()
    print(f"[recur] model={MODEL} seeds={len(seeds)} conditions={conditions}")

    def one(cond, seed):
        t0 = time.time(); ncall = 1
        if cond == "none":
            ctx, memq = "", ""
        elif cond == "identical":
            ctx, memq = mem_block(seed), seed["question"]
        elif cond == "same_subject":
            m = other_same_subject(seed); ctx, memq = mem_block(m), m["question"]
        elif cond == "unrelated":
            m = other_subject(seed); ctx, memq = mem_block(m), m["question"]
        elif cond == "paraphrase":
            ctx, memq = mem_block(seed), seed["question"]  # memory=orig; test=paraphrase below
        test_q = seed["question"]
        if cond == "paraphrase":
            test_q = paraphrase(seed); ncall += 1
        txt, tok = solve(test_q, ctx)
        pred = math_extract(txt) or txt.strip()[:60]
        ok = math_ok(txt, seed["expected"])[0]
        cos = cosine(test_q, memq) if memq else 0.0
        return {"bench": "math_recur", "arm": cond, "problem_id": seed["id"], "domain": seed["subject"],
                "level": seed["level"], "expected": seed["expected"], "predicted": str(pred)[:80],
                "passed": ok, "wall_s": round(time.time() - t0, 1), "tokens": tok, "n_calls": ncall,
                "cosine": round(cos, 3)}

    jobs = [(c, s) for c in conditions for s in seeds]
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(one, c, s): (c, s["id"]) for c, s in jobs}
        for fut in as_completed(futs):
            row = fut.result(); done += 1; w.writerow(row); f.flush()
            if done % 50 == 0:
                print(f"  {done}/{len(jobs)} last={row['arm']} cos={row['cosine']} pass={row['passed']}")
    f.close(); print(f"[recur] done -> {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--tag", default="math_recur_q25")
    ap.add_argument("--paraphrase", action="store_true")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    run(args.n, args.tag, args.paraphrase, args.workers)


if __name__ == "__main__":
    main()
