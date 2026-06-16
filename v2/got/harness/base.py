"""The one interface every coding-agent harness fits behind.

A harness receives a NodeTask and a worktree directory, does its work *in that
directory* (editing files / producing an answer), and returns a NodeResult. The
framework — not the harness — owns committing, by diffing HEAD_before..after,
so every harness is treated uniformly regardless of whether it commits itself.
"""
from __future__ import annotations

from pathlib import Path
from typing import Protocol, runtime_checkable

from got.schema import NodeResult, NodeTask

_REGISTRY: dict[str, "AgentHarness"] = {}


@runtime_checkable
class AgentHarness(Protocol):
    name: str
    auto_commits: bool          # does the harness itself create a git commit?
    available: bool             # is it usable in this environment?

    def run(self, task: NodeTask, workdir: Path) -> NodeResult: ...


def register_harness(harness: "AgentHarness") -> None:
    _REGISTRY[harness.name] = harness


def get_harness(name: str) -> "AgentHarness":
    if name not in _REGISTRY:
        raise KeyError(f"unknown harness {name!r}; have {list(_REGISTRY)}")
    return _REGISTRY[name]


def list_harnesses() -> list[dict]:
    return [
        {"name": h.name, "available": getattr(h, "available", True),
         "auto_commits": getattr(h, "auto_commits", False)}
        for h in _REGISTRY.values()
    ]
