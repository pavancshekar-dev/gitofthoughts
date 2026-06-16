"""HatchetExecutor — durable execution backend.

Same Executor interface as LocalThreadExecutor, but each reasoning node is dispatched
as a durable Hatchet Cloud task (`got_solve_node`) instead of an in-process thread. The
node's side effects (git worktree, harness call, commit) run inside that task on a worker
process (see got/hatchet_worker.py), so the work survives crashes — Hatchet's queue + event
log (hosted Postgres) is the checkpoint. Requires HATCHET_CLIENT_TOKEN and a running worker.

This is the production-durability path; LocalThreadExecutor is the zero-infra default.
"""
from __future__ import annotations

import os
from concurrent.futures import ThreadPoolExecutor, as_completed

from got.executor.base import EventCb, _emit
from got.harness.base import AgentHarness
from got.repo import ThoughtRepo
from got.schema import Node


class HatchetExecutor:
    name = "hatchet"

    def __init__(self, root_dir: str = "", harness_name: str = "vllm",
                 resume: bool = False, max_workers: int = 8):
        try:
            from got.hatchet_app import solve_node
        except ImportError as exc:  # pragma: no cover
            raise RuntimeError("HatchetExecutor needs `pip install hatchet-sdk`.") from exc
        if not os.getenv("HATCHET_CLIENT_TOKEN"):
            raise RuntimeError("HATCHET_CLIENT_TOKEN not set (add to /workspace/.env).")
        self._task = solve_node
        self.resume = resume
        self.max_workers = max_workers

    def run_nodes(self, repo: ThoughtRepo, parent_sha: str, nodes: list[Node],
                  harness: AgentHarness, on_event: EventCb = None) -> list[Node]:
        if not nodes:
            return []

        def dispatch(n: Node) -> Node:
            _emit(on_event, "node", f"start {n.id}", n, branch=n.branch or n.id)
            job = {"pid": repo.problem_id, "parent_sha": parent_sha,
                   "node": n.model_dump(mode="json"), "harness": harness.name,
                   "resume": self.resume}
            out = self._task.run(job)            # trigger durable task, await result
            node = Node.model_validate(out["node"])
            sc = node.result.score if node.result else 0.0
            _emit(on_event, "node", f"done {node.id} score={sc:.2f}",
                  node, branch=node.branch, sha=node.commit_sha)
            return node

        results: dict[str, Node] = {}
        workers = min(self.max_workers, len(nodes))
        with ThreadPoolExecutor(max_workers=workers) as pool:
            futs = {pool.submit(dispatch, n): n.id for n in nodes}
            for fut in as_completed(futs):
                node = fut.result()
                results[node.id] = node
        return [results[n.id] for n in nodes]
