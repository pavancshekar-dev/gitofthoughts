"""Shared Hatchet app: the durable `solve_node` task, imported by BOTH the worker
(which registers + executes it) and the HatchetExecutor (which triggers it).

A reasoning node is the at-least-once, idempotent unit of work (its own git worktree,
harness call, commit) — exactly Hatchet's task granularity. The orchestrator (strategy)
fans these out; Hatchet Cloud provides the durable queue + retries. The worker runs on
THIS machine (shares the git repo + local vLLM) and dials out to the cloud engine.

Requires HATCHET_CLIENT_TOKEN (loaded from /workspace/.env by the worker/executor).
"""
from __future__ import annotations

import os
from pathlib import Path

from hatchet_sdk import Hatchet
from pydantic import BaseModel

hatchet = Hatchet()
RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"


class NodeJob(BaseModel):
    pid: str
    parent_sha: str
    node: dict
    harness: str = "vllm"
    resume: bool = False


@hatchet.task(name="got_solve_node", input_validator=NodeJob,
              execution_timeout="600s", retries=1)
def solve_node(input: NodeJob, ctx) -> dict:
    from got.executor.base import run_one
    from got.harness.base import get_harness
    from got.repo import ThoughtRepo
    from got.schema import Node

    repo = ThoughtRepo(RUNS_DIR, input.pid)
    node = Node.model_validate(input.node)
    harness = get_harness(input.harness)
    if input.harness == "vllm":  # avoid model-mismatch 404: target the served model
        try:
            import json
            import urllib.request
            base = os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1").rstrip("/")
            with urllib.request.urlopen(base + "/models", timeout=3) as r:
                harness.model = json.loads(r.read().decode())["data"][0]["id"]
        except Exception:
            pass
    out = run_one(repo, node, harness, input.parent_sha, None, input.resume)
    return {"node": out.model_dump(mode="json")}
