"""3a. Method-transfer at the boundary. The recurrence sweep showed memory helps only for
near-duplicates (cosine>=0.85). The scientifically decisive question is the *method* band:
if the retrieved example is the SAME TYPE/METHOD but DIFFERENT numbers (so a different
answer), can the model transfer the method, or does it only ever copy a verbatim answer?

Construction with zero generation risk: the memory item is a REAL MATH-train problem (its
gold answer is known) chosen as the test problem's nearest neighbour in the *method band*
cosine in [0.55, 0.90] -- similar method, NOT a duplicate, DIFFERENT answer. So a gain
here can only come from transferring method, not copying the answer.

Arms: none (baseline) | method (inject the band-neighbour worked solution).
We log the actual cosine and bin Δ by it. Paired bootstrap CI vs none.

  python benchmarks/run_math_methodtransfer.py --n 200 --tag math_method_q25
"""
from __future__ import annotations

import argparse
import csv
import json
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
from benchmarks.run_math_recurrence import mem_block  # noqa: E402

FIELDS = ["bench", "arm", "problem_id", "domain", "level", "expected", "predicted",
          "passed", "wall_s", "tokens", "n_calls", "cosine", "mem_answer"]
LO, HI = 0.55, 0.90   # method band: similar method, not a duplicate


def solve(test_q, context):
    prompt = ((f"{context}\n\n---\n\nNow solve THIS problem:\n" if context else "")
              + test_q + SOLVE_TAIL)
    outs, tok = _vllm(prompt, max_tokens=1024)
    return outs[0], tok


def run(n, tag, workers):
    import numpy as np
    from sentence_transformers import SentenceTransformer

    rows = [r for r in load_rows() if r["solution"]]
    seeds = ([r for r in rows if r["level"] in ("4", "5")] or rows)[:n]
    corpus = json.loads((RESULTS / "math_study_corpus.json").read_text())  # disjoint MATH-train
    print(f"[method] embedding {len(corpus)} corpus + {len(seeds)} seeds ...")
    emb = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
    cemb = emb.encode([c["question"] for c in corpus], normalize_embeddings=True,
                      batch_size=128, show_progress_bar=False)
    semb = emb.encode([s["question"] for s in seeds], normalize_embeddings=True,
                      batch_size=128, show_progress_bar=False)
    sims = np.asarray(semb) @ np.asarray(cemb).T  # (n_seed, n_corpus)

    # pick each seed's nearest corpus neighbour within the method band [LO,HI]
    neigh = {}
    for i, s in enumerate(seeds):
        row = sims[i]
        idx = [j for j in row.argsort()[::-1] if LO <= row[j] <= HI][:1]
        if idx:
            j = idx[0]; neigh[s["id"]] = (corpus[j], float(row[j]))
    print(f"[method] {len(neigh)}/{len(seeds)} seeds have a method-band neighbour "
          f"(cosine in [{LO},{HI}])")

    csv_path = RESULTS / f"{tag}_long.csv"
    f = open(csv_path, "w", newline=""); w = csv.DictWriter(f, fieldnames=FIELDS); w.writeheader(); f.flush()

    def one(arm, seed):
        t0 = time.time()
        if arm == "method":
            nb = neigh.get(seed["id"])
            if not nb:
                return None
            m, cos = nb; ctx, mem_ans = mem_block(m), m["expected"]
        else:
            ctx, cos, mem_ans = "", 0.0, ""
        txt, tok = solve(seed["question"], ctx)
        pred = math_extract(txt) or txt.strip()[:60]
        ok = math_ok(txt, seed["expected"])[0]
        return {"bench": "math_method", "arm": arm, "problem_id": seed["id"], "domain": seed["subject"],
                "level": seed["level"], "expected": seed["expected"], "predicted": str(pred)[:80],
                "passed": ok, "wall_s": round(time.time() - t0, 1), "tokens": tok, "n_calls": 1,
                "cosine": round(cos, 3), "mem_answer": str(mem_ans)[:40]}

    # only evaluate seeds that HAVE a band neighbour, so none/method are paired on the same set
    use = [s for s in seeds if s["id"] in neigh]
    jobs = [(a, s) for a in ("none", "method") for s in use]
    print(f"[method] solving {len(jobs)} ({len(use)} paired seeds x 2 arms)")
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(one, a, s): (a, s["id"]) for a, s in jobs}
        for fut in as_completed(futs):
            row = fut.result()
            if row is None:
                continue
            done += 1; w.writerow(row); f.flush()
            if done % 50 == 0:
                print(f"  {done}/{len(jobs)} last={row['arm']} cos={row['cosine']} pass={row['passed']}")
    f.close(); print(f"[method] done -> {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--tag", default="math_method_q25")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    run(args.n, args.tag, args.workers)


if __name__ == "__main__":
    main()
