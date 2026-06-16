"""The one interface every LLM execution engine fits behind: `invoke(prompt) -> text`.
Adapters translate to each harness's native interface; the layers above never know which."""
from __future__ import annotations

from typing import Optional, Protocol, runtime_checkable

_REGISTRY: dict[str, "AgentBackend"] = {}


@runtime_checkable
class AgentBackend(Protocol):
    name: str
    available: bool

    def invoke(self, prompt: str, *, output_schema: Optional[type] = None,
               tools: Optional[list] = None) -> str: ...


def register_backend(b: "AgentBackend") -> None:
    _REGISTRY[b.name] = b


def get_backend(name: str) -> "AgentBackend":
    if name not in _REGISTRY:
        raise KeyError(f"unknown backend {name!r}; have {list(_REGISTRY)}")
    return _REGISTRY[name]
