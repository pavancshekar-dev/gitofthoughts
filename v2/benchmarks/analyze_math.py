"""Root-cause analysis for the MATH-500 memory experiment.

  python benchmarks/analyze_math.py results/math_mem_q25_long.csv none
  python benchmarks/analyze_math.py results/math_online_q25_long.csv --online
"""
import csv
import sys
from collections import defaultdict

sys.path.insert(0, "/workspace/v2/benchmarks")
from got_analyze import _boot_delta  # noqa: E402


def _passed(x):
    return 1 if str(x).lower() in ("true", "1") else 0


def load(path):
    return list(csv.DictReader(open(path)))


def overall(rows, base):
    by = defaultdict(dict)
    for r in rows:
        by[r["arm"]][r["problem_id"]] = _passed(r["passed"])
    arms = [base] + [a for a in by if a != base]
    bm = by[base]
    print(f"\n== Overall (baseline={base}) ==")
    print(f"{'arm':16s} {'n':>4} {'acc%':>6} {'Δ vs base [95% CI]':>26}")
    for a in arms:
        if a not in by:
            continue
        am = by[a]; n = len(am); acc = 100 * sum(am.values()) / n
        if a == base:
            cell = "baseline"
        else:
            bd = _boot_delta(bm, am)
            sig = "" if (bd[1] <= 0 <= bd[2]) else " *"
            cell = f"{bd[0]:+.1f} [{bd[1]:+.1f},{bd[2]:+.1f}]{sig}"
        print(f"{a:16s} {n:>4} {acc:>6.1f} {cell:>26}")


def by_field(rows, base, field):
    arms = sorted({r["arm"] for r in rows})
    vals = sorted({r[field] for r in rows if r.get(field)})
    base_by = {f: {} for f in vals}
    for r in rows:
        if r["arm"] == base and r.get(field):
            base_by[r[field]][r["problem_id"]] = _passed(r["passed"])
    print(f"\n== Δ vs {base} by {field} (point estimate; * if CI excludes 0) ==")
    hdr = f"{field:20s} " + " ".join(f"{a[:10]:>11s}" for a in arms if a != base)
    print(hdr)
    for fv in vals:
        cells = []
        bm = base_by[fv]; bn = sum(_passed(r["passed"]) for r in rows if r["arm"] == base and r.get(field) == fv)
        bt = sum(1 for r in rows if r["arm"] == base and r.get(field) == fv)
        for a in arms:
            if a == base:
                continue
            am = {r["problem_id"]: _passed(r["passed"]) for r in rows if r["arm"] == a and r.get(field) == fv}
            bd = _boot_delta(bm, am)
            if not bd:
                cells.append(f"{'-':>11s}"); continue
            sig = "*" if not (bd[1] <= 0 <= bd[2]) else ""
            cells.append(f"{bd[0]:+6.1f}{sig:>1s}    ")
        base_acc = 100 * bn / bt if bt else 0
        print(f"{fv[:20]:20s} " + " ".join(cells) + f"   (base {base_acc:.0f}% n={bt})")


def relevance_split(rows, base):
    """For retrieval arms: does sharing the test subject (ret_subj_match>0) predict accuracy?"""
    print(f"\n== Retrieval relevance: acc when retrieved exemplar shares subject vs not ==")
    base_acc = {}
    for r in rows:
        if r["arm"] == base:
            base_acc[r["problem_id"]] = _passed(r["passed"])
    for a in sorted({r["arm"] for r in rows}):
        rel = [r for r in rows if r["arm"] == a and r.get("ret_subj_match", "-1") not in ("-1", "")]
        if not rel:
            continue
        hit = [r for r in rel if int(r["ret_subj_match"]) > 0]
        miss = [r for r in rel if int(r["ret_subj_match"]) == 0]
        def acc(g): return 100 * sum(_passed(r["passed"]) for r in g) / len(g) if g else float("nan")
        # paired Δ vs none on the subject-hit subset
        bm = {r["problem_id"]: base_acc.get(r["problem_id"], 0) for r in hit}
        am = {r["problem_id"]: _passed(r["passed"]) for r in hit}
        bd = _boot_delta(bm, am) if hit else None
        ds = f"{bd[0]:+.1f} [{bd[1]:+.1f},{bd[2]:+.1f}]" if bd else "-"
        print(f"  {a:14s} subj-hit n={len(hit)} acc={acc(hit):.0f}% (Δ vs none {ds}) | "
              f"subj-miss n={len(miss)} acc={acc(miss):.0f}%")


def online_curve(rows):
    rows = sorted(rows, key=lambda r: int(r["episode_idx"]))
    n = len(rows); q = n // 4
    print(f"\n== Online git-memory learning curve (n={n}) ==")
    for i in range(4):
        seg = rows[i * q:(i + 1) * q] if i < 3 else rows[3 * q:]
        acc = 100 * sum(_passed(r["passed"]) for r in seg) / len(seg)
        relsubj = sum(int(r["ret_subj_match"]) > 0 for r in seg if r["ret_subj_match"] not in ("", "-1"))
        print(f"  quartile {i+1} (ep {seg[0]['episode_idx']}-{seg[-1]['episode_idx']}): "
              f"acc={acc:.1f}%  (#subj-relevant retrievals={relsubj}/{len(seg)})")
    early = rows[:q]; late = rows[3 * q:]
    bm = {r["problem_id"]: _passed(r["passed"]) for r in early}
    am = {r["problem_id"]: _passed(r["passed"]) for r in late}
    print(f"  early acc={100*sum(bm.values())/len(bm):.1f}%  late acc={100*sum(am.values())/len(am):.1f}%"
          f"  (unpaired; different problems — interpret as trend)")


def main():
    path = sys.argv[1]
    rows = load(path)
    if "--online" in sys.argv:
        online_curve(rows)
        return
    base = sys.argv[2] if len(sys.argv) > 2 else "none"
    overall(rows, base)
    by_field(rows, base, "level")
    by_field(rows, base, "domain")
    relevance_split(rows, base)


if __name__ == "__main__":
    main()
