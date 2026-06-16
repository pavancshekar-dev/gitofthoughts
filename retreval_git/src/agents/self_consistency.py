"""
Self-consistency wrapper for the LangGraph agent.

Runs the agent N times at different sampling temperatures and returns the
majority-voted MCQ letter. Cheaper than running N independent full agents
because each call uses the same prefix-cached problem context.

Usage:
    from src.agents.self_consistency import solve_with_self_consistency
    letter = solve_with_self_consistency(
        problem="...question with A/B/C/D...",
        problem_id="GPQA_42",
        n=3,
        temps=(0.3, 0.5, 0.7),
        iterations=2,
    )
"""
from __future__ import annotations

import os
from typing import List, Optional, Sequence, Tuple

from src.agents.agent_langgraph import run_agent
from src.utils.mcq_utils import extract_mc_letter, weighted_vote


def solve_with_self_consistency(
    problem: str,
    problem_id: Optional[str] = None,
    n: int = 3,
    temps: Sequence[float] = (0.3, 0.5, 0.7),
    iterations: int = 2,
    verbose: bool = False,
    weights: Optional[Sequence[float]] = None,
) -> Tuple[str, List[dict]]:
    """Run the agent N times, return (majority_letter, per_run_records).

    Per-run record keys: temperature, predicted_letter, raw_final_output,
    feedback_loops, total_backtracks, problem_id (suffix-tagged).

    `temps[i]` overrides `os.environ['TEMPERATURE']` for run i. We restore the
    original after each run.
    """
    if n <= 0:
        return '', []
    if len(temps) < n:
        temps = list(temps) + [temps[-1]] * (n - len(temps))
    weights_list = list(weights) if weights else [1.0] * n

    original_temp = os.environ.get('TEMPERATURE')
    letters: List[str] = []
    records: List[dict] = []

    try:
        for i in range(n):
            os.environ['TEMPERATURE'] = str(temps[i])
            pid = f"{problem_id}_sc{i}" if problem_id else None
            try:
                result = run_agent(
                    problem=problem,
                    expected_answer="",  # CRITICAL: never leak gold to the agent.
                    problem_id=pid,
                    iterations=iterations,
                    verbose=verbose,
                )
                final_out = result.get('final_output', '')
                letter = extract_mc_letter(final_out) or extract_mc_letter(
                    result.get('predicted_answer', '')
                )
            except Exception as e:
                letter = ''
                final_out = f"<error: {type(e).__name__}: {e}>"
                result = {}

            letters.append(letter)
            records.append({
                'run_index': i,
                'temperature': temps[i],
                'predicted_letter': letter,
                'raw_final_output': final_out[:500],
                'feedback_loops': result.get('feedback_loops', 0),
                'total_backtracks': result.get('total_backtracks', 0),
                'problem_id': pid,
            })
    finally:
        # Restore TEMPERATURE in env
        if original_temp is None:
            os.environ.pop('TEMPERATURE', None)
        else:
            os.environ['TEMPERATURE'] = original_temp

    voted = weighted_vote(letters, weights_list)
    return voted, records
