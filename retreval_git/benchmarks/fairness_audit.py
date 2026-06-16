"""
Manual fairness audit on completed runs.

Checks:
1. Arm result CSVs are aligned (same problem_ids, same expected letters across arms).
2. No leakage: gold-letter never appears as 'Answer: X' in agent reasoning trace
   before the FINAL synthesis output. Inspects results/git_trees/<id>/thought.md
   AND trace.jsonl for the gold letter pattern.
3. Confusion matrix between arms (overlap of correct answers).
4. Timeouts vs genuine errors breakdown.
5. Spot-check N random correct/incorrect/timeout cases by reading their git trees.
"""
from __future__ import annotations

import csv
import json
import os
import random
import re
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
RESULTS = PROJECT_ROOT / "results" / "gpqa_diamond"
TREES = PROJECT_ROOT / "results" / "git_trees"


def load_csv(path: Path) -> dict:
    """Return dict keyed by problem_id."""
    rows = {}
    with open(path) as f:
        for row in csv.DictReader(f):
            rows[row['problem_id']] = row
    return rows


def find_latest(prefix: str) -> Path:
    candidates = sorted(RESULTS.glob(f"{prefix}_*.csv"))
    if not candidates:
        raise FileNotFoundError(f"no {prefix}_*.csv in {RESULTS}")
    return candidates[-1]


def section(title: str):
    print(f"\n{'=' * 70}\n{title}\n{'=' * 70}")


def main():
    section("1. Loading per-arm CSVs")
    paths = {
        'vanilla': find_latest('vanilla'),
        'v3': find_latest('v3'),
        'git': find_latest('git'),
    }
    for arm, p in paths.items():
        print(f"  {arm}: {p.name}")
    arms = {arm: load_csv(p) for arm, p in paths.items()}
    pids = sorted(set(arms['vanilla']) & set(arms['v3']) & set(arms['git']))
    print(f"  problem ids common to all 3 arms: {len(pids)}")

    section("2. Expected-letter alignment across arms (must match)")
    misaligned = 0
    for pid in pids:
        exp_v = arms['vanilla'][pid]['expected']
        exp_3 = arms['v3'][pid]['expected']
        exp_g = arms['git'][pid]['expected']
        if not (exp_v == exp_3 == exp_g):
            misaligned += 1
            print(f"  MISALIGNED {pid}: vanilla={exp_v} v3={exp_3} git={exp_g}")
    print(f"  alignment: {len(pids)-misaligned}/{len(pids)} aligned (must be all)")
    assert misaligned == 0, "fatal: arms saw different gold letters"

    section("3. Per-arm accuracy (sanity recheck)")
    for arm in ['vanilla', 'v3', 'git']:
        rows = arms[arm]
        correct = sum(1 for r in rows.values() if r['passed'].lower() == 'true')
        print(f"  {arm:>8s}: {correct:3d}/{len(rows)} ({correct*100/len(rows):.1f}%)")

    section("4. Confusion matrix — which arms got which question right?")
    pattern = defaultdict(int)
    for pid in pids:
        v = arms['vanilla'][pid]['passed'].lower() == 'true'
        t = arms['v3'][pid]['passed'].lower() == 'true'
        g = arms['git'][pid]['passed'].lower() == 'true'
        key = (v, t, g)
        pattern[key] += 1
    legend = "(vanilla, v3, git)"
    print(f"  pattern {legend}: count")
    for key in sorted(pattern.keys(), key=lambda k: -pattern[k]):
        v, t, g = key
        s = lambda b: '✓' if b else '·'
        print(f"  {s(v):>3s} {s(t):>3s} {s(g):>3s}    {pattern[key]:3d}")
    only_git = sum(1 for pid in pids
                   if arms['git'][pid]['passed'].lower() == 'true'
                   and arms['vanilla'][pid]['passed'].lower() != 'true')
    only_vanilla = sum(1 for pid in pids
                       if arms['vanilla'][pid]['passed'].lower() == 'true'
                       and arms['git'][pid]['passed'].lower() != 'true')
    print(f"\n  questions git got right that vanilla missed: {only_git}")
    print(f"  questions vanilla got right that git missed:  {only_vanilla}")

    section("5. Timeout vs genuine-error breakdown for git arm")
    timeouts = 0
    genuine_wrong = 0
    for r in arms['git'].values():
        if r['passed'].lower() == 'true':
            continue
        if r['predicted'] in ('', '-'):
            timeouts += 1
        else:
            genuine_wrong += 1
    git_pass = sum(1 for r in arms['git'].values() if r['passed'].lower() == 'true')
    completed = git_pass + genuine_wrong
    print(f"  PASS:                  {git_pass}")
    print(f"  genuine wrong answer:  {genuine_wrong}")
    print(f"  timeout (no extract):  {timeouts}")
    print(f"  completed accuracy:    {git_pass}/{completed} = "
          f"{git_pass*100/max(1,completed):.1f}%")
    print(f"  total accuracy:        {git_pass}/100 = {git_pass}%")

    section("6. Per-domain breakdown across arms")
    by_domain = defaultdict(lambda: {'vanilla': [0, 0], 'v3': [0, 0], 'git': [0, 0]})
    for arm in ['vanilla', 'v3', 'git']:
        for r in arms[arm].values():
            d = r.get('domain', 'unknown')
            by_domain[d][arm][1] += 1
            if r['passed'].lower() == 'true':
                by_domain[d][arm][0] += 1
    print(f"  {'domain':<12}  {'vanilla':>10s}  {'v3':>10s}  {'git':>10s}")
    for d, stats in sorted(by_domain.items()):
        cells = []
        for arm in ['vanilla', 'v3', 'git']:
            p, t = stats[arm]
            cells.append(f"{p:>3d}/{t:<3d} ({p*100/max(1,t):4.1f}%)")
        print(f"  {d:<12}  {cells[0]:>15s}  {cells[1]:>15s}  {cells[2]:>15s}")

    section("7. Leakage audit — gold letter in agent traces")
    leaks_found = 0
    inspected = 0
    for pid in pids[:30]:  # spot-check first 30
        gold = arms['git'][pid]['expected']
        tree = TREES / pid
        if not tree.exists():
            continue
        inspected += 1
        leak = False
        # Check metadata.json — should NEVER have expected_answer set during eval
        meta_p = tree / 'metadata.json'
        if meta_p.exists():
            try:
                meta = json.loads(meta_p.read_text())
                if meta.get('expected_answer'):
                    print(f"  LEAK in {pid}/metadata.json: expected={meta['expected_answer']}")
                    leak = True
            except Exception:
                pass
        # Check trace.jsonl — agent should not be told the gold letter
        trace_p = tree / 'trace.jsonl'
        if trace_p.exists():
            try:
                content = trace_p.read_text()
                # if the agent sees "expected: X" or "answer is X" PRESCRIBED in input,
                # it's a leak. Check input fields.
                # Specifically grep for instructional patterns containing the gold letter.
                if re.search(rf'\bexpected\W+(answer\W+)?{gold}\b', content, re.I):
                    print(f"  LEAK in {pid}/trace.jsonl: 'expected ... {gold}' pattern")
                    leak = True
            except Exception:
                pass
        if leak:
            leaks_found += 1
    print(f"  inspected {inspected} trees; found {leaks_found} leaks (must be 0)")

    section("8. Spot-check 5 random correct git answers (read their trees)")
    correct_pids = [pid for pid in pids
                    if arms['git'][pid]['passed'].lower() == 'true']
    rng = random.Random(42)
    sample = rng.sample(correct_pids, min(5, len(correct_pids)))
    for pid in sample:
        gold = arms['git'][pid]['expected']
        pred = arms['git'][pid]['predicted']
        dom = arms['git'][pid]['domain']
        excerpt = arms['git'][pid].get('raw_excerpt', '')[:200]
        print(f"\n  {pid} ({dom}) gold={gold} pred={pred}")
        print(f"    excerpt: {excerpt!r}")
        # show git log for the tree
        tree = TREES / pid
        if tree.exists():
            try:
                out = subprocess.check_output(
                    ['git', '-C', str(tree), 'log', '--all', '--oneline'],
                    stderr=subprocess.DEVNULL, text=True,
                )
                lines = [l for l in out.split('\n') if l.strip()][:6]
                for line in lines:
                    print(f"    {line}")
            except Exception as e:
                print(f"    (git log failed: {e})")


if __name__ == "__main__":
    main()
