"""MATH-500 benchmark harness (free-response) for retreval_git.

Mirrors run_gpqa.py but for free-response math: no A/B/C/D shuffle, no letter
extraction, no GPQA_MODE. Correctness via bench_common.math_match (\\boxed{}
extraction + LaTeX normalization + numeric tolerance). Gold is never passed to
the agent; scored post-hoc.

    python benchmarks/run_math500.py --num 20 --timeout 300 --iterations 1
"""
from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

from benchmarks.bench_common import agent_solve, load_math500, score_problem  # noqa: E402
from src.utils.mcq_utils import run_with_timeout  # noqa: E402

RESULTS_DIR = PROJECT_ROOT / "results" / "math500"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


def _solve(question, problem_id, iterations, verbose):
    return agent_solve(question, problem_id, iterations=iterations, verbose=verbose)


def run(num, start, timeout, iterations, verbose):
    from src.clients.llm_client import LLMClient
    llm = LLMClient()
    problems = load_math500(num, start)
    print(f"[math500] loaded {len(problems)} problems")

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = RESULTS_DIR / f"math500_{ts}.csv"
    fieldnames = ["problem_id", "subject", "level", "expected", "predicted",
                  "passed", "wall_seconds", "steps", "raw_excerpt"]
    with open(csv_path, "w", newline="", encoding="utf-8") as f:
        csv.DictWriter(f, fieldnames=fieldnames).writeheader()

    passed = 0
    subj_stats = {}
    t0 = time.monotonic()
    for i, p in enumerate(problems, 1):
        q0 = time.monotonic()
        steps = 0
        raw = ""
        try:
            result, err = run_with_timeout(_solve, timeout, p["question"], p["id"], iterations, verbose)
            if isinstance(result, dict):
                raw = result.get("raw", "")
                steps = result.get("steps", 0)
        except Exception:
            traceback.print_exc()
        ok, pred = score_problem(p, raw, llm=llm)
        passed += int(ok)
        wall = time.monotonic() - q0
        subj = p.get("subject", "") or "?"
        subj_stats.setdefault(subj, {"total": 0, "passed": 0})
        subj_stats[subj]["total"] += 1
        subj_stats[subj]["passed"] += int(ok)
        row = {"problem_id": p["id"], "subject": subj, "level": p.get("level", ""),
               "expected": p["expected"], "predicted": pred, "passed": ok,
               "wall_seconds": round(wall, 2), "steps": steps, "raw_excerpt": (raw or "")[:300]}
        with open(csv_path, "a", newline="", encoding="utf-8") as f:
            csv.DictWriter(f, fieldnames=fieldnames).writerow(row)
        print(f"  [{i:3d}/{len(problems)}] {'PASS' if ok else 'FAIL'} "
              f"pred={str(pred)[:20]:>20} exp={str(p['expected'])[:20]:>20} {wall:5.1f}s | "
              f"{passed}/{i} ({passed/i*100:.1f}%)")

    wall = time.monotonic() - t0
    acc = passed / len(problems) * 100 if problems else 0
    summary = {"benchmark": "math500", "timestamp": ts, "num_problems": len(problems),
               "passed": passed, "accuracy_pct": round(acc, 2),
               "wall_seconds_total": round(wall, 1),
               "wall_seconds_avg": round(wall / max(1, len(problems)), 2),
               "iterations": iterations, "timeout_per_question": timeout,
               "subject_breakdown": {s: {**v, "accuracy_pct": round(v["passed"]/v["total"]*100, 2)}
                                     for s, v in sorted(subj_stats.items())},
               "csv_path": str(csv_path),
               "env": {k: os.getenv(k, "") for k in ("VLLM_MODEL", "MEMORY_BACKEND", "REACT_MAX_STEPS")}}
    (RESULTS_DIR / f"math500_{ts}.json").write_text(json.dumps(summary, indent=2))
    print(f"\nMATH500 FINAL: {passed}/{len(problems)} = {acc:.2f}%  ({wall:.0f}s)")
    print(f"  CSV: {csv_path}")
    return summary


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--num", type=int, default=20)
    ap.add_argument("--start", type=int, default=0)
    ap.add_argument("--timeout", type=int, default=300)
    ap.add_argument("--iterations", type=int, default=1)
    ap.add_argument("--verbose", action="store_true")
    args = ap.parse_args()
    run(args.num, args.start, args.timeout, args.iterations, args.verbose)


if __name__ == "__main__":
    main()
