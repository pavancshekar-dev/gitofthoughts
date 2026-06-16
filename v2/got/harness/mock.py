"""A deterministic, offline harness — used by tests and the zero-config UI demo.

It "solves" a task by writing an answer file into the worktree and returning a
reproducible score. Scores vary by the node's ``angle`` so tree search has a real
gradient to climb; if a gold answer is supplied it rewards the matching angle.
"""
from __future__ import annotations

import hashlib
import re
from pathlib import Path

from got.harness.base import AgentHarness
from got.schema import NodeResult, NodeTask


def _seed(*parts: str) -> float:
    h = hashlib.sha256("|".join(parts).encode()).hexdigest()
    return int(h[:8], 16) / 0xFFFFFFFF


class MockHarness:
    name = "mock"
    auto_commits = False
    available = True

    def run(self, task: NodeTask, workdir: Path) -> NodeResult:
        angle = str(task.extra.get("angle", task.input.get("angle", "")))
        gold = task.extra.get("gold") or task.input.get("gold")

        # Try a trivial arithmetic solve so the demo looks alive on "2+3"-style prompts.
        answer = self._maybe_arithmetic(task.prompt)
        if answer is None:
            answer = angle or f"candidate-{_seed(task.prompt, angle):.3f}"

        if gold is not None:
            correct = str(answer).strip() == str(gold).strip() or str(gold) in str(angle)
            score = 0.95 if correct else 0.25 + 0.4 * _seed(task.prompt, angle)
        else:
            # no gold: deterministic pseudo-quality, biased by angle so one wins
            score = round(0.4 + 0.55 * _seed(task.prompt, angle), 4)

        text = (
            f"## Reasoning ({self.name})\n\n"
            f"Problem: {task.prompt}\n\n"
            f"Angle: {angle or 'direct'}\n\n"
            f"I conclude the answer is **{answer}** (confidence {score:.2f})."
        )
        (workdir / "answer.md").write_text(text + "\n")
        return NodeResult(
            ok=True,
            text=text,
            structured={"answer": str(answer), "angle": angle},
            score=score,
            scores={"local": score, "confidence": round(score, 4)},
            changed_files=["answer.md"],
            harness=self.name,
        )

    @staticmethod
    def _maybe_arithmetic(prompt: str) -> str | None:
        m = re.search(r"(-?\d+(?:\.\d+)?)\s*([+\-*/])\s*(-?\d+(?:\.\d+)?)", prompt)
        if not m:
            return None
        a, op, b = float(m.group(1)), m.group(2), float(m.group(3))
        try:
            val = {"+": a + b, "-": a - b, "*": a * b,
                   "/": a / b if b else float("nan")}[op]
        except ZeroDivisionError:
            return None
        return str(int(val)) if val == int(val) else str(val)
