"""Workflow — binds a State type to a composed Pattern/Agent tree and runs it durably.
Static analysis runs at construction (fail fast, before any LLM call): every agent must
operate on the workflow's State type, every written field must exist on that State, and
Parallel write-sets must be disjoint (enforced in Parallel.__init__).
"""
from __future__ import annotations

from typing import Callable, Optional

from orchestra.agent import Agent
from orchestra.runtime import DurabilityRuntime, LocalCheckpointRuntime, RunContext
from orchestra.state import Ledger, State


def _walk(node):
    yield node
    for c in getattr(node, "children", []) or []:
        yield from _walk(c)
    if hasattr(node, "producer"):
        yield from _walk(node.producer)
        yield from _walk(node.critic)


class Workflow:
    def __init__(self, state: type, pattern, runtime: Optional[DurabilityRuntime] = None):
        if not (isinstance(state, type) and issubclass(state, State)):
            raise TypeError("Workflow `state` must be a State subclass")
        self.state_type = state
        self.pattern = pattern
        self.runtime = runtime or LocalCheckpointRuntime()
        self._static_check()
        self.ledger: Optional[Ledger] = None

    def _static_check(self) -> None:
        errs: list[str] = []
        fields = set(self.state_type.model_fields)
        for node in _walk(self.pattern):
            if isinstance(node, Agent):
                if not issubclass(self.state_type, node.input_schema):
                    errs.append(f"agent '{node.name}': input_schema {node.input_schema.__name__} "
                                f"is not a supertype of workflow state {self.state_type.__name__}")
                bad = node.write_set() - fields
                if bad:
                    errs.append(f"agent '{node.name}': writes unknown state fields {sorted(bad)}")
        if errs:
            raise TypeError("Workflow static analysis failed:\n  - " + "\n  - ".join(errs))

    async def run(self, initial: State, on_event: Optional[Callable] = None) -> State:
        if not isinstance(initial, self.state_type):
            raise TypeError(f"initial state must be {self.state_type.__name__}")
        self.ledger = Ledger(initial)
        ctx = RunContext(self.ledger, self.runtime, "root", on_event)
        return await self.pattern.run(initial, ctx)
