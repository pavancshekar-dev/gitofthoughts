"""Paired-bootstrap analysis for an arm CSV (reuses got_analyze._boot_delta).

  python benchmarks/analyze.py <csv_path> <baseline_arm> [arm1,arm2,...]
"""
import csv
import sys
from collections import defaultdict

sys.path.insert(0, "/workspace/v2/benchmarks")
from got_analyze import _boot_delta  # noqa: E402


def main():
    path, base = sys.argv[1], sys.argv[2]
    order = sys.argv[3].split(",") if len(sys.argv) > 3 else None
    rows = list(csv.DictReader(open(path)))
    by = defaultdict(dict)
    walls = defaultdict(list); calls = defaultdict(list); empt = defaultdict(int)
    for r in rows:
        pid = r["problem_id"]
        by[r["arm"]][pid] = 1 if str(r["passed"]).lower() in ("true", "1") else 0
        walls[r["arm"]].append(float(r.get("wall_s", 0) or 0))
        calls[r["arm"]].append(float(r.get("n_calls", 0) or 0))
        if not str(r.get("predicted", "")).strip():
            empt[r["arm"]] += 1
    arms = order or ([base] + [a for a in by if a != base])
    bm = by[base]
    print(f"{'arm':12s} {'n':>4} {'acc%':>6} {'Δ vs '+base:>22} {'calls':>6} {'med_wall':>9} {'empty':>6}")
    for a in arms:
        if a not in by:
            continue
        am = by[a]; n = len(am); acc = 100 * sum(am.values()) / n
        med = sorted(walls[a])[len(walls[a]) // 2]
        ac = sum(calls[a]) / len(calls[a])
        if a == base:
            dcell = "baseline"
        else:
            bd = _boot_delta(bm, am)
            sig = "" if (bd[1] <= 0 <= bd[2]) else " *"
            dcell = f"{bd[0]:+.1f} [{bd[1]:+.1f},{bd[2]:+.1f}]{sig}"
        print(f"{a:12s} {n:>4} {acc:>6.1f} {dcell:>22} {ac:>6.1f} {med:>8.1f}s {empt[a]:>6}")
    print("(* = 95% CI excludes 0 = significant; else within noise)")


if __name__ == "__main__":
    main()
