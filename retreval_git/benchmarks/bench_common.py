"""Shared benchmark utilities for the memory-backend experiment.

- Uniform problem schema across GPQA-Diamond (MCQ) and MATH-500 (free-response)
- Free-response answer extraction/normalization (ported from ValidationTool so the
  harness scores independently of the agent), plus MCQ scoring via mcq_utils
- agent_solve(): run the LangGraphAgent on one problem (never leaking the gold)
- distill_lesson(): one cheap LLM call -> a generalizable, answer-free lesson
"""
from __future__ import annotations

import csv
import os
import re
import sys
from pathlib import Path
from typing import Dict, List, Optional

PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from src.utils.mcq_utils import extract_mc_letter, force_extract_letter  # noqa: E402

MATH_CSV = Path("/workspace/retreval/data/math/math_500_test_with_answers.csv")


# ---------------------------------------------------------------------------
# Dataset loaders -> uniform schema
#   {id, benchmark, question, expected, domain, subject, level, is_mcq}
# ---------------------------------------------------------------------------

def load_gpqa(n: int, start: int = 0) -> List[dict]:
    from benchmarks.run_gpqa import load_gpqa_diamond
    out = []
    for p in load_gpqa_diamond(n=n, start=start):
        out.append({
            "id": p["id"], "benchmark": "gpqa",
            "question": p["full_question"], "expected": p["answer"],
            "domain": (p.get("domain") or "unknown").strip() or "unknown",
            "subject": p.get("subdomain", ""), "level": "", "is_mcq": True,
        })
    return out


def load_math500(n: int, start: int = 0) -> List[dict]:
    if not MATH_CSV.exists():
        raise FileNotFoundError(f"MATH-500 CSV not found at {MATH_CSV}")
    out = []
    with open(MATH_CSV, newline="", encoding="utf-8") as f:
        for i, row in enumerate(csv.DictReader(f)):
            if i < start:
                continue
            if i >= start + n:
                break
            out.append({
                "id": f"math500_{i}", "benchmark": "math500",
                "question": row["Question"], "expected": row["Answer"],
                "domain": (row.get("Subject") or "math").strip() or "math",
                "subject": row.get("Subject", ""), "level": row.get("Level", ""),
                "is_mcq": False,
            })
    return out


def load_problems(benchmark: str, n: int, start: int = 0) -> List[dict]:
    if benchmark == "gpqa":
        return load_gpqa(n, start)
    if benchmark == "math500":
        return load_math500(n, start)
    raise ValueError(f"unknown benchmark {benchmark!r}")


# ---------------------------------------------------------------------------
# Free-response (MATH-500) extraction + matching
# (ported from src/tools/feedback.py ValidationTool so we can score harness-side)
# ---------------------------------------------------------------------------

def _strip_think(text: str) -> str:
    return re.sub(r"<think>.*?</think>", "", text or "", flags=re.DOTALL)


def math_extract(text: str) -> str:
    if not text:
        return ""
    text = _strip_think(text)
    for pat in (r"\\boxed\{([^{}]+(?:\{[^{}]*\}[^{}]*)*)\}",
                r"\\boxed\s*\{([^}]+)\}", r"boxed\s*\{([^}]+)\}"):
        m = re.findall(pat, text)
        if m:
            return m[-1].strip()
    if "####" in text:
        tail = text.split("####")[-1].strip()
        nums = re.findall(r"[-\d\.]+", tail)
        if nums:
            return nums[0].strip()
    for pat in (r"(?:the\s+)?(?:final\s+)?answer\s+is\s*[:\s]*\$?\s*\\?(.+?)(?:\.|$)",
                r"(?:final\s+)?answer\s*[:=]\s*\$?\s*\\?(.+?)(?:\.|$)",
                r"therefore[,\s]+(?:the\s+)?(?:answer\s+is\s+)?\$?\s*\\?(.+?)(?:\.|$)"):
        m = re.search(pat, text, re.IGNORECASE | re.MULTILINE)
        if m:
            a = re.sub(r"^[\*\s\$]+|[\*\s\$]+$", "", m.group(1).strip())
            if a and a not in (".", ",", "-", "*", "**", "$$"):
                return a
    return ""


def math_normalize(answer: str) -> str:
    if not answer:
        return ""
    a = str(answer).strip()
    a = a.replace("\\left", "").replace("\\right", "")
    a = a.replace("\\text{", "").replace("\\mathrm{", "")
    a = re.sub(r"\\frac\s*\{([^{}]+)\}\s*\{([^{}]+)\}", r"(\1)/(\2)", a)
    a = re.sub(r"\\sqrt\s*\{([^{}]+)\}", r"sqrt(\1)", a)
    a = re.sub(r"\\([a-zA-Z]+)", r"\1", a)
    a = a.replace("{", "").replace("}", "")
    a = a.replace("$", "").replace("€", "").replace("£", "")
    a = a.replace(" ", "").lower()
    for suf in ("dollars", "cents", "degrees", "units"):
        if a.endswith(suf):
            a = a[:-len(suf)]
    return a


def _numeric(expr: str) -> Optional[float]:
    try:
        return float(expr)
    except (ValueError, TypeError):
        pass
    try:
        import math as _m
        safe = {"__builtins__": None, "sqrt": _m.sqrt, "pi": _m.pi, "e": _m.e,
                "sin": _m.sin, "cos": _m.cos, "tan": _m.tan, "log": _m.log, "abs": abs}
        return float(eval(expr, safe))  # noqa: S307
    except Exception:
        return None


def math_match(predicted_raw: str, expected: str) -> (bool, str):
    """Return (passed, extracted_prediction). Exact-normalized OR numeric-close.
    (No loose substring match — avoids MATH-500 false positives like '3' in '3/2'.)"""
    pred = math_extract(predicted_raw) or (predicted_raw or "").strip()[:200]
    pn, en = math_normalize(pred), math_normalize(expected)
    if en and pn == en:
        return True, pred
    a, b = _numeric(pn), _numeric(en)
    if a is not None and b is not None and abs(a - b) < 1e-2:
        return True, pred
    return False, pred


def score_problem(problem: dict, raw_output: str, llm=None) -> (bool, str):
    """Dispatch scoring by benchmark type. Returns (passed, predicted)."""
    if problem.get("is_mcq"):
        letter = extract_mc_letter(raw_output)
        if not letter and llm is not None:
            letter = force_extract_letter(llm, raw_output, problem["question"])
        passed = bool(letter) and letter.upper() == str(problem["expected"]).upper()
        return passed, letter
    return math_match(raw_output, problem["expected"])


# ---------------------------------------------------------------------------
# Agent solve (fresh agent per problem; gold never leaked)
# ---------------------------------------------------------------------------

def agent_solve(question: str, problem_id: str, iterations: int = 1,
                verbose: bool = False) -> dict:
    from src.agents.agent_langgraph import LangGraphAgent
    agent = LangGraphAgent(max_loops=iterations, verbose=verbose)
    state = agent.run(problem=question, expected_answer="", problem_id=problem_id or None)
    raw = state.get("final_output", "") or ""
    traces = state.get("react_traces", []) or []
    steps = sum(len(t) for t in traces) if traces else 0
    cost = agent.memory.cost_report() if hasattr(agent.memory, "cost_report") else {}
    return {
        "raw": raw,
        "predicted_answer": state.get("predicted_answer", ""),
        "tools_used": state.get("tools_used", []),
        "steps": steps,
        "cost": cost,
    }


# ---------------------------------------------------------------------------
# Lesson distillation (STUDY phase) — one LLM call, generalizable, answer-free
# ---------------------------------------------------------------------------

_DISTILL_PROMPT = """You just attempted a {domain} problem. The attempt was {outcome}.

PROBLEM:
{question}

SOLVER'S REASONING (excerpt):
{reasoning}

Write ONE generalizable problem-solving lesson for SIMILAR future problems: a
technique, a common pitfall to avoid, or a verification check. Rules:
- Make it transferable — do NOT mention this problem's specific numbers, entities, or final answer.
- One or two sentences, imperative voice.
- Start with "INSIGHT:" if the attempt was correct, or "PITFALL:" if it was incorrect.
"""


def distill_lesson(llm, problem: dict, raw_output: str, passed: bool,
                   predicted: str) -> dict:
    """Produce a lesson record. The 'insight'/'failure'/'success' text is what
    gets ingested into memory; expected/predicted are kept only for analysis."""
    outcome = "CORRECT" if passed else "INCORRECT"
    reasoning = (raw_output or "").strip()[:1200]
    lesson_text = ""
    try:
        prompt = _DISTILL_PROMPT.format(
            domain=problem.get("domain", "general"),
            outcome=outcome, question=problem["question"][:1500], reasoning=reasoning,
        )
        resp = llm._call_api(prompt, max_tokens=160, enable_thinking=False) or ""
        lesson_text = _strip_think(resp).strip()
        lesson_text = re.sub(r"^(INSIGHT|PITFALL)\s*:\s*", "", lesson_text).strip()
        lesson_text = lesson_text.split("\n")[0].strip()[:400]
    except Exception:
        lesson_text = ""
    if not lesson_text:
        # heuristic fallback (no LLM): generic, answer-free
        lesson_text = (f"For {problem.get('domain','this')} problems, decompose into steps "
                       f"and verify each computation before concluding.")
    rec = {
        "problem_id": problem["id"], "benchmark": problem["benchmark"],
        "domain": problem.get("domain", "general"), "subject": problem.get("subject", ""),
        "question": problem["question"][:500], "predicted": predicted,
        "expected": problem["expected"], "is_correct": bool(passed),
        "insight": lesson_text if passed else "",
        "failure": "" if passed else lesson_text,
        "success": lesson_text if passed else "",
        "trace_summary": reasoning[:300],
    }
    return rec


def ingest_lessons(backend, lessons: List[dict]) -> None:
    """Replay distilled lessons into a backend (INGEST phase). Identical input
    across all backends -> isolates retrieval differences."""
    for L in lessons:
        domain = L.get("domain", "general")
        pid = L.get("problem_id", "")
        if L.get("is_correct") and L.get("insight"):
            backend.ingest_entry(L["insight"], "insight", pid, domain)
            if L.get("success"):
                backend.ingest_entry(L["success"], "success", pid, domain)
        elif L.get("failure"):
            backend.ingest_entry(L["failure"], "failure", pid, domain)
    backend.save()
