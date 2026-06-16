"""Honest with/without-Hatchet benchmark.

Hatchet is a DURABLE EXECUTION backend — it changes *how nodes are scheduled*
(in-process threads vs durable Hatchet Cloud tasks), NOT what they compute. So this
measures the only thing it actually changes: orchestration overhead + durability. It
runs the SAME reasoning trees through LocalThreadExecutor and HatchetExecutor and
reports wall-clock; node counts/results are identical by construction (we assert it).
No accuracy claim is made for Hatchet — that would be reward-hacking.

Mock harness = instant node work, so wall-clock ≈ pure dispatch overhead.
Requires a running worker:  python -m got.hatchet_worker

  python benchmarks/bench_hatchet.py --runs 8 --k 4
"""
from __future__ import annotations

import argparse
import os
import sys
import time
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(V2)); sys.path.insert(0, "/workspace/retreval_git")

# load token from .env (strip quotes)
for ENV in (Path("/workspace/.env"), Path("/workspace/retreval_git/.env")):
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

from got.engine import Engine                          # noqa: E402
from got.executor.local import LocalThreadExecutor     # noqa: E402


def arm(name, make_exec, runs, k, harness):
    walls, nodes = [], []
    for i in range(runs):
        ex = make_exec()
        eng = Engine(root_dir=str(V2 / "runs"), harness=harness, executor=ex, strategy="tree_search")
        t0 = time.time()
        out = eng.run(f"Benchmark problem #{i}: reason about a toy task.",
                      config={"k": k, "max_depth": 1}, problem_id=f"benchhx_{name}_{i}")
        walls.append(time.time() - t0); nodes.append(out.get("n_nodes", 0))
    walls.sort()
    return {"name": name, "runs": runs, "median_wall": walls[len(walls) // 2],
            "total_wall": sum(walls), "nodes_per_run": nodes[0] if nodes else 0,
            "total_nodes": sum(nodes)}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=8)
    ap.add_argument("--k", type=int, default=4)
    ap.add_argument("--harness", default="mock")
    args = ap.parse_args()

    from got.executor.hatchet_exec import HatchetExecutor

    print(f"[bench_hatchet] runs={args.runs} k={args.k} harness={args.harness}")
    local = arm("local", lambda: LocalThreadExecutor(max_workers=args.k), args.runs, args.k, args.harness)
    hatch = arm("hatchet", lambda: HatchetExecutor(harness_name=args.harness, max_workers=args.k), args.runs, args.k, args.harness)

    assert local["nodes_per_run"] == hatch["nodes_per_run"], "node counts differ — not apples-to-apples!"
    print(f"\n{'executor':10} {'runs':>5} {'nodes/run':>9} {'median wall':>12} {'total wall':>11} {'overhead/node':>14}")
    base = local["median_wall"]
    for r in (local, hatch):
        ovh = (r["median_wall"] - base) / max(1, r["nodes_per_run"])
        ov = "baseline" if r["name"] == "local" else f"+{ovh*1000:.0f} ms/node"
        print(f"{r['name']:10} {r['runs']:>5} {r['nodes_per_run']:>9} {r['median_wall']:>11.2f}s "
              f"{r['total_wall']:>10.1f}s {ov:>14}")
    print(f"\nNode counts identical ({local['nodes_per_run']}/run) → results unchanged; "
          f"Hatchet's cost is dispatch latency (durability), not accuracy.")


if __name__ == "__main__":
    main()
