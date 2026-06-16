"""vanilla_memory — a minimal single-shot solver that consumes a MemoryBackend.

This exists to show the MemoryBackend abstraction is agent-agnostic: it is NOT
the LangGraph tree agent, just one prompt that injects retrieved prior lessons.
Used as an extra, cheap eval arm (1 LLM call/problem) that isolates the pure
retrieval benefit from the heavy tree/ReAct machinery.
"""
from __future__ import annotations

from typing import Optional


def vanilla_memory_solve(llm, backend, problem: dict, max_tokens: int = 1024) -> str:
    prior = ""
    if backend is not None:
        try:
            prior = backend.get_relevant(
                problem["question"], max_entries=3,
                domain_filter=problem.get("domain"),
            ) or ""
        except Exception:
            prior = ""
    mem_block = (f"Relevant lessons learned from prior problems:\n{prior}\n\n"
                 if prior.strip() else "")

    if problem.get("is_mcq"):
        instr = ("Think briefly, then on the final line give ONLY the letter of the "
                 "correct answer as 'Answer: X' (X is A, B, C, or D).")
    else:
        instr = "Show concise reasoning, then put your final answer in \\boxed{}."

    prompt = f"{mem_block}Solve this problem.\n\n{problem['question']}\n\n{instr}"
    try:
        return llm._call_api(prompt, max_tokens=max_tokens, enable_thinking=False) or ""
    except Exception:
        return ""
