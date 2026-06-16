"""Durability runtime — checkpoint, replay, crash-resume. We define a small
`DurabilityRuntime` protocol and ship a real, dependency-free `LocalCheckpointRuntime`
(file-backed ledger). A `HatchetRuntime` adapter is stubbed: Hatchet is the intended
production backend (durable child tasks), but it needs a Postgres engine (cloud or
Docker), so it is wired behind the same protocol rather than required for v0.1.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any, Callable, Optional, Protocol, runtime_checkable

from orchestra.state import CompositeDelta, Delta, Ledger


@runtime_checkable
class DurabilityRuntime(Protocol):
    def cached(self, node_path: str) -> Optional[Delta]: ...
    def checkpoint(self, node_path: str, delta: Delta) -> None: ...


def _jsonable(v: Any) -> Any:
    if hasattr(v, "model_dump"):
        return v.model_dump()
    return v


class LocalCheckpointRuntime:
    """File-backed durable store. Each leaf (agent) result is checkpointed by its path;
    on replay a completed node returns its cached delta instead of re-invoking the LLM."""

    def __init__(self, path: str | Path = "runs/orchestra_ckpt.json"):
        self.file = Path(path)
        self.file.parent.mkdir(parents=True, exist_ok=True)
        self._store: dict[str, dict] = {}
        if self.file.exists():
            try:
                self._store = json.loads(self.file.read_text())
            except Exception:
                self._store = {}

    def cached(self, node_path: str) -> Optional[Delta]:
        rec = self._store.get(node_path)
        if not rec:
            return None
        return CompositeDelta(rec["values"], set(rec["writes"]))

    def checkpoint(self, node_path: str, delta: Delta) -> None:
        self._store[node_path] = {
            "writes": list(delta.writes),
            "values": {k: _jsonable(v) for k, v in delta.field_values().items()},
        }
        self.file.write_text(json.dumps(self._store, indent=2, default=str))


class HatchetRuntime:
    """Adapter stub for Hatchet durable tasks (production target). Requires a Hatchet
    engine (HATCHET_CLIENT_TOKEN for cloud, or a self-hosted Postgres engine). Not
    active in v0.1; present to show the protocol is backend-agnostic."""

    available = False

    def __init__(self, *_a, **_k):
        raise NotImplementedError(
            "HatchetRuntime is a v0.4 adapter; needs a Hatchet engine (cloud token or "
            "Docker self-host). Use LocalCheckpointRuntime for v0.1.")

    def cached(self, node_path: str): ...
    def checkpoint(self, node_path: str, delta): ...


class RunContext:
    """Threaded through the composition tree. Carries the ledger + runtime and a path
    that uniquely identifies each node's position (for durable caching)."""

    def __init__(self, ledger: Ledger, runtime: DurabilityRuntime,
                 path: str = "root", on_event: Optional[Callable] = None):
        self.ledger = ledger
        self.runtime = runtime
        self.path = path
        self.on_event = on_event

    def child(self, key: str | int) -> "RunContext":
        return RunContext(self.ledger, self.runtime, f"{self.path}/{key}", self.on_event)

    def emit(self, kind: str, msg: str) -> None:
        if self.on_event:
            self.on_event(kind, self.path, msg)

    def commit(self, delta: Delta) -> None:
        """Record a leaf delta to the ledger and durably checkpoint it."""
        self.ledger.append(self.path, delta)
        self.runtime.checkpoint(self.path, delta)
