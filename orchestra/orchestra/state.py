"""Typed, immutable workflow state — the Sarvam insight: an append-only ledger of
typed deltas. Agents read a snapshot and return a Delta (a typed diff with a declared
write-set); deltas fold into the current state; nothing is ever overwritten in place.
"""
from __future__ import annotations

from typing import Any, ClassVar, Generic, TypeVar

from pydantic import BaseModel


class State(BaseModel):
    """Base class for workflow state. Pydantic-validated, serializable, treated as
    immutable from agent code (agents return Deltas, never mutate)."""
    model_config = {"frozen": False}  # we copy-on-apply; frozen would block internal use

    def apply(self, delta: "Delta") -> "State":
        """Return a NEW state with the delta's declared writes overlaid."""
        updates = {k: getattr(delta, k) for k in delta.writes}
        return self.model_copy(update=updates)


S = TypeVar("S", bound=State)


class Delta(BaseModel, Generic[S]):
    """A typed diff over a State. Declares `writes` — the exact set of State fields it
    sets. Two deltas with disjoint write-sets merge commutatively (used by Parallel)."""
    writes: ClassVar[set[str]] = set()

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        w = cls.__dict__.get("writes", None)
        if not isinstance(w, (set, frozenset)) or not w:
            raise TypeError(
                f"{cls.__name__} must declare a non-empty `writes: ClassVar[set[str]]` "
                f"naming the State fields it sets")

    def field_values(self) -> dict[str, Any]:
        return {k: getattr(self, k) for k in self.writes}


class CompositeDelta:
    """A delta synthesised by a Pattern from its children's deltas (last-writer-wins
    over the union of their write-sets). Duck-types the Delta interface (`writes` +
    attribute access) so a Pattern satisfies the same protocol as an Agent."""

    def __init__(self, values: dict[str, Any], writes: set[str]):
        self._values = dict(values)
        self.writes = set(writes)

    def __getattr__(self, name: str) -> Any:
        try:
            return self.__dict__["_values"][name]
        except KeyError as e:
            raise AttributeError(name) from e

    def field_values(self) -> dict[str, Any]:
        return dict(self._values)


def merge_deltas(base: State, deltas: list[Delta]) -> CompositeDelta:
    """Fold an ordered list of deltas into one composite (last value wins per field)."""
    values: dict[str, Any] = {}
    writes: set[str] = set()
    for d in deltas:
        for k, v in d.field_values().items():
            values[k] = v
            writes.add(k)
    return CompositeDelta(values, writes)


class Ledger:
    """Append-only log of (node_path, delta). The history IS the memory."""

    def __init__(self, initial: State):
        self._initial = initial
        self._entries: list[tuple[str, Delta]] = []

    def append(self, node_path: str, delta: Delta) -> None:
        self._entries.append((node_path, delta))

    def current_state(self) -> State:
        s = self._initial
        for _path, d in self._entries:
            s = s.apply(d)
        return s

    def state_at(self, seq: int) -> State:
        s = self._initial
        for _path, d in self._entries[:seq]:
            s = s.apply(d)
        return s

    def __len__(self) -> int:
        return len(self._entries)

    def entries(self) -> list[tuple[str, Delta]]:
        return list(self._entries)
