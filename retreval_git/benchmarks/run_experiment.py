"""Overnight experiment orchestrator: cross-problem memory backend comparison.

Protocol (per benchmark), controlled to isolate RETRIEVAL quality:
  STUDY  : solve K study problems with no memory; distill an answer-free lesson
           each -> lessons_<bench>.jsonl   (shared across all backends)
  INGEST : each backend replays the IDENTICAL lessons.jsonl -> its own store
  TEST   : for each backend (+ none) solve the SAME M held-out problems with that
           backend injected READ-ONLY (every test problem sees exactly the ingested
           study memory). Two agents: the LangGraph 'tree' agent and the cheap
           'vanilla_mem' single-shot solver.

Splits are deterministic and domain-stratified (study & test share domains so
transfer is possible) and disjoint (no leakage).

Resume: study skipped if lessons jsonl complete; test per-arm CSVs are append-only
and resumed by skipping already-recorded problem_ids. Safe to kill & restart.

  python benchmarks/run_experiment.py --budget-hours 11 --yes
  python benchmarks/run_experiment.py --study 6 --test 6 --pilot 0 --yes   # tiny
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import shutil
import statistics
import sys
import time
import traceback
from collections import defaultdict
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

from benchmarks.bench_common import (  # noqa: E402
    agent_solve, distill_lesson, ingest_lessons, load_problems, score_problem,
)
from src.utils.mcq_utils import run_with_timeout  # noqa: E402

EXP_DIR = PROJECT_ROOT / "results" / "experiment"
EXP_DIR.mkdir(parents=True, exist_ok=True)
LONG_CSV = EXP_DIR / "results_long.csv"
LONG_FIELDS = ["benchmark", "backend", "agent", "problem_id", "domain",
               "expected", "predicted", "passed", "wall_seconds", "steps"]

DEFAULT_BACKENDS = ["none", "markdown", "git", "vector", "graph"]
DEFAULT_BENCHMARKS = ["gpqa", "math500"]


# ---------------------------------------------------------------------------
# infra helpers
# ---------------------------------------------------------------------------

def log(msg: str):
    line = f"[{datetime.now().strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(EXP_DIR / "run.log", "a") as f:
        f.write(line + "\n")


def vllm_healthy(retries: int = 30, delay: float = 10.0) -> bool:
    import urllib.request
    url = os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1") + "/models"
    for i in range(retries):
        try:
            with urllib.request.urlopen(url, timeout=10) as r:
                if r.status == 200:
                    return True
        except Exception:
            pass
        log(f"  vLLM not ready ({i+1}/{retries}); sleeping {delay}s")
        time.sleep(delay)
    return False


def stratified_split(problems, k, m):
    """Split into study(K)/test(M), domain-stratified (both share domains), disjoint."""
    byd = defaultdict(list)
    for p in problems:
        byd[p["domain"]].append(p)
    study, test = [], []
    for _dom, ps in byd.items():
        for i, p in enumerate(ps):
            (study if i % 2 == 0 else test).append(p)
    return study[:k], test[:m]


def _done_problem_ids(csv_path: Path):
    if not csv_path.exists():
        return set()
    try:
        with open(csv_path, newline="") as f:
            return {row["problem_id"] for row in csv.DictReader(f)}
    except Exception:
        return set()


def _append_long(row):
    new = not LONG_CSV.exists()
    with open(LONG_CSV, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=LONG_FIELDS)
        if new:
            w.writeheader()
        w.writerow(row)


# ---------------------------------------------------------------------------
# phases
# ---------------------------------------------------------------------------

def _study_attempt(p, study_agent, iterations, timeout, llm):
    """Produce a raw attempt for lesson distillation. 'vanilla' = cheap single
    shot (no memory); 'tree' = full agent."""
    if study_agent == "tree":
        os.environ["MEMORY_BACKEND"] = "none"
        res, _err = run_with_timeout(agent_solve, timeout, p["question"], p["id"], iterations, False)
        return res.get("raw", "") if isinstance(res, dict) else ""
    from src.agents.vanilla_memory_agent import vanilla_memory_solve
    res, _err = run_with_timeout(vanilla_memory_solve, timeout, llm, None, p)
    return res if isinstance(res, str) else ""


def run_study(bench, study_problems, study_agent, iterations, timeout, llm):
    jsonl = EXP_DIR / f"lessons_{bench}.jsonl"
    done = set()
    if jsonl.exists():
        with open(jsonl) as f:
            for ln in f:
                try:
                    done.add(json.loads(ln)["problem_id"])
                except Exception:
                    pass
    todo = [p for p in study_problems if p["id"] not in done]
    log(f"STUDY[{bench}]: {len(done)} done, {len(todo)} to solve (K={len(study_problems)}, agent={study_agent})")
    os.environ.pop("MEMORY_READONLY", None)
    for i, p in enumerate(todo, 1):
        t0 = time.monotonic()
        raw = ""
        try:
            raw = _study_attempt(p, study_agent, iterations, timeout, llm)
        except Exception:
            traceback.print_exc()
        ok, pred = score_problem(p, raw, llm=llm)
        rec = distill_lesson(llm, p, raw, ok, pred)
        with open(jsonl, "a") as f:
            f.write(json.dumps(rec) + "\n")
        log(f"  study {i}/{len(todo)} {p['id']} ok={ok} {time.monotonic()-t0:.0f}s :: {rec['insight'] or rec['failure']!r:.90}")
    # load all lessons back
    lessons = []
    with open(jsonl) as f:
        for ln in f:
            try:
                lessons.append(json.loads(ln))
            except Exception:
                pass
    return lessons


def build_stores(bench, lessons, backends):
    """INGEST: build each backend's store from identical lessons. Returns
    {backend: store_dir} and writes ingest cost report."""
    stores, costs = {}, {}
    os.environ.pop("MEMORY_READONLY", None)  # ingest writes
    from src.utils.backends import make_backend
    for b in backends:
        store = EXP_DIR / f"store_{bench}_{b}"
        stores[b] = str(store)
        if b == "none":
            continue
        if store.exists():
            shutil.rmtree(store, ignore_errors=True)
        store.mkdir(parents=True, exist_ok=True)
        os.environ["MEMORY_BACKEND"] = b
        os.environ["MEMORY_BACKEND_DIR"] = str(store)
        try:
            backend = make_backend(b)
            ingest_lessons(backend, lessons)
            costs[b] = backend.cost_report()
            log(f"INGEST[{bench}/{b}]: {len(lessons)} lessons, "
                f"store={backend.storage_bytes()}B avg_write={backend.cost_report()['avg_write_ms']}ms")
        except Exception as e:
            log(f"INGEST[{bench}/{b}] FAILED: {e}")
            traceback.print_exc()
    (EXP_DIR / f"ingest_cost_{bench}.json").write_text(json.dumps(costs, indent=2))
    return stores


def test_tree(bench, backend, store_dir, test_problems, iterations, timeout, llm):
    csv_path = EXP_DIR / f"test_{bench}_{backend}_tree.csv"
    done = _done_problem_ids(csv_path)
    todo = [p for p in test_problems if p["id"] not in done]
    if not todo:
        log(f"TEST[{bench}/{backend}/tree]: all {len(test_problems)} done")
        return
    log(f"TEST[{bench}/{backend}/tree]: {len(done)} done, {len(todo)} to go")
    os.environ["MEMORY_BACKEND"] = backend
    os.environ["MEMORY_BACKEND_DIR"] = store_dir
    os.environ["MEMORY_READONLY"] = "1"   # frozen ingested memory; no test accumulation
    fields = ["problem_id", "domain", "expected", "predicted", "passed", "wall_seconds", "steps"]
    new = not csv_path.exists()
    with open(csv_path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
    for i, p in enumerate(todo, 1):
        t0 = time.monotonic()
        raw, steps = "", 0
        try:
            res, _err = run_with_timeout(agent_solve, timeout, p["question"], p["id"], iterations, False)
            if isinstance(res, dict):
                raw, steps = res.get("raw", ""), res.get("steps", 0)
        except Exception:
            traceback.print_exc()
        ok, pred = score_problem(p, raw, llm=llm)
        wall = round(time.monotonic() - t0, 2)
        row = {"problem_id": p["id"], "domain": p["domain"], "expected": p["expected"],
               "predicted": pred, "passed": ok, "wall_seconds": wall, "steps": steps}
        with open(csv_path, "a", newline="") as f:
            csv.DictWriter(f, fieldnames=fields).writerow(row)
        _append_long({"benchmark": bench, "backend": backend, "agent": "tree", **row})
        log(f"  [{bench}/{backend}/tree {i}/{len(todo)}] {'PASS' if ok else 'FAIL'} {wall:.0f}s {p['id']}")


def test_vanilla(bench, backend, store_dir, test_problems, llm, timeout=120):
    from src.agents.vanilla_memory_agent import vanilla_memory_solve
    from src.utils.backends import make_backend
    csv_path = EXP_DIR / f"test_{bench}_{backend}_vanilla.csv"
    done = _done_problem_ids(csv_path)
    todo = [p for p in test_problems if p["id"] not in done]
    if not todo:
        log(f"TEST[{bench}/{backend}/vanilla]: all done")
        return
    log(f"TEST[{bench}/{backend}/vanilla]: {len(done)} done, {len(todo)} to go")
    os.environ["MEMORY_BACKEND"] = backend
    os.environ["MEMORY_BACKEND_DIR"] = store_dir
    os.environ["MEMORY_READONLY"] = "1"
    backend_obj = make_backend(backend)  # one instance, reused (read-only)
    fields = ["problem_id", "domain", "expected", "predicted", "passed", "wall_seconds", "steps"]
    new = not csv_path.exists()
    with open(csv_path, "a", newline="") as f:
        w = csv.DictWriter(f, fieldnames=fields)
        if new:
            w.writeheader()
    for i, p in enumerate(todo, 1):
        t0 = time.monotonic()
        res, _err = run_with_timeout(vanilla_memory_solve, timeout, llm, backend_obj, p)
        raw = res if isinstance(res, str) else ""
        ok, pred = score_problem(p, raw, llm=llm)
        wall = round(time.monotonic() - t0, 2)
        row = {"problem_id": p["id"], "domain": p["domain"], "expected": p["expected"],
               "predicted": pred, "passed": ok, "wall_seconds": wall, "steps": 1}
        with open(csv_path, "a", newline="") as f:
            csv.DictWriter(f, fieldnames=fields).writerow(row)
        _append_long({"benchmark": bench, "backend": backend, "agent": "vanilla", **row})
        log(f"  [{bench}/{backend}/vanilla {i}/{len(todo)}] {'PASS' if ok else 'FAIL'} {wall:.0f}s {p['id']}")


# ---------------------------------------------------------------------------
# pilot + budget
# ---------------------------------------------------------------------------

def pilot(benchmarks, p, iterations, timeout, llm):
    os.environ["MEMORY_BACKEND"] = "none"
    os.environ.pop("MEMORY_READONLY", None)
    times = []
    for bench in benchmarks:
        probs = load_problems(bench, p)
        for prob in probs[:p]:
            t0 = time.monotonic()
            try:
                run_with_timeout(agent_solve, timeout, prob["question"], "pilot_" + prob["id"], iterations, False)
            except Exception:
                pass
            dt = time.monotonic() - t0
            times.append(dt)
            log(f"  pilot {bench} {prob['id']}: {dt:.0f}s")
    return statistics.median(times) if times else float(timeout)


def compute_km(budget_hours, reserve_frac, s_tree, n_back, n_bm):
    budget = budget_hours * 3600 * (1 - reserve_frac)
    tree_budget = budget * 0.85  # rest for vanilla_mem + distill + overhead
    # per benchmark tree solves = K(study) + n_back*M(test); set K=M
    # total = n_bm * K * (1 + n_back)
    denom = n_bm * (1 + n_back) * max(s_tree, 1)
    k = int(tree_budget / denom)
    return max(4, k)


# ---------------------------------------------------------------------------
# main
# ---------------------------------------------------------------------------

def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--backends", default=",".join(DEFAULT_BACKENDS),
                    help="backends for the vanilla_mem matrix (and ingest)")
    ap.add_argument("--benchmarks", default=",".join(DEFAULT_BENCHMARKS))
    ap.add_argument("--study", type=int, default=30, help="K study problems / benchmark")
    ap.add_argument("--study-agent", default="vanilla", choices=["vanilla", "tree"])
    ap.add_argument("--vanilla-test", type=int, default=30, help="M for vanilla_mem arm")
    ap.add_argument("--vanilla-timeout", type=int, default=120)
    # secondary: the full tree agent on a small subset
    ap.add_argument("--tree-test", type=int, default=8, help="M for tree arm; 0 disables")
    ap.add_argument("--tree-backends", default=",".join(DEFAULT_BACKENDS))
    ap.add_argument("--tree-benchmarks", default="gpqa")
    ap.add_argument("--tree-timeout", type=int, default=240)
    ap.add_argument("--iterations", type=int, default=1)
    ap.add_argument("--yes", action="store_true")
    args = ap.parse_args()

    backends = [b.strip() for b in args.backends.split(",") if b.strip()]
    benchmarks = [b.strip() for b in args.benchmarks.split(",") if b.strip()]
    tree_backends = [b.strip() for b in args.tree_backends.split(",") if b.strip()]
    tree_benchmarks = [b.strip() for b in args.tree_benchmarks.split(",") if b.strip()]
    K = args.study
    Mv = args.vanilla_test
    Mt = args.tree_test
    M = max(Mv, Mt)  # shared test pool; tree uses the first Mt (nested subset)

    if not vllm_healthy():
        log("FATAL: vLLM not reachable. Start serve_vllm.sh first.")
        sys.exit(1)
    from src.clients.llm_client import LLMClient
    llm = LLMClient()

    est = (len(benchmarks) * K * 40
           + len(benchmarks) * len(backends) * Mv * 40
           + (len(tree_benchmarks) * len(tree_backends) * Mt * args.tree_timeout if Mt else 0))
    plan = (f"PLAN:\n"
            f"  STUDY: agent={args.study_agent} K={K} x benchmarks={benchmarks}\n"
            f"  VANILLA test: backends={backends} x benchmarks={benchmarks} x M={Mv} (timeout {args.vanilla_timeout}s)\n"
            f"  TREE test: backends={tree_backends} x benchmarks={tree_benchmarks} x M={Mt} (timeout {args.tree_timeout}s)\n"
            f"  rough est wall: {est/3600:.1f}h")
    log(plan)
    if not args.yes:
        print("Re-run with --yes to execute.")
        return

    (EXP_DIR / "config.json").write_text(json.dumps(
        {"backends": backends, "benchmarks": benchmarks, "study_agent": args.study_agent,
         "K": K, "vanilla_test": Mv, "tree_test": Mt, "tree_backends": tree_backends,
         "tree_benchmarks": tree_benchmarks, "iterations": args.iterations,
         "vanilla_timeout": args.vanilla_timeout, "tree_timeout": args.tree_timeout,
         "model": os.getenv("VLLM_MODEL", ""), "started": datetime.now().isoformat()}, indent=2))

    # ---- PHASE A: study + ingest + PRIMARY vanilla_mem (all benchmarks first,
    # so the statistically-solid results are locked in before the costly tree arm) ----
    test_sets = {}
    for bench in benchmarks:
        log(f"========== PHASE A — {bench}: study + ingest + vanilla ==========")
        pool = load_problems(bench, n=(K + M) * 2 + 40)
        study_problems, test_problems = stratified_split(pool, K, M)
        test_sets[bench] = test_problems
        log(f"  split: study={len(study_problems)} test={len(test_problems)} (disjoint, stratified)")
        (EXP_DIR / f"split_{bench}.json").write_text(json.dumps(
            {"study_ids": [p["id"] for p in study_problems],
             "test_ids": [p["id"] for p in test_problems]}, indent=2))
        if not vllm_healthy():
            log("FATAL: vLLM died before study"); sys.exit(1)
        lessons = run_study(bench, study_problems, args.study_agent,
                            args.iterations, args.tree_timeout, llm)
        build_stores(bench, lessons, backends)
        vtest = test_problems[:Mv]
        for backend in backends:
            vllm_healthy()
            store_dir = str(EXP_DIR / f"store_{bench}_{backend}")
            try:
                test_vanilla(bench, backend, store_dir, vtest, llm, timeout=args.vanilla_timeout)
            except Exception:
                log(f"TEST vanilla {bench}/{backend} crashed"); traceback.print_exc()

    # ---- PHASE B: SECONDARY full tree agent on a small subset (best-effort) ----
    if Mt:
        for bench in tree_benchmarks:
            if bench not in test_sets:
                continue
            log(f"========== PHASE B — {bench}: tree agent (M={Mt}) ==========")
            ttest = test_sets[bench][:Mt]
            for backend in tree_backends:
                vllm_healthy()
                store_dir = str(EXP_DIR / f"store_{bench}_{backend}")
                try:
                    test_tree(bench, backend, store_dir, ttest,
                              args.iterations, args.tree_timeout, llm)
                except Exception:
                    log(f"TEST tree {bench}/{backend} crashed"); traceback.print_exc()

    log("==================== EXPERIMENT COMPLETE ====================")
    log(f"Results: {LONG_CSV}")


if __name__ == "__main__":
    main()
