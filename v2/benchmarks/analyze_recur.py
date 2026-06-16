"""Analyze the recurrence benchmark: does memory help as test<->memory similarity rises?
  python benchmarks/analyze_recur.py results/math_recur_q25_long.csv
"""
import csv
import sys
from collections import defaultdict

sys.path.insert(0, "/workspace/v2/benchmarks")
from got_analyze import _boot_delta  # noqa: E402


def P(x):
    return 1 if str(x).lower() in ("true", "1") else 0


def main():
    rows = list(csv.DictReader(open(sys.argv[1])))
    by = defaultdict(dict); cos = defaultdict(list)
    for r in rows:
        by[r["arm"]][r["problem_id"]] = P(r["passed"])
        if r["arm"] != "none":
            cos[r["arm"]].append(float(r["cosine"]))
    base = by["none"]
    order = ["none", "identical", "paraphrase", "same_subject", "unrelated"]
    print(f"\n== Recurrence: Δ vs no-memory by similarity tier (paired bootstrap 95% CI) ==")
    print(f"{'tier':14} {'n':>4} {'mean cos':>9} {'acc%':>6} {'Δ vs none [95% CI]':>24}")
    for a in order:
        if a not in by:
            continue
        m = by[a]; n = len(m); acc = 100 * sum(m.values()) / n
        mc = (sum(cos[a]) / len(cos[a])) if cos.get(a) else 0.0
        if a == "none":
            cell = "baseline"
        else:
            bd = _boot_delta(base, m)
            sig = "" if (bd[1] <= 0 <= bd[2]) else " *"
            cell = f"{bd[0]:+.1f} [{bd[1]:+.1f},{bd[2]:+.1f}]{sig}"
        print(f"{a:14} {n:>4} {mc:>9.2f} {acc:>6.1f} {cell:>24}")

    # accuracy vs cosine bins (all memory conditions pooled), paired Δ vs none
    print(f"\n== Accuracy gain vs test↔memory cosine (pooled memory arms) ==")
    bins = [(0.0, 0.3), (0.3, 0.6), (0.6, 0.85), (0.85, 1.01)]
    perprob = defaultdict(list)  # cosbin -> list of (pid, passed)
    for r in rows:
        if r["arm"] == "none":
            continue
        c = float(r["cosine"])
        for lo, hi in bins:
            if lo <= c < hi:
                perprob[(lo, hi)].append((r["problem_id"], P(r["passed"]))); break
    print(f"{'cosine bin':14} {'n':>5} {'acc%':>6} {'Δ vs none [95% CI]':>24}")
    for lo, hi in bins:
        g = perprob.get((lo, hi), [])
        if not g:
            continue
        acc = 100 * sum(p for _, p in g) / len(g)
        am = {f"{pid}#{i}": p for i, (pid, p) in enumerate(g)}
        bm = {f"{pid}#{i}": base.get(pid, 0) for i, (pid, _) in enumerate(g)}
        bd = _boot_delta(bm, am)
        sig = "" if (bd[1] <= 0 <= bd[2]) else " *"
        print(f"[{lo:.2f},{hi:.2f})    {len(g):>5} {acc:>6.1f} {bd[0]:+.1f} [{bd[1]:+.1f},{bd[2]:+.1f}]{sig}")
    print("\n(reading: if Δ grows with cosine and clears 0 only in the high-similarity bin,"
          " memory helps iff the stored case actually applies — the threshold τ.)")


if __name__ == "__main__":
    main()
