"""
GitReasoningTree — thin wrapper over GitMemory for tree-specific operations.

Phase 1: Called after each node is scored (hook in ScoringTool + FeedbackLoopController).
Phase 2 (future): Replace state['tree'] dict entirely with git operations.
"""
from __future__ import annotations

from typing import List, Optional


class GitReasoningTree:
    """
    Tracks each scored reasoning node as a git commit.
    Held by LangGraphAgent as self._git_tree (set per problem in run()).
    """

    def __init__(self, repo_dir: str, problem_id: str):
        from src.utils.git_memory import GitMemory
        self._mem = GitMemory(repo_dir=repo_dir, problem_id=problem_id)
        self.problem_id = problem_id
        self._node_sha: dict = {}  # node_id -> commit SHA

    # ------------------------------------------------------------------
    # Core hook: called by ScoringTool after each node is scored
    # ------------------------------------------------------------------

    def commit_node(self, node: dict, react_traces: list, scores: dict) -> str:
        """Commit a scored node. Returns commit SHA."""
        sha = self._mem.commit_node(node, react_traces, scores)
        node_id = node.get('id', 'unknown')
        if sha:
            self._node_sha[node_id] = sha
        return sha

    # ------------------------------------------------------------------
    # Tagging: called by FeedbackLoopController
    # ------------------------------------------------------------------

    def tag_node(self, node_id: str, tag: str) -> None:
        """Tag a node: 'success', 'failed', or 'best'."""
        self._mem.tag_node(node_id, tag)

    # ------------------------------------------------------------------
    # Visualization helpers
    # ------------------------------------------------------------------

    def get_exploration_history(self) -> str:
        """git log --graph --oneline for debugging."""
        return self._mem.get_exploration_history()

    def get_failed_branches(self) -> List[str]:
        """Return node IDs tagged as failed."""
        try:
            return [
                t.name[len('failed_'):]
                for t in self._mem.repo.tags
                if t.name.startswith('failed_')
            ]
        except Exception:
            return []

    def get_success_branches(self) -> List[str]:
        """Return node IDs tagged as success."""
        try:
            return [
                t.name[len('success_'):]
                for t in self._mem.repo.tags
                if t.name.startswith('success_')
            ]
        except Exception:
            return []

    def export_tree_as_dot(self) -> str:
        """Export reasoning tree as graphviz dot format."""
        return self._mem.export_tree_as_dot()

    # ------------------------------------------------------------------
    # Cross-session memory delegation
    # ------------------------------------------------------------------

    def get_summary(self) -> str:
        return self._mem.get_summary()

    def get_relevant(self, query: str, domain: Optional[str] = None) -> str:
        return self._mem.get_relevant(query, domain)
