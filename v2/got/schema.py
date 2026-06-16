"""Structured, git-persisted schemas for the reasoning substrate.

Every node carries a typed input and output. These models are what gets written
into a node's commit (``node/input.json`` / ``node/output.json``) and what flows
between executor, harness, and strategy.
"""
from __future__ import annotations

import time
from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


def _now() -> float:
    return time.time()


class NodeStatus(str, Enum):
    pending = "pending"
    running = "running"
    done = "done"
    failed = "failed"
    merged = "merged"


class NodeKind(str, Enum):
    root = "root"          # the problem analysis / plan (initial commit on main)
    explore = "explore"    # one candidate line of reasoning (a tree-search branch)
    feat = "feat"          # a decomposed subtask (a feature branch)
    merge = "merge"        # composition of several branches via git merge
    solution = "solution"  # the chosen final answer, merged to main


class NodeTask(BaseModel):
    """What a node must do — handed to an AgentHarness."""
    prompt: str
    input: dict[str, Any] = Field(default_factory=dict)
    allowed_tools: list[str] = Field(default_factory=list)
    timeout_s: Optional[int] = None
    # Optional JSON schema the harness should make its structured output conform to.
    output_schema: Optional[dict[str, Any]] = None
    extra: dict[str, Any] = Field(default_factory=dict)


class NodeResult(BaseModel):
    """What an AgentHarness produced for a node."""
    ok: bool = True
    text: str = ""                       # final assistant message / summary
    structured: dict[str, Any] = Field(default_factory=dict)
    score: float = 0.0                   # combined score in [0,1]
    scores: dict[str, float] = Field(default_factory=dict)
    diff: str = ""                       # unified diff HEAD_before..HEAD_after
    changed_files: list[str] = Field(default_factory=list)
    commit_sha: Optional[str] = None
    harness: str = ""
    cost_usd: Optional[float] = None
    error: Optional[str] = None
    raw: dict[str, Any] = Field(default_factory=dict)


class Node(BaseModel):
    """A unit of reasoning work = (eventually) a git commit with real parents."""
    id: str
    kind: NodeKind = NodeKind.explore
    parent_ids: list[str] = Field(default_factory=list)
    branch: Optional[str] = None
    task: NodeTask
    status: NodeStatus = NodeStatus.pending
    result: Optional[NodeResult] = None
    commit_sha: Optional[str] = None
    harness: Optional[str] = None
    created_at: float = Field(default_factory=_now)

    def trailers(self) -> dict[str, str]:
        """Structured git commit trailers for this node."""
        t = {
            "NodeId": self.id,
            "Kind": self.kind.value,
            "ParentIds": ",".join(self.parent_ids) or "-",
        }
        if self.harness:
            t["Harness"] = self.harness
        if self.result is not None:
            t["Score"] = f"{self.result.score:.4f}"
        return t


class MergeResult(BaseModel):
    ok: bool
    sha: Optional[str] = None
    conflicted_files: list[str] = Field(default_factory=list)
    driver_resolved: list[str] = Field(default_factory=list)
    message: str = ""


class MemoryHit(BaseModel):
    sha: str
    subject: str
    snippet: str
    score: float = 0.0


class RunEvent(BaseModel):
    """Streamed to the UI as a run progresses."""
    ts: float = Field(default_factory=_now)
    kind: str                       # "phase" | "node" | "merge" | "log" | "done" | "error"
    message: str = ""
    node_id: Optional[str] = None
    branch: Optional[str] = None
    sha: Optional[str] = None
    data: dict[str, Any] = Field(default_factory=dict)
