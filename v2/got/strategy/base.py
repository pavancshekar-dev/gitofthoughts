"""Strategy interface + the context handed to a strategy run."""
from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Callable, Optional, Protocol

from got.executor.base import Executor
from got.harness.base import AgentHarness
from got.repo import ThoughtRepo
from got.schema import Node, RunEvent


@dataclass
class RunContext:
    repo: ThoughtRepo
    executor: Executor
    harness: AgentHarness
    root_sha: str
    config: dict[str, Any] = field(default_factory=dict)
    on_event: Optional[Callable[[RunEvent], None]] = None

    def emit(self, kind: str, message: str, **kw) -> None:
        if self.on_event:
            self.on_event(RunEvent(kind=kind, message=message, **kw))


@dataclass
class StrategyResult:
    best_answer: str
    best_score: float
    solution_sha: Optional[str]
    branch: Optional[str]
    nodes: list[Node] = field(default_factory=list)
    extra: dict[str, Any] = field(default_factory=dict)


class Strategy(Protocol):
    name: str

    def run(self, ctx: RunContext) -> StrategyResult: ...
