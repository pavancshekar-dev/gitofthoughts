"""MemoryBackend — a swappable cross-problem memory interface.

Every read/write in the agent goes through `self.memory` (duck-typed). This ABC
exposes the FULL surface that the agent + tools touch, with safe no-op defaults,
so any concrete backend is a drop-in replacement for the legacy `Memory` object
injected at `LangGraphAgent.__init__`.

Concrete backends override only what they implement; everything else falls back
to a harmless default (return "" / no-op) so a call site never raises.

Two attributes are read DIRECTLY by the agent (not via methods) and therefore
must always exist:
  - `.entries`          (list)  — kv_cache_manager.py, scoring.py
  - `.iteration_count`  (int)   — scoring.py, kv_cache_manager.py

All backends inherit cost meters (write/read latency, counts) and a uniform
`cost_report()` / `storage_bytes()` so the experiment can compare substrates.
"""
from __future__ import annotations

import time
from dataclasses import dataclass, field
from typing import Any, Callable, Dict, List, Optional


@dataclass
class LiteEntry:
    """Minimal entry object for backends that don't use the full MemoryEntry.

    Must carry `.active` because scoring.py iterates `memory.entries` and reads it.
    """
    content: str
    category: str = "insight"
    domain: str = "general"
    problem_id: str = ""
    active: bool = True
    tags: List[str] = field(default_factory=list)


class MemoryBackend:
    """Drop-in replacement for `self.memory`. Tracks cost metrics."""

    def __init__(self, name: str):
        self.name = name
        # Read-only mode (set during the TEST phase): the agent still calls
        # add_insight/etc while solving, but those writes are dropped so every
        # test problem sees exactly the ingested study memory — isolating
        # cross-problem retrieval from intra/inter-test-problem accumulation.
        import os as _os
        self.readonly = _os.getenv("MEMORY_READONLY", "").lower() in ("1", "true", "yes")
        # Private storage for the two duck-typed attributes. Exposed via
        # properties so subclasses can transparently delegate to a wrapped store.
        self._entries: List[Any] = []
        self._iteration_count: int = 0
        # Cost meters
        self.write_seconds: float = 0.0
        self.read_seconds: float = 0.0
        self.write_count: int = 0
        self.read_count: int = 0

    # ------------------------------------------------------------------
    # Duck-typed attributes (read directly by the agent)
    # ------------------------------------------------------------------
    @property
    def entries(self) -> List[Any]:
        return self._entries

    @entries.setter
    def entries(self, value: List[Any]) -> None:
        self._entries = value

    @property
    def iteration_count(self) -> int:
        return self._iteration_count

    @iteration_count.setter
    def iteration_count(self, value: int) -> None:
        self._iteration_count = value

    # ------------------------------------------------------------------
    # Reads (return ""/0.0 by default)
    # ------------------------------------------------------------------
    def get_summary(self) -> str:
        return ""

    def get_relevant(
        self,
        query: str,
        max_entries: int = 3,
        query_embedding: Optional[List[float]] = None,
        domain_filter: Optional[str] = None,
    ) -> str:
        return ""

    def get_approach_skepticism(self, approach: str) -> float:
        return 0.0

    def get_domain_stats_compact(self) -> str:
        return ""

    # convenience views some tools reference
    @property
    def insights(self) -> List[str]:
        return []

    @property
    def failures(self) -> List[str]:
        return []

    @property
    def successes(self) -> List[str]:
        return []

    # ------------------------------------------------------------------
    # Writes (no-op by default)
    # ------------------------------------------------------------------
    def add_insight(self, insight: str, problem_id: str = "") -> None:
        pass

    def add_failure(self, failure: str, problem_id: str = "") -> None:
        pass

    def add_success(self, success: str, problem_id: str = "") -> None:
        pass

    def apply_gradients_on_failure(
        self, failure_context: Any = "", domain: str = "", llm_callable: Optional[Callable] = None
    ) -> None:
        pass

    def apply_gradients_on_success(self, domain: str = "") -> None:
        pass

    def consolidate(self, llm_callable: Optional[Callable] = None) -> None:
        pass

    def update_best_paths(self, path_ids: List[str]) -> None:
        pass

    def increment_iteration(self) -> None:
        self._iteration_count += 1

    def record_failure(self, failure_type: str, failure_detail: Dict[str, Any]) -> None:
        pass

    def record_success(self, success_type: str, success_detail: Dict[str, Any]) -> None:
        pass

    def record_problem_type_result(self, problem_type: str, success: bool) -> None:
        pass

    def update_approach_reliability(self, approach: str, success: bool) -> None:
        pass

    def extract_strategies(self, *args, **kwargs) -> List[Dict[str, Any]]:
        return []

    def apply_strategies(self, strategies, problem_id: str = "", embed_callable=None) -> None:
        pass

    def ingest_entry(self, text: str, category: str = "insight", problem_id: str = "",
                     domain: str = "general") -> None:
        """Uniform ingest used by the experiment's INGEST phase.

        Routes to add_insight/add_failure/add_success. Backends that index by
        domain (vector/graph) override this to thread `domain` through.
        """
        fn = {
            "insight": self.add_insight,
            "failure": self.add_failure,
            "success": self.add_success,
        }.get(category, self.add_insight)
        fn(text, problem_id)

    def save(self) -> None:
        pass

    def clear(self) -> None:
        self._entries = []
        self._iteration_count = 0

    def to_dict(self) -> Dict[str, Any]:
        return {"backend": self.name, "entries": len(self.entries)}

    # ------------------------------------------------------------------
    # Cost reporting
    # ------------------------------------------------------------------
    def storage_bytes(self) -> int:
        return 0

    def cost_report(self) -> Dict[str, Any]:
        return {
            "backend": self.name,
            "write_seconds": round(self.write_seconds, 4),
            "read_seconds": round(self.read_seconds, 4),
            "write_count": self.write_count,
            "read_count": self.read_count,
            "avg_write_ms": round(1000 * self.write_seconds / max(self.write_count, 1), 3),
            "avg_read_ms": round(1000 * self.read_seconds / max(self.read_count, 1), 3),
            "storage_bytes": self.storage_bytes(),
            "num_entries": len(self.entries),
        }

    # ------------------------------------------------------------------
    # Timing helpers for subclasses
    # ------------------------------------------------------------------
    def _timed_write(self, fn: Callable, *a, **k):
        t = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            self.write_seconds += time.perf_counter() - t
            self.write_count += 1

    def _timed_read(self, fn: Callable, *a, **k):
        t = time.perf_counter()
        try:
            return fn(*a, **k)
        finally:
            self.read_seconds += time.perf_counter() - t
            self.read_count += 1

    def __repr__(self) -> str:
        return f"<{self.__class__.__name__} name={self.name!r} entries={len(self.entries)}>"
