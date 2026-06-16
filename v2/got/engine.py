"""Engine — wires strategy + executor + harness + repo into one run.

    Engine(...).run(problem, config) -> dict summary (+ streams RunEvents)

The result always includes the final git DAG so a caller (CLI or UI) can show the
reasoning as a real branching/merging graph.
"""
from __future__ import annotations

from pathlib import Path
from typing import Any, Callable, Optional

from got.executor.base import Executor
from got.executor.local import LocalThreadExecutor
from got.harness.base import AgentHarness, get_harness
from got.repo import ThoughtRepo
from got.schema import RunEvent
from got.strategy.base import RunContext
from got.strategy import STRATEGIES


class Engine:
    def __init__(self, root_dir: str | Path = "runs",
                 harness: AgentHarness | str = "mock",
                 executor: Executor | None = None,
                 strategy: str = "tree_search"):
        self.root_dir = Path(root_dir)
        self.harness = get_harness(harness) if isinstance(harness, str) else harness
        self.executor = executor or LocalThreadExecutor()
        if strategy not in STRATEGIES:
            raise KeyError(f"unknown strategy {strategy!r}; have {list(STRATEGIES)}")
        self.strategy = STRATEGIES[strategy]()

    def run(self, problem: str, config: dict[str, Any] | None = None,
            problem_id: str | None = None, resume: bool = False,
            on_event: Optional[Callable[[RunEvent], None]] = None) -> dict[str, Any]:
        config = dict(config or {})
        config["problem"] = problem
        pid = problem_id or _slug(problem)
        # git-backed durable resume: reuse already-committed nodes on restart.
        if hasattr(self.executor, "resume"):
            self.executor.resume = resume

        repo = ThoughtRepo(self.root_dir, pid)
        if on_event:
            on_event(RunEvent(kind="phase", message=f"init repo for {pid}"))
        root_sha = repo.init(problem)

        ctx = RunContext(repo=repo, executor=self.executor, harness=self.harness,
                         root_sha=root_sha, config=config, on_event=on_event)
        result = self.strategy.run(ctx)

        if on_event:
            on_event(RunEvent(kind="done",
                              message=f"answer: {result.best_answer[:80]}",
                              sha=result.solution_sha,
                              data={"score": result.best_score}))
        return {
            "problem_id": pid,
            "problem": problem,
            "strategy": self.strategy.name,
            "harness": self.harness.name,
            "executor": self.executor.name,
            "best_answer": result.best_answer,
            "best_score": result.best_score,
            "solution_sha": result.solution_sha,
            "branch": result.branch,
            "n_nodes": len(result.nodes),
            "dag": repo.dag(),
            "extra": result.extra,
            "repo_path": str(repo.root),
        }


def _slug(text: str, n: int = 24) -> str:
    keep = "".join(c if c.isalnum() else "_" for c in text.lower())[:n].strip("_")
    h = abs(hash(text)) % 10000
    return f"{keep or 'problem'}_{h:04d}"
