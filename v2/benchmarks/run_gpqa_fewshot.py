"""Strongest test of "retrieval memory should help": store the FULL worked solution
(correct answer + reasoning) for each DISJOINT study problem, retrieve the top-k most
similar ones at test time, and inject them as worked examples (retrieval-augmented
few-shot). Contrast: none (zero-shot) vs markdown/vector/git retrieval.

Not leakage: study and test problems are disjoint (stratified split), so showing study
answers is fair — the test gold never appears in any prompt. Scored post-hoc with the
shared got_bench extractor. Direct single vLLM call per solve (isolates the retrieval
effect; no engine/GOT_RESULT confound).

  python benchmarks/run_gpqa_fewshot.py --study 50 --test 100 \
     --backends none,markdown,vector,git --tag mem_gpqa_fs_q25 --k 3
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.request
from concurrent.futures import ThreadPoolExecutor, as_completed
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
for p in (str(V2), "/workspace/retreval_git", str(V2 / "benchmarks")):
    if p not in sys.path:
        sys.path.insert(0, p)
os.environ.setdefault("VLLM_BASE_URL", "http://localhost:8000/v1")
os.environ.setdefault("VLLM_MODEL", "Qwen/Qwen2.5-7B-Instruct")

from got.memory import make_memory                               # noqa: E402
from benchmarks.bench_common import load_problems                # noqa: E402
from benchmarks.got_bench import predict, is_ok, format_problem  # noqa: E402

RESULTS = V2 / "results"; RESULTS.mkdir(exist_ok=True)
FIELDS = ["bench", "arm", "problem_id", "domain", "expected", "predicted",
          "passed", "k", "wall_s", "tokens", "n_calls"]
BASE = os.environ["VLLM_BASE_URL"].rstrip("/"); MODEL = os.environ["VLLM_MODEL"]


def _vllm(prompt, max_tokens=1024, temperature=0.3):
    payload = {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
               "temperature": temperature, "max_tokens": max_tokens}
    if "qwen3" in MODEL.lower():
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    req = urllib.request.Request(f"{BASE}/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=180) as r:
        b = json.loads(r.read().decode())
    return (b["choices"][0]["message"]["content"] or ""), b.get("usage", {}) or {}


def stratified_split(problems, k, m):
    from collections import defaultdict
    byd = defaultdict(list)
    for p in problems:
        byd[p["domain"]].append(p)
    study, test = [], []
    for _dom, ps in byd.items():
        for i, p in enumerate(ps):
            (study if i % 2 == 0 else test).append(p)
    return study[:k], test[:m]


def worked_solution(p):
    """Generate a CORRECT worked solution conditioned on the gold answer (study only)."""
    gold = p["expected"]
    prompt = (f"{p['question']}\n\nThe correct answer is {gold}. In 3-5 sentences, explain the "
              f"key reasoning/method that leads to option {gold}. End with exactly 'Answer: {gold}'.")
    try:
        txt, _ = _vllm(prompt, max_tokens=400)
    except Exception:
        txt = f"Answer: {gold}"
    body = txt.strip()
    if f"Answer: {gold}" not in body:
        body += f"\nAnswer: {gold}"
    return (f"Worked example — a previously solved similar question:\n{p['question'][:700]}\n"
            f"Solution: {body[:700]}")


def solve(p, context):
    examples = (f"Here are worked solutions to SIMILAR (different) problems — learn the method, "
                f"do NOT copy their letters:\n\n{context}\n\n---\n\n") if context else ""
    prompt = (examples + p["question"] + "\n\nThink step by step: work through the key reasoning "
              "in a few sentences, then on the FINAL line write exactly 'Answer: X' where X is one "
              "of A, B, C, or D.")
    txt, usage = _vllm(prompt, max_tokens=1024)
    return txt, usage.get("total_tokens", 0)


def _done(csv_path):
    s = set()
    if csv_path.exists():
        for r in csv.DictReader(open(csv_path)):
            s.add((r["arm"], r["problem_id"]))
    return s


def run(K, M, backends, tag, kret):
    pool = load_problems("gpqa", (K + M) * 2 + 40)
    study, test = stratified_split(pool, K, M)
    (RESULTS / f"{tag}_split.json").write_text(json.dumps(
        {"study": [p["id"] for p in study], "test": [p["id"] for p in test]}, indent=2))
    print(f"[fewshot] model={MODEL} study={len(study)} test={len(test)} k={kret} (disjoint)")

    # ---- STUDY: build full worked solutions (answer included; study != test) ----
    sol_path = RESULTS / f"{tag}_solutions.jsonl"
    done_study = {json.loads(l)["id"] for l in open(sol_path)} if sol_path.exists() else set()
    sf = open(sol_path, "a")
    for i, p in enumerate(study):
        if p["id"] in done_study:
            continue
        sol = worked_solution(p)
        sf.write(json.dumps({"id": p["id"], "domain": p["domain"], "solution": sol}) + "\n"); sf.flush()
        if (i + 1) % 10 == 0:
            print(f"  study {i+1}/{len(study)}")
    sf.close()
    solutions = [json.loads(l) for l in open(sol_path)]
    print(f"[fewshot] stored {len(solutions)} worked solutions")

    csv_path = RESULTS / f"{tag}_gpqa_long.csv"
    new = not csv_path.exists()
    f = open(csv_path, "a", newline=""); w = csv.DictWriter(f, fieldnames=FIELDS)
    if new:
        w.writeheader(); f.flush()
    done = _done(csv_path)
    for backend in backends:
        store = V2 / "runs_memg" / f"store_{tag}_{backend}"
        if backend != "none":
            import shutil; shutil.rmtree(store, ignore_errors=True)
        mem = make_memory(backend, store, readonly=False)
        for S in solutions:
            mem.add(S["solution"], "success", S["id"], S.get("domain", "general"))
        mem.save()
        ro = make_memory(backend, store, readonly=True)
        todo = [p for p in test if (backend, p["id"]) not in done]
        print(f"  arm={backend}: {len(todo)} to solve")

        def _one(p):
            t0 = time.time()
            ctx = ro.get_relevant(p["question"], max_entries=kret) if backend != "none" else ""
            txt, tok = solve(p, ctx)
            pred = predict(p, {"text": txt, "answer": ""}); ok = is_ok(p, pred)
            return {"bench": "gpqa", "arm": backend, "problem_id": p["id"], "domain": p["domain"],
                    "expected": p["expected"], "predicted": str(pred)[:80], "passed": ok,
                    "k": kret, "wall_s": round(time.time() - t0, 1), "tokens": tok, "n_calls": 1}

        n_done = 0
        with ThreadPoolExecutor(max_workers=8) as ex:
            futs = {ex.submit(_one, p): p for p in todo}
            for fut in as_completed(futs):
                row = fut.result(); n_done += 1
                w.writerow(row); f.flush()
                print(f"  [{backend} {n_done}/{len(todo)}] {'PASS' if row['passed'] else 'FAIL'} "
                      f"{row['problem_id']} {row['wall_s']}s pred={row['predicted']}")
    f.close()
    print(f"[fewshot] done -> {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--study", type=int, default=50)
    ap.add_argument("--test", type=int, default=100)
    ap.add_argument("--backends", default="none,markdown,vector,git")
    ap.add_argument("--tag", default="mem_gpqa_fs_q25")
    ap.add_argument("--k", type=int, default=3)
    args = ap.parse_args()
    run(args.study, args.test, [b.strip() for b in args.backends.split(",") if b.strip()],
        args.tag, args.k)


if __name__ == "__main__":
    main()
