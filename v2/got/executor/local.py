"""LocalThreadExecutor — real concurrent worktrees, no external infra.

Sibling nodes run in parallel on a thread pool (the coding-agent calls are
I/O-bound). Each runs in its OWN git worktree, so there's no shared working tree
or index to corrupt; the fast git plumbing inside ThoughtRepo is lock-guarded.
"""
from __future__ import annotations

from concurrent.futures import ThreadPoolExecutor, as_completed

from got.executor.base import EventCb, Executor, run_one
from got.harness.base import AgentHarness
from got.repo import ThoughtRepo
from got.schema import Node


class LocalThreadExecutor:
    name = "local"

    def __init__(self, max_workers: int = 4, resume: bool = False):
        self.max_workers = max_workers
        self.resume = resume

    def run_nodes(self, repo: ThoughtRepo, parent_sha: str, nodes: list[Node],
                  harness: AgentHarness, on_event: EventCb = None) -> list[Node]:
        if not nodes:
            return []
        if len(nodes) == 1:
            return [run_one(repo, nodes[0], harness, parent_sha, on_event,
                            self.resume)]
        results: dict[str, Node] = {}
        workers = min(self.max_workers, len(nodes))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {
                pool.submit(run_one, repo, n, harness, parent_sha, on_event,
                            self.resume): n.id
                for n in nodes
            }
            for fut in as_completed(futs):
                node = fut.result()
                results[node.id] = node
        # preserve input order
        return [results[n.id] for n in nodes]


# Type check at import: LocalThreadExecutor satisfies the Executor protocol.
_: Executor = LocalThreadExecutor()
