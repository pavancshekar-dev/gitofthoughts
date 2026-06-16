"""Phase D — ONLINE accumulating git-memory on MATH-500. The agent solves the 500 test
problems sequentially; each problem retrieves from the git memory of its OWN previously
solved problems (self-generated worked solution + the model's predicted answer — no gold),
then appends its own solution. Tests "does the agent get better as its git memory grows?"

Honest: self-generated memory (the model's own outputs, which may be wrong); subject/level
are metadata (not answers). Compare the learning curve vs the `none` arm (same problems).

  python benchmarks/run_math_online.py --n-test 500 --tag math_online_q25 --k 3
"""
from __future__ import annotations

import argparse
import csv
import sys
import time
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
for p in (str(V2), "/workspace/retreval_git", str(V2 / "benchmarks")):
    if p not in sys.path:
        sys.path.insert(0, p)

from got.memory import make_memory                                # noqa: E402
from benchmarks.bench_common import math_extract                  # noqa: E402
from benchmarks.run_math_memory import (                          # noqa: E402
    load_rows, _vllm, solve_prompt, predict_text, relevance, RESULTS, MODEL)

FIELDS = ["bench", "arm", "problem_id", "domain", "level", "expected", "predicted",
          "passed", "k", "wall_s", "tokens", "n_calls", "ret_subj_match", "ret_lvl_match",
          "episode_idx"]


def run(n_test, tag, kret):
    test = load_rows()[:n_test]
    store = V2 / "runs_memg" / f"store_{tag}_gitonline"
    import shutil; shutil.rmtree(store, ignore_errors=True)
    mem = make_memory("git", store, readonly=False)

    csv_path = RESULTS / f"{tag}_long.csv"
    f = open(csv_path, "w", newline=""); w = csv.DictWriter(f, fieldnames=FIELDS)
    w.writeheader(); f.flush()
    print(f"[online] model={MODEL} n={len(test)} k={kret} (sequential, git memory grows)")

    for idx, p in enumerate(test):
        t0 = time.time()
        ctx = ""
        if idx > 0:
            try:
                ctx = mem._b.get_relevant(p["question"], max_entries=kret) or ""
            except Exception:
                ctx = ""
        sm, lm = relevance(ctx, p) if ctx else (0, 0)
        outs, tok = _vllm(solve_prompt(p, ctx), max_tokens=1024)
        text = outs[0]; pred, ok = predict_text(p, text)
        # append THIS problem's self-generated solution (model's own answer, no gold)
        tag_meta = f"[SUBJECT={p['subject']} LEVEL={p['level']}]"
        mem.add(f"{tag_meta} Problem: {p['question'][:500]}\nWorked solution: {text[:800]}\n"
                f"Answer: {pred}", "success", p["id"], p["subject"])
        if (idx + 1) % 50 == 0:
            mem.save()
        w.writerow({"bench": "math500", "arm": "git_online", "problem_id": p["id"],
                    "domain": p["subject"], "level": p["level"], "expected": p["expected"],
                    "predicted": str(pred)[:80], "passed": ok, "k": kret,
                    "wall_s": round(time.time() - t0, 1), "tokens": tok, "n_calls": 1,
                    "ret_subj_match": sm, "ret_lvl_match": lm, "episode_idx": idx})
        f.flush()
        if (idx + 1) % 50 == 0:
            print(f"  [{idx+1}/{len(test)}] pass={ok} ret_subj={sm}")
    mem.save(); f.close()
    print(f"[online] done -> {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n-test", type=int, default=500)
    ap.add_argument("--tag", default="math_online_q25")
    ap.add_argument("--k", type=int, default=3)
    args = ap.parse_args()
    run(args.n_test, args.tag, args.k)


if __name__ == "__main__":
    main()
