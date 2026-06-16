"""Analyze the memory-backend experiment -> RESULTS.md + figures.

Reads results/experiment/results_long.csv (+ ingest_cost_*.json), computes:
  - accuracy per (benchmark, backend, agent)
  - transfer gain Delta = acc(backend) - acc(none), paired & bootstrap 95% CI
  - cost: ingest write latency + storage, and a read-latency micro-benchmark
    (times get_relevant over the test questions against each ingested store)
  - avg steps-to-solution (tree agent)
Writes RESULTS.md and PNGs under results/experiment/figs/.

  python benchmarks/analyze_experiment.py
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import pandas as pd  # noqa: E402

EXP_DIR = PROJECT_ROOT / "results" / "experiment"
FIG_DIR = EXP_DIR / "figs"
FIG_DIR.mkdir(parents=True, exist_ok=True)
LONG_CSV = EXP_DIR / "results_long.csv"

BACKEND_ORDER = ["none", "markdown", "git", "vector", "graph"]


def _bootstrap_delta_ci(none_map, backend_map, n_boot=2000, seed=0):
    """Paired bootstrap of mean(passed_backend - passed_none) over shared problems."""
    import random
    rng = random.Random(seed)
    ids = [i for i in backend_map if i in none_map]
    if not ids:
        return (0.0, 0.0, 0.0)
    deltas = [float(backend_map[i]) - float(none_map[i]) for i in ids]
    point = sum(deltas) / len(deltas)
    boots = []
    n = len(deltas)
    for _ in range(n_boot):
        s = [deltas[rng.randrange(n)] for _ in range(n)]
        boots.append(sum(s) / n)
    boots.sort()
    lo = boots[int(0.025 * n_boot)]
    hi = boots[int(0.975 * n_boot)]
    return (point, lo, hi)


def read_latency_microbench():
    """For each (benchmark, backend) store, time get_relevant over test questions."""
    from benchmarks.bench_common import load_problems
    from src.utils.backends import make_backend
    rows = []
    splits = {}
    for sp in EXP_DIR.glob("split_*.json"):
        bench = sp.stem.replace("split_", "")
        splits[bench] = json.loads(sp.read_text())
    os.environ["MEMORY_READONLY"] = "1"
    for bench, sp in splits.items():
        test_ids = set(sp.get("test_ids", []))
        pool = load_problems(bench, n=600)
        qs = [p for p in pool if p["id"] in test_ids][:25]
        for b in BACKEND_ORDER:
            store = EXP_DIR / f"store_{bench}_{b}"
            if b != "none" and not store.exists():
                continue
            os.environ["MEMORY_BACKEND"] = b
            os.environ["MEMORY_BACKEND_DIR"] = str(store)
            try:
                backend = make_backend(b)
            except Exception:
                continue
            t0 = time.perf_counter()
            for p in qs:
                try:
                    backend.get_relevant(p["question"], max_entries=3, domain_filter=p.get("domain"))
                except Exception:
                    pass
            dt = (time.perf_counter() - t0) / max(len(qs), 1) * 1000
            rows.append({"benchmark": bench, "backend": b,
                         "read_ms": round(dt, 2),
                         "storage_bytes": backend.storage_bytes()})
    return pd.DataFrame(rows)


def main():
    if not LONG_CSV.exists():
        print("no results_long.csv yet"); return
    df = pd.read_csv(LONG_CSV)
    df["passed"] = df["passed"].astype(str).str.lower().isin(["true", "1"])
    md = ["# Memory-Backend Experiment — Results\n",
          f"_Generated {time.strftime('%Y-%m-%d %H:%M')} · model `{os.getenv('VLLM_MODEL','?')}`_\n"]

    cfg = EXP_DIR / "config.json"
    if cfg.exists():
        c = json.loads(cfg.read_text())
        md.append(f"**Config:** K(study)={c.get('K')} M(test)={c.get('M')} "
                  f"iterations={c.get('iterations')} timeout={c.get('timeout')}s "
                  f"backends={c.get('backends')}\n")

    # ---- accuracy table ----
    md.append("\n## Accuracy by backend × benchmark × agent\n")
    acc = (df.groupby(["benchmark", "agent", "backend"])
             .agg(n=("passed", "size"), acc=("passed", "mean"),
                  avg_wall=("wall_seconds", "mean"), avg_steps=("steps", "mean"))
             .reset_index())
    acc["acc_pct"] = (acc["acc"] * 100).round(1)
    for (bench, agent), g in acc.groupby(["benchmark", "agent"]):
        md.append(f"\n### {bench} · {agent} agent\n")
        md.append("| backend | n | accuracy | avg wall (s) | avg steps |")
        md.append("|---|---|---|---|---|")
        gg = g.set_index("backend")
        for b in BACKEND_ORDER:
            if b in gg.index:
                r = gg.loc[b]
                md.append(f"| {b} | {int(r['n'])} | {r['acc_pct']:.1f}% | "
                          f"{r['avg_wall']:.0f} | {r['avg_steps']:.1f} |")

    # ---- transfer gain Δ vs none ----
    md.append("\n## Transfer gain Δ = acc(backend) − acc(none)  (paired, 95% bootstrap CI)\n")
    md.append("| benchmark | agent | backend | Δ (pp) | 95% CI |")
    md.append("|---|---|---|---|---|")
    delta_rows = []
    for (bench, agent), g in df.groupby(["benchmark", "agent"]):
        none_map = {r.problem_id: r.passed for r in g[g.backend == "none"].itertuples()}
        for b in BACKEND_ORDER:
            if b == "none":
                continue
            bmap = {r.problem_id: r.passed for r in g[g.backend == b].itertuples()}
            if not bmap or not none_map:
                continue
            pt, lo, hi = _bootstrap_delta_ci(none_map, bmap)
            md.append(f"| {bench} | {agent} | {b} | {pt*100:+.1f} | "
                      f"[{lo*100:+.1f}, {hi*100:+.1f}] |")
            delta_rows.append({"benchmark": bench, "agent": agent, "backend": b,
                               "delta": pt * 100, "lo": lo * 100, "hi": hi * 100})

    # ---- cost: ingest + read microbench ----
    md.append("\n## Cost per backend\n")
    ingest = {}
    for j in EXP_DIR.glob("ingest_cost_*.json"):
        ingest[j.stem.replace("ingest_cost_", "")] = json.loads(j.read_text())
    try:
        rl = read_latency_microbench()
    except Exception as e:
        rl = pd.DataFrame()
        md.append(f"_(read-latency microbench skipped: {e})_\n")
    md.append("| benchmark | backend | write ms/entry | storage | read ms/query |")
    md.append("|---|---|---|---|---|")
    for bench, costs in ingest.items():
        for b in BACKEND_ORDER:
            if b not in costs:
                continue
            cw = costs[b]
            rd = ""
            if not rl.empty:
                m = rl[(rl.benchmark == bench) & (rl.backend == b)]
                if not m.empty:
                    rd = f"{m.iloc[0]['read_ms']:.2f}"
            sb = cw.get("storage_bytes", 0)
            md.append(f"| {bench} | {b} | {cw.get('avg_write_ms','?')} | "
                      f"{sb/1024:.1f} KB | {rd} |")

    # ---- figures ----
    _fig_accuracy(acc)
    if delta_rows:
        _fig_delta(pd.DataFrame(delta_rows))
    md.append("\n## Figures\n")
    md.append("![accuracy](figs/accuracy.png)\n")
    md.append("![transfer](figs/transfer_delta.png)\n")

    (EXP_DIR / "RESULTS.md").write_text("\n".join(md))
    print("wrote", EXP_DIR / "RESULTS.md")
    print("\n".join(md[:60]))


def _fig_accuracy(acc):
    benches = sorted(acc["benchmark"].unique())
    agents = sorted(acc["agent"].unique())
    fig, axes = plt.subplots(len(benches), len(agents),
                             figsize=(5 * len(agents), 3.5 * len(benches)), squeeze=False)
    for i, bench in enumerate(benches):
        for j, agent in enumerate(agents):
            ax = axes[i][j]
            g = acc[(acc.benchmark == bench) & (acc.agent == agent)].set_index("backend")
            xs = [b for b in BACKEND_ORDER if b in g.index]
            ys = [g.loc[b, "acc_pct"] for b in xs]
            bars = ax.bar(xs, ys, color=["#888"] + ["#3b82f6"] * (len(xs) - 1))
            if "none" in g.index:
                ax.axhline(g.loc["none", "acc_pct"], ls="--", color="#888", lw=1)
            ax.set_title(f"{bench} · {agent}")
            ax.set_ylabel("accuracy %")
            ax.set_ylim(0, 100)
            for bar, y in zip(bars, ys):
                ax.text(bar.get_x() + bar.get_width() / 2, y + 1, f"{y:.0f}", ha="center", fontsize=8)
    fig.tight_layout()
    fig.savefig(FIG_DIR / "accuracy.png", dpi=110)
    plt.close(fig)


def _fig_delta(dd):
    fig, ax = plt.subplots(figsize=(8, 4.5))
    dd = dd.reset_index(drop=True)
    labels = [f"{r.benchmark[:4]}/{r.agent[:3]}/{r.backend}" for r in dd.itertuples()]
    ys = dd["delta"].values
    err = [dd["delta"] - dd["lo"], dd["hi"] - dd["delta"]]
    ax.bar(range(len(dd)), ys, yerr=err, capsize=3,
           color=["#16a34a" if v > 0 else "#dc2626" for v in ys])
    ax.axhline(0, color="k", lw=0.8)
    ax.set_xticks(range(len(dd)))
    ax.set_xticklabels(labels, rotation=60, ha="right", fontsize=7)
    ax.set_ylabel("Δ accuracy vs none (pp)")
    ax.set_title("Transfer gain by backend (95% bootstrap CI)")
    fig.tight_layout()
    fig.savefig(FIG_DIR / "transfer_delta.png", dpi=110)
    plt.close(fig)


if __name__ == "__main__":
    main()
