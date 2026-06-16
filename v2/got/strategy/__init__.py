"""Strategies compose nodes into a plan over the git substrate.
TreeSearch is the ReTreVal-style meta-loop; WorkflowDAG runs a fixed dependency
graph. Both use the same repo + executor + harness underneath."""
from got.strategy.base import RunContext, Strategy, StrategyResult
from got.strategy.tree_search import TreeSearch
from got.strategy.workflow_dag import WorkflowDAG

STRATEGIES = {
    "tree_search": TreeSearch,
    "workflow_dag": WorkflowDAG,
}

__all__ = ["RunContext", "Strategy", "StrategyResult", "TreeSearch",
           "WorkflowDAG", "STRATEGIES"]
