"""Analyze got_bench CSVs: per-arm accuracy + paired bootstrap-CI deltas + figures.

  python benchmarks/got_analyze.py --tag rq12 --baseline single
Reads results/<tag>_<bench>_long.csv for each benchmark, writes results/<tag>_summary.md
and figures/<tag>_accuracy.png.
"""
from __future__ import annotations

import argparse
import csv
import glob
import os
import random
from collections import defaultdict
from pathlib import Path

V2 = Path(__file__).resolve().parent.parent
RESULTS = V2 / "results"
FIGS = V2 / "figures"
FIGS.mkdir(exist_ok=True)
os.environ.setdefault("MPLCONFIGDIR", "/workspace/.cache/mpl")


def _rows(tag):
    out = []
    for path in sorted(glob.glob(str(RESULTS / f"{tag}_*_long.csv"))):
        for r in csv.DictReader(open(path)):
            r["passed"] = str(r["passed"]).lower() == "true"
            out.append(r)
    return out


def _boot_delta(base_map, arm_map, n_boot=5000, seed=0):
    rng = random.Random(seed)
    ids = [i for i in arm_map if i in base_map]
    if not ids:
        return None
    d = [int(arm_map[i]) - int(base_map[i]) for i in ids]
    pt = sum(d) / len(d)
    boots = sorted(sum(d[rng.randrange(len(d))] for _ in d) / len(d) for _ in range(n_boot))
    return pt * 100, boots[int(.025 * n_boot)] * 100, boots[int(.975 * n_boot)] * 100, len(ids)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--tag", default="rq12")
    ap.add_argument("--baseline", default="single")
    args = ap.parse_args()
    rows = _rows(args.tag)
    if not rows:
        print(f"no rows for tag {args.tag}"); return

    # group acc by (bench, arm)
    agg = defaultdict(lambda: [0, 0, 0.0, 0.0])  # n, pass, wall, tokens
    pass_by = defaultdict(dict)  # (bench,arm) -> {pid: passed}
    arms_seen, benches = set(), set()
    for r in rows:
        b, a = r["bench"], r["arm"]
        arms_seen.add(a); benches.add(b)
        g = agg[(b, a)]
        g[0] += 1; g[1] += int(r["passed"]); g[2] += float(r["wall_s"]); g[3] += float(r["tokens"] or 0)
        pass_by[(b, a)][r["problem_id"]] = int(r["passed"])

    order = [x for x in ["single", "tree", "vote", "concat"] if x in arms_seen] + \
            sorted(arms_seen - {"single", "tree", "vote", "concat"})
    md = [f"# {args.tag} — results\n", f"_baseline arm = `{args.baseline}`; "
          f"Δ = acc(arm) − acc(baseline), paired bootstrap 95% CI._\n"]
    for b in sorted(benches):
        md.append(f"\n## {b}\n")
        md.append("| arm | n | acc | avg wall (s) | avg tokens | Δ vs %s (pp) [95%% CI] |" % args.baseline)
        md.append("|---|---|---|---|---|---|")
        base_map = pass_by.get((b, args.baseline), {})
        for a in order:
            if (b, a) not in agg:
                continue
            n, p, wall, tok = agg[(b, a)]
            acc = 100 * p / n if n else 0
            delta = ""
            if a != args.baseline and base_map:
                bd = _boot_delta(base_map, pass_by[(b, a)])
                if bd:
                    pt, lo, hi, _ = bd
                    sig = "" if (lo <= 0 <= hi) else " *"
                    delta = f"{pt:+.1f} [{lo:+.1f}, {hi:+.1f}]{sig}"
            md.append(f"| {a} | {n} | {acc:.1f}% | {wall/n:.1f} | {tok/n:.0f} | {delta} |")
    md.append("\n_`*` = 95% CI excludes 0 (significant at n)._\n")
    out = RESULTS / f"{args.tag}_summary.md"
    out.write_text("\n".join(md))
    print("\n".join(md))
    print(f"\nwrote {out}")

    _fig(args.tag, benches, order, agg)


def _fig(tag, benches, order, agg):
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    benches = sorted(benches)
    fig, axes = plt.subplots(1, len(benches), figsize=(5 * len(benches), 4), squeeze=False)
    for j, b in enumerate(benches):
        ax = axes[0][j]
        xs = [a for a in order if (b, a) in agg]
        ys = [100 * agg[(b, a)][1] / agg[(b, a)][0] for a in xs]
        bars = ax.bar(xs, ys, color=["#888"] + ["#3b82f6"] * (len(xs) - 1))
        ax.set_title(b); ax.set_ylabel("accuracy %"); ax.set_ylim(0, 100)
        for bar, y in zip(bars, ys):
            ax.text(bar.get_x() + bar.get_width() / 2, y + 1, f"{y:.0f}", ha="center", fontsize=9)
    fig.tight_layout(); fig.savefig(FIGS / f"{tag}_accuracy.png", dpi=110); plt.close(fig)


if __name__ == "__main__":
    main()
