"""GitOfThoughts — a git-native, agent-agnostic, durable reasoning substrate.

Layers (bottom to top):
  - repo.ThoughtRepo      : git is the only state store. node = commit (real parents),
                            exploration path = branch, parallel try = worktree,
                            composition = merge, scores/status = notes + tags + trailers.
  - harness.AgentHarness  : a node's work is delegated to ANY coding agent.
  - executor.Executor     : runs nodes (LocalThreadExecutor = real concurrent worktrees;
                            HatchetExecutor = durable).
  - strategy.Strategy     : composes nodes into a plan (TreeSearch / WorkflowDAG / ...).
  - engine.Engine         : ties strategy + executor + repo together and emits events.
"""

from got.schema import Node, NodeTask, NodeResult, MergeResult, MemoryHit, RunEvent

__all__ = [
    "Node",
    "NodeTask",
    "NodeResult",
    "MergeResult",
    "MemoryHit",
    "RunEvent",
]
