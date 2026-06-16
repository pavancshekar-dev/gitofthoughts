"""Executor interface + the shared per-node lifecycle.

The lifecycle (branch -> worktree -> run agent -> commit -> cleanup) is identical
across backends; only *how nodes are scheduled* differs. So it lives here and
each Executor just decides the scheduling (threads vs durable tasks).
"""
from __future__ import annotations

from pathlib import Path
from typing import Callable, Optional, Protocol

from got.harness.base import AgentHarness
from got.repo import ThoughtRepo
from got.schema import Node, NodeResult, NodeStatus, RunEvent

EventCb = Optional[Callable[[RunEvent], None]]


def run_one(repo: ThoughtRepo, node: Node, harness: AgentHarness,
            parent_sha: str, on_event: EventCb = None, resume: bool = False) -> Node:
    """Run a single node in its own worktree and commit the result.

    Idempotent-friendly: branch/worktree names are derived from the node id, so a
    re-run overwrites cleanly rather than duplicating. When ``resume`` is set and
    this node already completed (its branch holds a committed result off the same
    parent), reuse that commit instead of re-invoking the agent — that's how a
    crashed run picks up where it left off, with git as the checkpoint store.
    """
    branch = node.branch or f"{node.kind.value}/{node.id}"
    node.branch = branch
    if resume:
        existing = repo.find_node_commit(branch, parent_sha)
        if existing:
            node.commit_sha = existing
            node.result = repo.load_result(existing)
            node.harness = node.result.harness or (node.harness or "")
            node.status = NodeStatus.done if node.result.ok else NodeStatus.failed
            _emit(on_event, "node",
                  f"resumed {node.id} (cached) score={node.result.score:.2f}",
                  node, branch=branch, sha=existing)
            return node
    _emit(on_event, "node", f"start {node.id}", node, branch=branch)
    node.status = NodeStatus.running
    wt: Path | None = None
    try:
        wt = repo.add_worktree(branch, parent_sha)
        result = harness.run(node.task, wt)
        result.harness = harness.name
        node.result = result
        node.harness = harness.name
        sha = repo.commit_node(wt, node)
        node.commit_sha = sha
        result.commit_sha = sha
        result.diff = repo.diff(sha)
        node.status = NodeStatus.done if result.ok else NodeStatus.failed
        repo.tag(sha, f"{'ok' if result.ok else 'failed'}_{node.id}")
        _emit(on_event, "node",
              f"done {node.id} score={result.score:.2f}", node, branch=branch, sha=sha)
    except Exception as exc:  # noqa: BLE001 - report any harness/git failure as a failed node
        node.status = NodeStatus.failed
        node.result = NodeResult(ok=False, harness=harness.name, error=str(exc))
        _emit(on_event, "error", f"node {node.id} failed: {exc}", node, branch=branch)
    finally:
        if wt is not None:
            repo.remove_worktree(wt)
    return node


def _emit(cb: EventCb, kind: str, message: str, node: Node | None = None, **kw) -> None:
    if cb is None:
        return
    ev = RunEvent(kind=kind, message=message,
                  node_id=node.id if node else None, **kw)
    if node and node.result:
        ev.data = {"score": node.result.score, "status": node.status.value,
                   "harness": node.harness}
    cb(ev)


class Executor(Protocol):
    name: str
    resume: bool

    def run_nodes(self, repo: ThoughtRepo, parent_sha: str, nodes: list[Node],
                  harness: AgentHarness, on_event: EventCb = None) -> list[Node]:
        """Run all ``nodes`` (typically concurrently) and return them with results."""
        ...
