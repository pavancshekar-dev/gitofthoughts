"""Composable orchestration patterns. Each Pattern has the SAME protocol as an Agent
(`name`, `write_set()`, async `run(state, ctx)`), so anywhere an Agent fits a Pattern
fits — recursion is automatic (Composite design pattern). v0.1: Sequential, Parallel,
IterativeRefinement.
"""
from __future__ import annotations

import asyncio
from typing import Callable, Protocol, runtime_checkable

from orchestra.runtime import RunContext
from orchestra.state import State


@runtime_checkable
class Node(Protocol):
    name: str
    def write_set(self) -> set[str]: ...
    async def run(self, state: State, ctx: RunContext) -> State: ...


class Sequential:
    """Thread state through ordered children; each sees the previous one's writes."""

    def __init__(self, *children: Node, name: str = "Sequential"):
        if not children:
            raise ValueError("Sequential needs >=1 child")
        self.children = children
        self.name = name

    def write_set(self) -> set[str]:
        s: set[str] = set()
        for c in self.children:
            s |= c.write_set()
        return s

    async def run(self, state: State, ctx: RunContext) -> State:
        ctx.emit("pattern", f"Sequential[{len(self.children)}] @ {ctx.path}")
        s = state
        for i, c in enumerate(self.children):
            s = await c.run(s, ctx.child(i))
        return s


class Parallel:
    """Fan out children over the SAME input snapshot; their write-sets must be disjoint
    (checked at construction) so the merge is commutative."""

    def __init__(self, *children: Node, name: str = "Parallel"):
        if not children:
            raise ValueError("Parallel needs >=1 child")
        self.children = children
        self.name = name
        # static write-set disjointness check
        seen: dict[str, str] = {}
        for c in children:
            for w in c.write_set():
                if w in seen:
                    raise ValueError(
                        f"Parallel write-set conflict on '{w}': {seen[w]} and {c.name} "
                        f"both write it (use Sequential, or split the field).")
                seen[w] = c.name

    def write_set(self) -> set[str]:
        s: set[str] = set()
        for c in self.children:
            s |= c.write_set()
        return s

    async def run(self, state: State, ctx: RunContext) -> State:
        ctx.emit("fork", f"Parallel fan-out {len(self.children)} (disjoint writes) @ {ctx.path}")
        outs = await asyncio.gather(
            *[c.run(state, ctx.child(i)) for i, c in enumerate(self.children)])
        merged = state
        for c, out in zip(self.children, outs):
            updates = {k: getattr(out, k) for k in c.write_set()}
            merged = merged.model_copy(update=updates)
        return merged


class IterativeRefinement:
    """producer -> critic loop until `converge(state)` is true or `max_iterations`."""

    def __init__(self, producer: Node, critic: Node,
                 converge: Callable[[State], bool], max_iterations: int = 5,
                 name: str = "IterativeRefinement"):
        self.producer = producer
        self.critic = critic
        self.converge = converge
        self.max_iterations = max_iterations
        self.name = name

    def write_set(self) -> set[str]:
        return self.producer.write_set() | self.critic.write_set()

    async def run(self, state: State, ctx: RunContext) -> State:
        ctx.emit("pattern", f"IterativeRefinement (max={self.max_iterations}) @ {ctx.path}")
        s = state
        for k in range(self.max_iterations):
            s = await self.producer.run(s, ctx.child(f"iter{k}/producer"))
            s = await self.critic.run(s, ctx.child(f"iter{k}/critic"))
            if self.converge(s):
                ctx.emit("checkpoint", f"converged at iteration {k+1}")
                break
        return s
