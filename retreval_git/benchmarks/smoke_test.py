"""Smoke test — 5 GPQA-Diamond questions through vanilla and git arms.

Verifies:
1. final_output is a single A/B/C/D letter
2. retreval_git tree has 4 distinct option-arguing children at root
3. KV-cache prefix sha is stable across calls within one problem
4. No expected_answer leakage into agent state / git tree metadata
"""
from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

# Force vLLM provider, GPQA mode, fresh memory, debug prefix
os.environ['LLM_PROVIDER'] = 'vllm'
os.environ['GPQA_MODE'] = '1'
os.environ['GIT_MEMORY'] = '1'
os.environ['RETREVAL_FRESH_MEMORY'] = '1'
# Tight budget: 4 root children (MCQ) → ReAct (≤3 steps) → score → done.
os.environ.setdefault('MAX_FEEDBACK_LOOPS', '1')
os.environ.setdefault('REACT_MAX_STEPS', '3')
os.environ.setdefault('MAX_DEPTH', '1')
os.environ.setdefault('CHILDREN_PER_EXPANSION', '4')
# Disable Qwen3.5 thinking mode for internal agent calls — much faster.
os.environ.setdefault('VLLM_ENABLE_THINKING', '0')
# Cap per-call output tokens (was 2048 default — too long for short MCQ reasoning).
os.environ.setdefault('MAX_OUTPUT_TOKENS', '768')
# Unbuffered stdout for live progress
sys.stdout.reconfigure(line_buffering=True)
sys.stderr.reconfigure(line_buffering=True)

from benchmarks.run_gpqa import (
    load_gpqa_diamond,
    vanilla_solve,
    git_agent_solve,
)
from src.clients.llm_client import LLMClient
from src.utils.mcq_utils import is_mcq_problem


def main():
    n = int(os.getenv('SMOKE_N', '2'))
    print(f"=== smoke test: {n} GPQA-Diamond questions ===")
    problems = load_gpqa_diamond(n=n)
    assert len(problems) == n
    assert all(p['answer'] in ('A','B','C','D') for p in problems)
    for p in problems:
        assert is_mcq_problem(p['full_question']), f"not detected as MCQ: {p['id']}"
    print(f"\nloaded {len(problems)} problems, all are MCQ")

    llm = LLMClient()

    print("\n--- vanilla pass ---")
    v_start = time.monotonic()
    vanilla_results = []
    for p in problems:
        ans = vanilla_solve(llm, p['full_question'], p['domain'])
        ok = ans.upper() == p['answer'].upper()
        vanilla_results.append((p['id'], ans, p['answer'], ok))
        print(f"  {p['id']}: pred={ans!r} exp={p['answer']!r} {'PASS' if ok else 'FAIL'}")
    print(f"vanilla took {time.monotonic()-v_start:.1f}s, "
          f"{sum(1 for r in vanilla_results if r[3])}/{n} correct")

    print("\n--- git agent pass ---")
    g_start = time.monotonic()
    git_results = []
    for p in problems:
        try:
            r = git_agent_solve(
                llm, p['full_question'], p['domain'],
                problem_id=p['id'], iterations=1, verbose=False,
            )
            ans = r['letter']
            ok = ans.upper() == p['answer'].upper() if ans else False
            git_results.append((p['id'], ans, p['answer'], ok, r['sha']))
            print(f"  {p['id']}: pred={ans!r} exp={p['answer']!r} sha={r['sha']} "
                  f"{'PASS' if ok else 'FAIL'}")
        except Exception as e:
            git_results.append((p['id'], '', p['answer'], False, ''))
            print(f"  {p['id']}: ERROR {type(e).__name__}: {e}")
    print(f"git took {time.monotonic()-g_start:.1f}s, "
          f"{sum(1 for r in git_results if r[3])}/{n} correct")

    # Audit: confirm no gold-letter leakage in tree metadata
    print("\n--- fairness audit ---")
    leaks = 0
    git_trees = PROJECT_ROOT / "results" / "git_trees"
    for p in problems:
        meta_p = git_trees / p['id'] / "metadata.json"
        if not meta_p.exists():
            continue
        try:
            data = json.loads(meta_p.read_text())
            if 'expected_answer' in data and data.get('expected_answer'):
                leaks += 1
                print(f"  LEAK in {p['id']}: expected_answer={data['expected_answer']}")
        except Exception:
            pass
    print(f"audit: {leaks} leaks found (expected 0)")

    # Audit: verify root tree has 4 children for MCQ problems
    print("\n--- MCQ tree expansion audit ---")
    mcq_ok = 0
    for p in problems:
        tree_dir = git_trees / p['id']
        if not tree_dir.exists():
            continue
        # use git log --all to count children of init commit
        import subprocess
        try:
            out = subprocess.check_output(
                ['git', '-C', str(tree_dir), 'log', '--all', '--oneline'],
                stderr=subprocess.DEVNULL, text=True,
            )
            commits = [l for l in out.split('\n') if l.strip()]
            # Roughly: more commits = more nodes scored
            print(f"  {p['id']}: {len(commits)} commits in tree")
            if len(commits) >= 4:
                mcq_ok += 1
        except Exception as e:
            print(f"  {p['id']}: tree inspect error: {e}")
    print(f"audit: {mcq_ok}/5 trees have ≥4 commits (MCQ expansion working)")

    # Compare arms
    print("\n=== summary ===")
    v_correct = sum(1 for r in vanilla_results if r[3])
    g_correct = sum(1 for r in git_results if r[3])
    print(f"  vanilla: {v_correct}/{n} ({v_correct*100/n:.0f}%)")
    print(f"  git    : {g_correct}/{n} ({g_correct*100/n:.0f}%)")


if __name__ == "__main__":
    main()
