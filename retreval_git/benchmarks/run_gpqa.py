"""
GPQA-Diamond benchmark harness for retreval_git (3-arm comparison).

Arms:
  - vanilla : single direct prompt to the served model + letter extraction
  - v3      : import retreval_v3.run_gpqa.retrevai_no_tools_solve (5-attempt
              self-consistency, no web search). Frozen reference baseline.
  - git     : retreval_git LangGraphAgent (improved) — optionally wrapped in
              self-consistency.

Fairness rules (per user instruction "no reward hacking"):
  - expected_answer is NEVER passed into agent state. Agents run their full
    retry/backtrack budget identically on every question (uniform compute).
  - Gold letter is checked ONLY post-hoc, at the harness layer.
  - Answer-letter shuffle is deterministic per question hash, identical across
    all three arms (so we compare on the same MCQ formatting).
  - Per-question wall-clock timeout is the same across arms.

Output: results/gpqa_diamond/{arm}_{ts}.csv  (streamed) and  .json (summary).
For the git arm, per-row records also include `git_commit_sha` (HEAD of the
problem's reasoning git tree) for post-hoc trace inspection.

CLI:
    python benchmarks/run_gpqa.py --arm vanilla --num 198
    python benchmarks/run_gpqa.py --arm v3 --num 198 --timeout 120
    GPQA_MODE=1 GIT_MEMORY=1 python benchmarks/run_gpqa.py --arm git --num 198
"""
from __future__ import annotations

import argparse
import csv
import hashlib
import importlib.util
import json
import os
import random
import re
import sys
import time
import traceback
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional

# Make retreval_git importable regardless of where this file is run from
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from dotenv import load_dotenv
load_dotenv(PROJECT_ROOT / ".env")

# Defer agent import until needed (slow)
from src.utils.mcq_utils import (
    extract_mc_letter,
    force_extract_letter,
    is_mcq_problem,
    run_with_timeout,
    weighted_vote,
)


RESULTS_DIR = PROJECT_ROOT / "results" / "gpqa_diamond"
RESULTS_DIR.mkdir(parents=True, exist_ok=True)


# ---------------------------------------------------------------------------
# Dataset loading
# ---------------------------------------------------------------------------

def _format_mcq_problem(question: str, options_text: str) -> str:
    return f"{question}\n\nAnswer Choices:\n{options_text}"


def load_gpqa_diamond(n: int = 198, start: int = 0) -> List[dict]:
    """Load GPQA-Diamond (198 questions). Tries Idavidrein/gpqa first, falls
    back to the public ankner/gpqa mirror."""
    from datasets import load_dataset

    token = os.getenv("HF_TOKEN")
    ds = None
    source = ""

    # Primary: public mirror with canonical 4-config layout, diamond=198.
    try:
        print("[load] trying Wanfq/gpqa config=gpqa_diamond ...")
        ds = load_dataset("Wanfq/gpqa", name="gpqa_diamond",
                          split="train", token=token)
        source = "Wanfq/gpqa::gpqa_diamond"
    except Exception as e:
        print(f"[load] Wanfq/gpqa failed: {type(e).__name__}: {e}")

    # Secondary: canonical gated dataset (requires user to have access).
    if ds is None:
        try:
            print("[load] trying Idavidrein/gpqa config=gpqa_diamond ...")
            ds = load_dataset("Idavidrein/gpqa", "gpqa_diamond",
                              split="train", token=token)
            source = "Idavidrein/gpqa::gpqa_diamond"
        except Exception as e:
            print(f"[load] Idavidrein/gpqa failed: {type(e).__name__}: {e}")

    # Fallback: ankner mirror (full GPQA Main, 448 q). Filter via diamond IDs
    # list if present on disk; otherwise abort — running on the wrong subset
    # would silently invalidate the benchmark.
    if ds is None:
        print("[load] falling back to ankner/gpqa ...")
        try:
            ds = load_dataset("ankner/gpqa", split="train", token=token)
            source = "ankner/gpqa (filtered)"
            ids_path = PROJECT_ROOT / "benchmarks" / "gpqa_diamond_ids.json"
            if ids_path.exists():
                diamond_ids = set(json.loads(ids_path.read_text()))
                ds = ds.filter(lambda r: str(r.get('Record ID', '')) in diamond_ids)
                print(f"[load] filtered to {len(ds)} diamond IDs")
            else:
                raise FileNotFoundError(
                    "No gpqa_diamond_ids.json fallback list — refusing to run "
                    "on the full 448-question Main set."
                )
        except Exception as e:
            print(f"[load] fallback also failed: {type(e).__name__}: {e}")
            raise

    print(f"[load] source={source}, total available = {len(ds)}")
    problems: List[dict] = []
    for i, row in enumerate(ds):
        if i < start:
            continue
        if i >= start + n:
            break

        question = row.get('Question') or row.get('question') or ''
        correct = (row.get('Correct Answer') or row.get('correct_answer') or '').strip()
        incorrect = [
            row.get('Incorrect Answer 1') or row.get('incorrect_answer_1', ''),
            row.get('Incorrect Answer 2') or row.get('incorrect_answer_2', ''),
            row.get('Incorrect Answer 3') or row.get('incorrect_answer_3', ''),
        ]
        incorrect = [x.strip() for x in incorrect if x and x.strip()]
        if not question or not correct or len(incorrect) < 3:
            continue

        # Deterministic shuffle by stable question hash. Python's hash() is salted
        # per-process, so we use sha256 of the question text instead.
        all_options = [correct] + incorrect[:3]
        seed = int.from_bytes(
            hashlib.sha256(question.encode('utf-8')).digest()[:4], 'big',
        )
        rng = random.Random(seed)
        rng.shuffle(all_options)

        correct_idx = all_options.index(correct)
        correct_letter = chr(65 + correct_idx)

        option_text = "\n".join(
            f"{chr(65 + j)}. {opt}" for j, opt in enumerate(all_options)
        )

        rid = row.get('Record ID') or row.get('record_id') or f"GPQA_DIAMOND_{i}"
        problems.append({
            'id': str(rid),
            'question': question,
            'options': option_text,
            'answer': correct_letter,
            'correct_text': correct,
            'domain': row.get('High-level domain') or row.get('high_level_domain', ''),
            'subdomain': row.get('Subdomain') or row.get('subdomain', ''),
            'full_question': _format_mcq_problem(question, option_text),
        })

    print(f"[load] yielded {len(problems)} problems (start={start}, n={n})")
    return problems


# ---------------------------------------------------------------------------
# Solver: vanilla
# ---------------------------------------------------------------------------

def vanilla_solve(llm, question: str, domain: str = '') -> str:
    prompt = (
        f"Answer this graduate-level multiple choice question. Think carefully, "
        f"then give ONLY the letter of the correct answer (A, B, C, or D).\n\n"
        f"{question}\n\nAnswer:"
    )
    try:
        resp = llm._call_api(prompt, max_tokens=512, enable_thinking=False)
    except Exception as e:
        return ''
    return force_extract_letter(llm, resp or '', question)


# ---------------------------------------------------------------------------
# Solvers: Experiment B budget-saturating arms (preregistrations/expB @ c782b8bdc)
# Both reuse vanilla_solve UNCHANGED as the sample generator (same prompt,
# extraction, scorer); only the sampling schedule differs.
# ---------------------------------------------------------------------------

def _vllm_token_counters() -> tuple:
    """Server-side token counters from vLLM /metrics (arm-agnostic accounting)."""
    import urllib.request
    base = os.getenv('VLLM_BASE_URL', 'http://localhost:8000/v1').rstrip('/')
    base = base[:-3] if base.endswith('/v1') else base
    pt = gt = 0.0
    try:
        with urllib.request.urlopen(base + '/metrics', timeout=5) as r:
            for line in r.read().decode().splitlines():
                if line.startswith('vllm:prompt_tokens_total'):
                    pt += float(line.rsplit(' ', 1)[-1])
                elif line.startswith('vllm:generation_tokens_total'):
                    gt += float(line.rsplit(' ', 1)[-1])
    except Exception:
        return (0.0, 0.0)
    return (pt, gt)


def budget_sc_solve(llm, question: str, domain: str = '',
                    budget_s: int = 600, fixed_n: int = 0) -> dict:
    """vanilla_budget (fixed_n=0, adaptive) / sc_budget (fixed_n>0).
    Sequential resampling; majority vote; deterministic alphabetical tie-break.
    A sample in flight at the deadline may finish (one-sample grace, audited
    via the wall column)."""
    from collections import Counter
    t0 = time.monotonic()
    letters: List[str] = []
    n = 0
    while True:
        if fixed_n and n >= fixed_n:
            break
        elapsed = time.monotonic() - t0
        if elapsed >= budget_s:
            break
        if not fixed_n and n and elapsed + (elapsed / n) > budget_s:
            break  # expected next sample would overshoot the budget
        out = vanilla_solve(llm, question, domain)
        n += 1
        if out:
            letters.append(out)
    if not letters:
        return {'letter': '', 'n_samples': n, 'votes': {}}
    votes = Counter(letters)
    top = max(votes.values())
    letter = sorted(l for l, c in votes.items() if c == top)[0]
    return {'letter': letter, 'n_samples': n, 'votes': dict(votes)}


def calibrate_sc_n(llm, calib_problems: List[dict], budget_s: int) -> int:
    """Fixed N for sc_budget = floor(budget / median single-sample wall) over
    5 calibration questions OUTSIDE the test set (pre-registered)."""
    times = []
    for p in calib_problems:
        t0 = time.monotonic()
        vanilla_solve(llm, p['full_question'], p.get('domain', ''))
        times.append(time.monotonic() - t0)
    med = sorted(times)[len(times) // 2]
    n = max(1, int(budget_s // max(med, 1e-9)))
    print(f"[calib] single-sample walls={[round(t, 1) for t in times]} "
          f"median={med:.1f}s budget={budget_s}s -> N={n}")
    return n


# ---------------------------------------------------------------------------
# Solver: v3 (5-attempt self-consistency, no search)
# ---------------------------------------------------------------------------

_V3_SOLVER = None  # lazy-loaded


def _load_v3_solver():
    """Import retreval_v3.run_gpqa.retrevai_no_tools_solve via importlib so we
    can keep the module name 'run_gpqa' for both repos without conflict."""
    global _V3_SOLVER
    if _V3_SOLVER is not None:
        return _V3_SOLVER
    v3_path = Path("/workspace/retreval_v3")
    if not v3_path.exists():
        raise RuntimeError(f"retreval_v3 not found at {v3_path}")

    # v3 expects PROJECT_ROOT to be /workspace/retreval_v3 for its sys.path setup
    saved = sys.path[:]
    try:
        sys.path.insert(0, str(v3_path))
        spec = importlib.util.spec_from_file_location(
            "retreval_v3_run_gpqa", v3_path / "run_gpqa.py"
        )
        mod = importlib.util.module_from_spec(spec)
        sys.modules["retreval_v3_run_gpqa"] = mod
        spec.loader.exec_module(mod)  # type: ignore
        _V3_SOLVER = mod.retrevai_no_tools_solve
    finally:
        # Restore — but keep v3 path so the imported solver can resolve its own deps
        sys.path = saved
        sys.path.insert(0, str(v3_path))
    return _V3_SOLVER


def v3_solve(llm, question: str, domain: str = '') -> str:
    solver = _load_v3_solver()
    return solver(llm, question, domain) or ''


# ---------------------------------------------------------------------------
# Solver: retreval_git agent
# ---------------------------------------------------------------------------

def git_agent_solve(llm, question: str, domain: str = '',
                     problem_id: str = '',
                     self_consistency: int = 0,
                     iterations: int = 2,
                     verbose: bool = False) -> dict:
    """Run the retreval_git agent. Returns dict with letter, raw_output, sha.

    For parity with the v3 arm (which has no cross-question state), each call
    constructs a FRESH LangGraphAgent. This prevents inter-question memory
    accumulation from advantaging the git arm.
    """
    if self_consistency and self_consistency > 1:
        from src.agents.self_consistency import solve_with_self_consistency
        letter, records = solve_with_self_consistency(
            problem=question,
            problem_id=problem_id,
            n=self_consistency,
            iterations=iterations,
            verbose=verbose,
        )
        return {
            'letter': letter,
            'raw_output': json.dumps([r.get('predicted_letter','') for r in records]),
            'sha': '',
            'sc_records': records,
        }

    from src.agents.agent_langgraph import LangGraphAgent
    agent = LangGraphAgent(max_loops=iterations, verbose=verbose)
    final_state = agent.run(
        problem=question,
        expected_answer="",   # CRITICAL: never leak gold to the agent
        problem_id=problem_id or None,
    )
    raw = final_state.get('final_output', '') or ''
    letter = extract_mc_letter(raw)
    if not letter:
        # Re-prompt extraction with a tiny LLM call
        letter = force_extract_letter(llm, raw, question)

    sha = ''
    git_tree = getattr(agent, '_git_tree', None)
    if git_tree is not None:
        try:
            sha = str(git_tree._mem.repo.head.commit.hexsha)[:12]
        except Exception:
            sha = ''
    return {'letter': letter, 'raw_output': raw[:500], 'sha': sha}


# ---------------------------------------------------------------------------
# Eval loop
# ---------------------------------------------------------------------------

def run_arm(arm: str, problems: List[dict], timeout: int,
            self_consistency: int = 0, iterations: int = 2,
            verbose: bool = False, sc_fixed_n: int = 0) -> dict:
    # Fairness: when running the git arm, force fresh memory per question so we
    # don't accumulate cross-question insights that vanilla / v3 don't get.
    if arm == 'git':
        os.environ['RETREVAL_FRESH_MEMORY'] = '1'
        os.environ.setdefault('GPQA_MODE', '1')

    from src.clients.llm_client import LLMClient
    llm = LLMClient()

    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    csv_path = RESULTS_DIR / f"{arm}_{ts}.csv"
    json_path = RESULTS_DIR / f"{arm}_{ts}.json"

    fieldnames = [
        'problem_id', 'domain', 'subdomain', 'expected', 'predicted',
        'passed', 'wall_seconds', 'git_sha', 'raw_excerpt',
        'n_samples', 'tokens',   # Exp B additions; blank for legacy arms' old CSVs
    ]
    with open(csv_path, 'w', newline='', encoding='utf-8') as f:
        csv.DictWriter(f, fieldnames=fieldnames).writeheader()

    passed = 0
    domain_stats: Dict[str, Dict[str, int]] = {}
    rows: List[dict] = []
    arm_start = time.monotonic()

    print(f"\n{'=' * 60}")
    print(f"ARM={arm.upper()}   problems={len(problems)}   timeout={timeout}s   "
          f"self_consistency={self_consistency}")
    print(f"{'=' * 60}")

    for i, p in enumerate(problems, 1):
        q_start = time.monotonic()
        q_text = p['full_question']
        domain = p.get('domain', '') or 'unknown'
        sha = ''
        raw_excerpt = ''
        n_samples = ''
        tok0 = _vllm_token_counters()

        try:
            if arm == 'vanilla':
                result, err = run_with_timeout(
                    vanilla_solve, timeout, llm, q_text, domain
                )
                predicted = (result or '').strip()
            elif arm == 'v3':
                result, err = run_with_timeout(
                    v3_solve, timeout, llm, q_text, domain
                )
                predicted = (result or '').strip()
            elif arm == 'git':
                result, err = run_with_timeout(
                    git_agent_solve, timeout, llm, q_text, domain,
                    p['id'], self_consistency, iterations, verbose,
                )
                if isinstance(result, dict):
                    predicted = result.get('letter', '')
                    sha = result.get('sha', '')
                    raw_excerpt = result.get('raw_output', '')[:300]
                else:
                    predicted = ''
            elif arm in ('vanilla_budget', 'sc_budget'):
                fixed_n = sc_fixed_n if arm == 'sc_budget' else 0
                # solver self-limits to `timeout`; +60s outer grace (audited via wall)
                result, err = run_with_timeout(
                    budget_sc_solve, timeout + 60, llm, q_text, domain,
                    timeout, fixed_n,
                )
                if isinstance(result, dict):
                    predicted = result.get('letter', '')
                    n_samples = result.get('n_samples', '')
                    raw_excerpt = json.dumps(result.get('votes', {}))[:300]
                else:
                    predicted = ''
            else:
                raise ValueError(f"unknown arm: {arm}")
        except Exception as e:
            predicted = ''
            err = e
            traceback.print_exc()

        wall = time.monotonic() - q_start

        is_correct = bool(predicted) and predicted.upper() == p['answer'].upper()
        if is_correct:
            passed += 1

        domain_stats.setdefault(domain, {'total': 0, 'passed': 0})
        domain_stats[domain]['total'] += 1
        if is_correct:
            domain_stats[domain]['passed'] += 1

        tok1 = _vllm_token_counters()
        row = {
            'problem_id': p['id'],
            'domain': domain,
            'subdomain': p.get('subdomain', ''),
            'expected': p['answer'],
            'predicted': predicted,
            'passed': is_correct,
            'wall_seconds': round(wall, 2),
            'git_sha': sha,
            'raw_excerpt': raw_excerpt,
            'n_samples': n_samples,
            'tokens': int((tok1[0] - tok0[0]) + (tok1[1] - tok0[1])) if tok1 != (0.0, 0.0) else '',
        }
        rows.append(row)
        with open(csv_path, 'a', newline='', encoding='utf-8') as f:
            csv.DictWriter(f, fieldnames=fieldnames).writerow(row)

        status = "PASS" if is_correct else "FAIL"
        running_acc = passed / i * 100
        print(f"  [{i:3d}/{len(problems)}] {status} pred={predicted or '-':>2} "
              f"exp={p['answer']} dom={domain[:8]:>8} {wall:5.1f}s | "
              f"{passed}/{i} ({running_acc:5.1f}%)")

    arm_wall = time.monotonic() - arm_start
    accuracy = passed / len(problems) * 100 if problems else 0.0

    summary = {
        'arm': arm,
        'timestamp': ts,
        'num_problems': len(problems),
        'passed': passed,
        'accuracy_pct': round(accuracy, 2),
        'wall_seconds_total': round(arm_wall, 1),
        'wall_seconds_avg': round(arm_wall / max(1, len(problems)), 2),
        'timeout_per_question': timeout,
        'self_consistency': self_consistency,
        'sc_fixed_n': sc_fixed_n,
        'iterations': iterations,
        'domain_breakdown': {
            d: {
                **s,
                'accuracy_pct': round(s['passed'] / s['total'] * 100, 2)
                                 if s['total'] else 0,
            }
            for d, s in sorted(domain_stats.items())
        },
        'csv_path': str(csv_path),
        'env': {
            'LLM_PROVIDER': os.getenv('LLM_PROVIDER', ''),
            'VLLM_MODEL': os.getenv('VLLM_MODEL', ''),
            'VLLM_BASE_URL': os.getenv('VLLM_BASE_URL', ''),
            'GPQA_MODE': os.getenv('GPQA_MODE', ''),
            'GIT_MEMORY': os.getenv('GIT_MEMORY', ''),
            'MAX_FEEDBACK_LOOPS': os.getenv('MAX_FEEDBACK_LOOPS', ''),
            'REACT_MAX_STEPS': os.getenv('REACT_MAX_STEPS', ''),
            'TEMPERATURE': os.getenv('TEMPERATURE', ''),
        },
    }
    json_path.write_text(json.dumps(summary, indent=2))

    print(f"\n{arm.upper()} FINAL: {passed}/{len(problems)} = {accuracy:.2f}%   "
          f"({arm_wall:.0f}s total, {arm_wall/max(1,len(problems)):.1f}s/q avg)")
    for d, s in sorted(domain_stats.items()):
        r = s['passed'] / s['total'] * 100 if s['total'] else 0
        print(f"  {d:>15s}: {s['passed']:3d}/{s['total']:3d} ({r:5.1f}%)")
    print(f"  CSV: {csv_path}")
    print(f"  JSON: {json_path}")

    return summary


# ---------------------------------------------------------------------------
# Fairness audit (read-only sanity check)
# ---------------------------------------------------------------------------

def audit_no_leakage(arm: str, problems: List[dict]) -> int:
    """Best-effort grep over per-problem git trees for the gold letter
    appearing in reasoning text. Returns count of suspicious matches.

    Gold leakage would manifest as the agent's reasoning text containing
    'Answer: X' or '\\boxed{X}' BEFORE the agent has reached a conclusion,
    where X is the gold letter. We can't perfectly detect this — but a
    sanity check on the trees confirms expected_answer was not piped in.
    """
    if arm != 'git':
        return 0
    git_trees = PROJECT_ROOT / "results" / "git_trees"
    if not git_trees.exists():
        return 0
    # Just look in metadata.json to confirm expected_answer is not stored
    suspicious = 0
    for p in problems[:10]:
        meta = git_trees / p['id'] / "metadata.json"
        if not meta.exists():
            continue
        try:
            data = json.loads(meta.read_text())
            if 'expected_answer' in data and data['expected_answer']:
                suspicious += 1
                print(f"[audit] LEAKAGE? {p['id']} stored expected_answer="
                      f"{data['expected_answer']}")
        except Exception:
            pass
    return suspicious


# ---------------------------------------------------------------------------
# CLI
# ---------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser()
    parser.add_argument('--arm', choices=['vanilla', 'v3', 'git', 'all',
                                          'vanilla_budget', 'sc_budget'],
                        default='vanilla')
    parser.add_argument('--sc-n', type=int, default=0,
                        help='sc_budget fixed N; 0 = calibrate on 5 questions '
                             'AFTER the test slice (indices [start+num, start+num+5)).')
    parser.add_argument('--num', type=int, default=198)
    parser.add_argument('--start', type=int, default=0)
    parser.add_argument('--timeout', type=int, default=420)
    parser.add_argument('--self-consistency', type=int, default=0,
                        help='If >1, run git arm N times and majority-vote.')
    parser.add_argument('--iterations', type=int, default=2,
                        help='Agent inner loop iterations (max_loops).')
    parser.add_argument('--verbose', action='store_true')
    args = parser.parse_args()

    problems = load_gpqa_diamond(n=args.num, start=args.start)
    if not problems:
        print("[fatal] no problems loaded")
        sys.exit(1)

    arms = ['vanilla', 'v3', 'git'] if args.arm == 'all' else [args.arm]
    sc_fixed_n = args.sc_n
    if 'sc_budget' in arms and sc_fixed_n == 0:
        calib = load_gpqa_diamond(n=args.num + 5, start=args.start)[args.num:]
        if len(calib) < 5:
            print("[fatal] not enough questions beyond the test slice to calibrate")
            sys.exit(1)
        from src.clients.llm_client import LLMClient
        sc_fixed_n = calibrate_sc_n(LLMClient(), calib, args.timeout)
    summaries = []
    for arm in arms:
        s = run_arm(
            arm, problems, args.timeout,
            self_consistency=args.self_consistency,
            iterations=args.iterations,
            verbose=args.verbose,
            sc_fixed_n=sc_fixed_n,
        )
        summaries.append(s)
        leak = audit_no_leakage(arm, problems)
        if leak > 0:
            print(f"[audit] WARNING: {leak} suspicious leakage signs in {arm} arm")

    if len(summaries) > 1:
        print("\n=== ARM COMPARISON ===")
        for s in summaries:
            print(f"  {s['arm']:>8s}: {s['accuracy_pct']:5.2f}%  "
                  f"({s['passed']}/{s['num_problems']})  "
                  f"avg {s['wall_seconds_avg']}s/q")


if __name__ == "__main__":
    main()
