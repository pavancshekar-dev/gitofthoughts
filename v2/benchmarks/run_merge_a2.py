"""Experiment A2 — accuracy phase of mergeable multi-agent memory.

Pre-registered in preregistrations/expA_merge_memory.md (commit b2de6811a).

Arms: none | agent1 | agent2 | merged | concat. Every memory arm uses the SAME
retrieval path (MiniLM cosine, top-3, as in run_math_methodtransfer) over a lesson
store directory (memory/*.md files in the GitMemory layout) — only memory
CONSTRUCTION differs between arms. Same prompts + sympy-hardened scorer for all.

Test set: n>=200 held-out MATH problems (level 4-5) spanning S1 (Algebra + Number
Theory) and S2 (Geometry + Precalculus) domains, leakage-audited against the lesson
stores by question-text hash.

  python benchmarks/run_merge_a2.py --arms none --n 200 --tag expA_a2
  python benchmarks/run_merge_a2.py --arms agent1,agent2,merged,concat \
      --stores runs_memg/expA_a1/real_<ts> --n 200 --tag expA_a2
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import re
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

S1 = {"Algebra", "Number Theory"}
S2 = {"Geometry", "Precalculus"}
FIELDS = ["bench", "arm", "problem_id", "domain", "level", "expected", "predicted",
          "passed", "wall_s", "tokens", "n_calls", "n_lessons_store", "top_cos"]

STORE_SUBDIR = {"agent1": "agent1/memory", "agent2": "agent2/memory",
                "merged": "orchestrator_disjoint/memory", "concat": "concat_merged"}


def read_store(root: Path, arm: str) -> list[str]:
    d = root / STORE_SUBDIR[arm]
    lessons = []
    for f in sorted(d.glob("*.md")):
        body = f.read_text(encoding="utf-8")
        text = " ".join(l.strip() for l in body.splitlines()
                        if l.strip() and not l.startswith(("#", "---", "ProblemId:",
                                                           "Category:", "CreatedAt:")))
        if text:
            lessons.append(text[:400])
    return lessons


def leakage_audit(lessons: list[str], seeds: list[dict]) -> int:
    """Question text (normalized) must never appear inside a lesson."""
    norm = lambda s: re.sub(r"\s+", " ", s.lower())[:120]
    hits = 0
    blobs = norm(" ".join(lessons))
    for s in seeds:
        if norm(s["question"])[:80] in blobs:
            hits += 1
    return hits


def run(arms: list[str], stores: Path | None, n: int, tag: str, workers: int):
    import numpy as np
    from sentence_transformers import SentenceTransformer

    rows = [r for r in load_rows() if r["level"] in ("4", "5")
            and r["subject"] in (S1 | S2)]
    seeds = rows[:n]
    by_group = {"S1": sum(r["subject"] in S1 for r in seeds),
                "S2": sum(r["subject"] in S2 for r in seeds)}
    print(f"[a2] model={MODEL} test n={len(seeds)} (S1={by_group['S1']} S2={by_group['S2']})")

    emb = SentenceTransformer("all-MiniLM-L6-v2", device="cpu")
    semb = np.asarray(emb.encode([s["question"] for s in seeds],
                                 normalize_embeddings=True, batch_size=128))

    store_data = {}
    for arm in arms:
        if arm == "none":
            continue
        lessons = read_store(stores, arm)
        if not lessons:
            raise RuntimeError(f"arm {arm}: empty store under {stores}/{STORE_SUBDIR[arm]}")
        leaks = leakage_audit(lessons, seeds)
        if leaks:
            raise RuntimeError(f"arm {arm}: LEAKAGE — {leaks} test questions found in lessons")
        lemb = np.asarray(emb.encode(lessons, normalize_embeddings=True, batch_size=128))
        store_data[arm] = (lessons, lemb)
        print(f"[a2] arm={arm}: {len(lessons)} lessons, leakage=0")

    csv_path = RESULTS / f"{tag}_long.csv"
    new = not csv_path.exists()
    f = open(csv_path, "a", newline="")
    w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader()

    def one(arm: str, idx: int, seed: dict):
        t0 = time.time()
        ctx, top_cos, n_store = "", 0.0, 0
        if arm != "none":
            lessons, lemb = store_data[arm]
            n_store = len(lessons)
            sims = semb[idx] @ lemb.T
            top = sims.argsort()[::-1][:3]
            top_cos = float(sims[top[0]])
            ctx = ("Relevant prior lessons:\n"
                   + "\n".join(f"- {lessons[j]}" for j in top))
        prompt = (f"{ctx}\n\n---\n\n" if ctx else "") + seed["question"] + SOLVE_TAIL
        txt, tok = _vllm(prompt, max_tokens=1024)
        txt = txt[0]
        pred = math_extract(txt) or txt.strip()[:60]
        ok = math_ok(txt, seed["expected"])[0]
        return {"bench": "expA_a2", "arm": arm, "problem_id": seed["id"],
                "domain": seed["subject"], "level": seed["level"],
                "expected": seed["expected"], "predicted": str(pred)[:80],
                "passed": ok, "wall_s": round(time.time() - t0, 1), "tokens": tok,
                "n_calls": 1, "n_lessons_store": n_store, "top_cos": round(top_cos, 3)}

    jobs = [(a, i, s) for a in arms for i, s in enumerate(seeds)]
    print(f"[a2] solving {len(jobs)} ({len(seeds)} seeds x {len(arms)} arms)")
    done = 0
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futs = {ex.submit(one, a, i, s): a for a, i, s in jobs}
        for fut in as_completed(futs):
            row = fut.result()
            done += 1
            w.writerow(row)
            f.flush()
            if done % 50 == 0:
                print(f"  {done}/{len(jobs)} last={row['arm']} pass={row['passed']}")
    f.close()
    print(f"[a2] done -> {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--arms", default="none")
    ap.add_argument("--stores", default=None,
                    help="A1 real-run workdir (contains agent1/, agent2/, "
                         "orchestrator_disjoint/, concat_merged/)")
    ap.add_argument("--n", type=int, default=200)
    ap.add_argument("--tag", default="expA_a2")
    ap.add_argument("--workers", type=int, default=8)
    args = ap.parse_args()
    arms = [a.strip() for a in args.arms.split(",") if a.strip()]
    stores = Path(args.stores).resolve() if args.stores else None
    if any(a != "none" for a in arms) and stores is None:
        ap.error("memory arms require --stores")
    run(arms, stores, args.n, args.tag, args.workers)


if __name__ == "__main__":
    main()
