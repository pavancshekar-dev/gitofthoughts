"""
Multiple-choice question (MCQ) utilities for benchmark evaluation.

Self-contained — ported from retreval_v3/run_gpqa.py so retreval_git has no
runtime dependency on the v3 directory.

Public API:
- is_mcq_problem(text)              — heuristic: does the problem look like A/B/C/D MCQ?
- extract_mc_letter(response)       — extract A/B/C/D from a model response.
- force_extract_letter(llm, ...)    — extract or re-prompt the LLM for a letter.
- run_with_timeout(fn, sec, *args)  — thread + ctypes timeout (signal-safe with vLLM HTTP).
- weighted_vote(answers, weights)   — weighted majority vote.
"""
from __future__ import annotations

import ctypes
import re
import threading
from typing import Any, Callable, List, Optional, Tuple


class TimeoutError(Exception):
    pass


# ---------------------------------------------------------------------------
# MCQ detection
# ---------------------------------------------------------------------------

_MCQ_OPTION_LINE = re.compile(r'(?m)^\s*[A-D][\.\):]\s+\S')


def is_mcq_problem(text: str) -> bool:
    """Heuristic: text contains 'Answer Choices:' OR has at least 3 of A/B/C/D as
    line-leading option markers (`A.`, `B)`, `C:`)."""
    if not text:
        return False
    if 'Answer Choices' in text or 'answer choices' in text.lower():
        return True
    matches = _MCQ_OPTION_LINE.findall(text)
    return len(matches) >= 3


# ---------------------------------------------------------------------------
# Letter extraction
# ---------------------------------------------------------------------------

def extract_mc_letter(response: str) -> str:
    """Extract A/B/C/D from a model response. Returns '' if no letter found.

    Strategies (in priority order):
      1. 'Answer: X' at line start
      2. 'the answer is X' / 'answer is (X)'
      3. 'correct answer/option is X'
      4. Standalone single letter (e.g. 'A.' alone on a line)
      5. Short response (<=5 chars) containing a letter
      6. Letter at end of text
    """
    if not response:
        return ''
    if 'Unable to generate' in response or 'Connection error' in response:
        return ''
    response = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL).strip()
    response = re.sub(r'\*\*([^*]+)\*\*', r'\1', response)

    m = re.search(r'^Answer:\s*\(?([A-D])\)?', response, re.MULTILINE)
    if m:
        return m.group(1).upper()

    m = re.search(r'answer\s+is\s*[:\s]*\(?([A-D])\)?', response, re.IGNORECASE)
    if m:
        return m.group(1).upper()

    m = re.search(r'correct\s+(?:answer|option)\s+is\s*[:\s]*\(?([A-D])\)?', response, re.IGNORECASE)
    if m:
        return m.group(1).upper()

    m = re.match(r'^\(?([A-D])\)?\.?\s*$', response.strip())
    if m:
        return m.group(1).upper()

    if len(response.strip()) <= 5:
        m = re.search(r'([A-D])', response)
        if m:
            return m.group(1).upper()

    m = re.search(r'\b([A-D])\s*\.?\s*$', response.strip(), re.MULTILINE)
    if m:
        return m.group(1).upper()

    # FINISH("X") or Finish[X] from ReAct
    m = re.search(r'(?:FINISH|Finish)\s*[\[\(]\s*["\']?\(?([A-D])\)?["\']?\s*[\]\)]', response)
    if m:
        return m.group(1).upper()

    # \boxed{X}
    m = re.search(r'\\boxed\{\s*\(?([A-D])\)?\s*\}', response)
    if m:
        return m.group(1).upper()

    return ''


def force_extract_letter(llm, response: str, question: str,
                          max_tokens: int = 5) -> str:
    """Extract A/B/C/D from `response`. If extraction fails, re-prompt the LLM
    for a letter-only answer. `llm` must expose `_call_api(prompt, max_tokens=...,
    enable_thinking=..., temperature=...)`.

    Returns '' if both extraction and re-prompt fail.
    """
    if not response:
        return ''
    response = re.sub(r'<think>.*?</think>', '', response, flags=re.DOTALL).strip()
    letter = extract_mc_letter(response)
    if letter:
        return letter
    try:
        forced = llm._call_api(
            f"Based on your analysis of this question:\n{question[:300]}\n\n"
            f"Your response was:\n{response[:500]}\n\n"
            f"What is your final answer? Reply with ONLY a single letter: A, B, C, or D.",
            max_tokens=max_tokens, enable_thinking=False, temperature=0.0,
        )
    except Exception:
        forced = ''
    return extract_mc_letter(forced or '')


# ---------------------------------------------------------------------------
# Timeout (signal-free; works inside vLLM HTTP calls that block signals)
# ---------------------------------------------------------------------------

def run_with_timeout(func: Callable, timeout_sec: float, *args, **kwargs) -> Tuple[Any, Optional[Exception]]:
    """Run `func(*args, **kwargs)` with a wall-clock timeout. Returns (result, error).

    On timeout: result=None, error=TimeoutError. Tries to async-raise into the
    worker thread to free the GIL, but this is best-effort — daemon=True ensures
    the thread cannot block process exit.
    """
    result_container: list = [None]
    error_container: list = [None]

    def target():
        try:
            result_container[0] = func(*args, **kwargs)
        except Exception as e:
            error_container[0] = e

    thread = threading.Thread(target=target, daemon=True)
    thread.start()
    thread.join(timeout=timeout_sec)

    if thread.is_alive():
        try:
            ctypes.pythonapi.PyThreadState_SetAsyncExc(
                ctypes.c_ulong(thread.ident), ctypes.py_object(TimeoutError),
            )
        except Exception:
            pass
        return None, TimeoutError(f"Timed out after {timeout_sec}s")

    if error_container[0] is not None:
        return None, error_container[0]
    return result_container[0], None


# ---------------------------------------------------------------------------
# Voting
# ---------------------------------------------------------------------------

def weighted_vote(answers: List[str], weights: Optional[List[float]] = None) -> str:
    """Return the answer with the highest summed weight. Ties broken by first
    occurrence order."""
    if not answers:
        return ''
    if len(answers) == 1:
        return answers[0]
    if weights is None:
        weights = [1.0] * len(answers)
    score: dict = {}
    for a, w in zip(answers, weights):
        if not a:
            continue
        score[a] = score.get(a, 0.0) + float(w)
    if not score:
        return ''
    return max(score, key=score.get)
