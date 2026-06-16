"""Agent Orchestra — a typed, durable, composable orchestration layer for AI agents.

Not another agent framework: a typed coordination layer between existing agents.
Durability via a pluggable runtime (LocalCheckpointRuntime; Hatchet adapter stubbed),
typed state via Pydantic deltas on an append-only ledger, composable patterns that share
the Agent protocol (Composite). The glue, not the foundations.
"""
from orchestra.state import State, Delta, Ledger, CompositeDelta, merge_deltas
from orchestra.context import ContextStrategy
from orchestra.agent import Agent
from orchestra.patterns import Sequential, Parallel, IterativeRefinement, Node
from orchestra.workflow import Workflow
from orchestra.runtime import (
    RunContext, DurabilityRuntime, LocalCheckpointRuntime, HatchetRuntime,
)
from orchestra import backends

__version__ = "0.1.0"
__all__ = [
    "State", "Delta", "Ledger", "CompositeDelta", "merge_deltas",
    "ContextStrategy", "Agent", "Workflow", "Node",
    "Sequential", "Parallel", "IterativeRefinement",
    "RunContext", "DurabilityRuntime", "LocalCheckpointRuntime", "HatchetRuntime",
    "backends",
]
