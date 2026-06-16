"""GPQA-Diamond cross-PROBLEM memory transfer, across backends {none,markdown,vector,git}.

Controlled STUDY -> INGEST -> TEST (mirrors retreval_git/run_experiment.py), but solving
routes through the got Engine (tree_search k=1 + injected memory_context) so it tests the
SAME agent we evaluate everywhere. Memory is READ-ONLY at test time (every test problem sees
the same frozen study memory) so we isolate retrieval from test-time accumulation.

Honest: no gold in any prompt; lessons distilled answer-free; scored post-hoc with the shared
got_bench extractor. Emits a got_analyze-compatible CSV.

  python benchmarks/run_gpqa_memory.py --study 30 --test 30 \
     --backends none,markdown,vector,git --tag mem_gpqa
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import urllib.request
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
for p in (str(V2), "/workspace/retreval_git", str(V2 / "benchmarks")):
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
from got.memory import make_memory                  # noqa: E402
from benchmarks.bench_common import load_problems                    # noqa: E402
from benchmarks.got_bench import predict, is_ok, format_problem      # noqa: E402


def stratified_split(problems, k, m):
    """Domain-stratified, disjoint study/test split (both share domains)."""
    from collections import defaultdict
    byd = defaultdict(list)
    for p in problems:
        byd[p["domain"]].append(p)
    study, test = [], []
    for _dom, ps in byd.items():
        for i, p in enumerate(ps):
            (study if i % 2 == 0 else test).append(p)
    return study[:k], test[:m]

RESULTS = V2 / "results"; RESULTS.mkdir(exist_ok=True)
FIELDS = ["bench", "arm", "problem_id", "domain", "expected", "predicted",
          "passed", "k", "wall_s", "tokens", "n_calls"]
BASE = os.environ["VLLM_BASE_URL"].rstrip("/"); MODEL = os.environ["VLLM_MODEL"]


def _vllm(prompt, max_tokens=120):
    payload = {"model": MODEL, "messages": [{"role": "user", "content": prompt}],
               "temperature": 0.3, "max_tokens": max_tokens}
    if "qwen3" in MODEL.lower():  # enable_thinking is a Qwen3-only template var
        payload["chat_template_kwargs"] = {"enable_thinking": False}
    req = urllib.request.Request(f"{BASE}/chat/completions", data=json.dumps(payload).encode(),
                                 headers={"Content-Type": "application/json"}, method="POST")
    with urllib.request.urlopen(req, timeout=120) as r:
        return json.loads(r.read().decode())["choices"][0]["message"]["content"] or ""


def distill(problem, raw, passed):
    import re
    out = "correct" if passed else "incorrect"
    p = (f"A solver attempted this graduate science question (it was {out}):\n{problem[:1200]}\n\n"
         f"Its reasoning:\n{raw[:1000]}\n\nWrite ONE generalizable, transferable lesson (a method "
         f"or pitfall) for SIMILAR questions. Do NOT reveal or name the answer/option. One sentence, "
         f"start 'INSIGHT:' if correct else 'PITFALL:'.")
    try:
        t = _vllm(p, 80)
        return re.sub(r"^(INSIGHT|PITFALL)\s*:\s*", "", t.strip()).split("\n")[0][:300]
    except Exception:
        return ""


def make_engine(root_dir):
    return Engine(root_dir=root_dir, harness="vllm", strategy="tree_search",
                  executor=LocalThreadExecutor(max_workers=2))


def solve(problem_text, pid, root_dir, memory_context=None):
    eng = make_engine(root_dir)
    cfg = {"k": 1, "max_depth": 1}
    if memory_context:
        cfg["memory_context"] = memory_context
    # resume only WITHIN this run's namespaced root_dir (no cross-tag cache bleed)
    out = eng.run(problem_text, config=cfg, problem_id=pid, resume=True)
    # read the single explore branch's full text for robust extraction
    import subprocess
    txt = out.get("best_answer", "")
    try:
        repo = out["repo_path"]
        blob = subprocess.run(["git", "-C", repo, "show", "explore/d0n0:node/output.json"],
                              capture_output=True, text=True).stdout
        d = json.loads(blob); txt = d.get("text", txt) or txt
        tok = (d.get("raw") or {}).get("total_tokens", 0)
    except Exception:
        tok = 0
    return out.get("best_answer", ""), txt, tok


def _done(csv_path):
    s = set()
    if csv_path.exists():
        for r in csv.DictReader(open(csv_path)):
            s.add((r["arm"], r["problem_id"]))
    return s


def run(K, M, backends, tag):
    rootdir = str(V2 / "runs_memg" / tag)   # per-tag namespace => no cross-run cache reuse
    pool = load_problems("gpqa", n=(K + M) * 2 + 40)
    study, test = stratified_split(pool, K, M)
    (RESULTS / f"{tag}_split.json").write_text(json.dumps(
        {"study": [p["id"] for p in study], "test": [p["id"] for p in test]}, indent=2))
    print(f"[mem_gpqa] study={len(study)} test={len(test)} (disjoint, stratified)")

    # ---- STUDY: solve with no memory, distill shared lessons ----
    lessons_path = RESULTS / f"{tag}_lessons.jsonl"
    done_study = set()
    if lessons_path.exists():
        done_study = {json.loads(l)["id"] for l in open(lessons_path)}
    lf = open(lessons_path, "a")
    for i, p in enumerate(study):
        if p["id"] in done_study:
            continue
        ans, txt, _ = solve(format_problem(p), f"study_{p['id']}", rootdir)
        ok = is_ok(p, predict(p, {"text": txt, "answer": ans}))
        lesson = distill(p["question"], txt, ok)
        lf.write(json.dumps({"id": p["id"], "domain": p["domain"], "lesson": lesson,
                             "ok": ok}) + "\n"); lf.flush()
        print(f"  study {i+1}/{len(study)} {p['id']} ok={ok} :: {lesson[:70]!r}")
    lf.close()
    lessons = [json.loads(l) for l in open(lessons_path)]

    # ---- TEST: per backend, ingest lessons then solve held-out read-only ----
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
        for L in lessons:                       # INGEST identical lessons
            if L.get("lesson"):
                mem.add(L["lesson"], "insight" if L.get("ok") else "failure", L["id"], L.get("domain", "general"))
        mem.save()
        ro = make_memory(backend, store, readonly=True)  # read-only at test
        todo = [p for p in test if (backend, p["id"]) not in done]

        def _one(p):
            t0 = time.time()
            ctx = ro.get_relevant(p["question"], max_entries=3)
            ans, txt, tok = solve(format_problem(p), f"test_{backend}_{p['id']}", rootdir, memory_context=ctx)
            pred = predict(p, {"text": txt, "answer": ans}); ok = is_ok(p, pred)
            return {"bench": "gpqa", "arm": backend, "problem_id": p["id"], "domain": p["domain"],
                    "expected": p["expected"], "predicted": str(pred)[:80], "passed": ok,
                    "k": 1, "wall_s": round(time.time() - t0, 1), "tokens": tok, "n_calls": 1}

        from concurrent.futures import ThreadPoolExecutor, as_completed
        done_n = 0
        with ThreadPoolExecutor(max_workers=4) as ex:
            futs = {ex.submit(_one, p): p for p in todo}
            for fut in as_completed(futs):
                row = fut.result(); done_n += 1
                w.writerow(row); f.flush()
                print(f"  [{backend} {done_n}/{len(todo)}] {'PASS' if row['passed'] else 'FAIL'} {row['problem_id']}")
    f.close()
    print(f"[mem_gpqa] done -> {csv_path}")


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--study", type=int, default=30)
    ap.add_argument("--test", type=int, default=30)
    ap.add_argument("--backends", default="none,markdown,vector,git")
    ap.add_argument("--tag", default="mem_gpqa")
    args = ap.parse_args()
    run(args.study, args.test, [b.strip() for b in args.backends.split(",") if b.strip()], args.tag)


if __name__ == "__main__":
    main()
