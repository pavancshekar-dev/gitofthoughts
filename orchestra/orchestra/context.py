"""Token-bounded prompt assembly. v0.1 ships a `priority` strategy (instruction +
state snapshot, truncated to a char budget ~ 4x tokens). The strategy is pluggable so
hierarchical / sliding-window can drop in later behind the same `build()` signature.
"""
from __future__ import annotations

from typing import Optional

from orchestra.state import State


class ContextStrategy:
    def __init__(self, kind: str = "priority", max_tokens: int = 50_000):
        self.kind = kind
        self.max_tokens = max_tokens

    @classmethod
    def priority(cls, max_tokens: int = 50_000) -> "ContextStrategy":
        return cls("priority", max_tokens)

    def build(self, state: State, output_schema: Optional[type] = None,
              instruction: str = "") -> str:
        budget_chars = self.max_tokens * 4
        snap = state.model_dump_json(indent=2)
        if len(snap) > budget_chars:
            snap = snap[:budget_chars] + "\n... [truncated to context budget]"
        parts = []
        if instruction:
            parts.append(instruction.strip())
        parts.append("Current workflow state:\n" + snap)
        if output_schema is not None:
            writes = sorted(getattr(output_schema, "writes", set()) or set())
            if writes:
                parts.append("Produce the fields: " + ", ".join(writes) + ".")
        return "\n\n".join(parts)
