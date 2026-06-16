"""MarkdownBackend — wraps the legacy Memory (memory.md).

This is the project's original substrate: a human-readable markdown file with an
embedded JSON block, Jaccard/embedding dedup, and confidence weighting. We wrap
(not subclass) Memory so its `__del__`-on-save and file machinery stay contained,
and delegate the whole surface, timing reads/writes for the cost comparison.
"""
from __future__ import annotations

import os
from typing import Any, List, Optional

from src.utils.memory import Memory
from src.utils.memory_backend import MemoryBackend


class MarkdownBackend(MemoryBackend):
    def __init__(self, memory_file: Optional[str] = None, load_on_init: bool = False):
        super().__init__("markdown")
        if memory_file is None:
            d = os.getenv("MEMORY_BACKEND_DIR", "results/experiment/mem_markdown")
            os.makedirs(d, exist_ok=True)
            memory_file = os.path.join(d, "memory.md")
        self.memory_file = memory_file
        self._m = Memory(memory_file=memory_file, load_on_init=load_on_init)

    # ---- duck-typed attributes delegate to wrapped Memory ----
    @property
    def entries(self) -> List[Any]:
        return self._m.entries

    @entries.setter
    def entries(self, value: List[Any]) -> None:
        self._m.entries = value

    @property
    def iteration_count(self) -> int:
        return self._m.iteration_count

    @iteration_count.setter
    def iteration_count(self, value: int) -> None:
        self._m.iteration_count = value

    # ---- reads (timed) ----
    def get_summary(self) -> str:
        return self._timed_read(self._m.get_summary)

    def get_relevant(self, query, max_entries=3, query_embedding=None, domain_filter=None) -> str:
        return self._timed_read(self._m.get_relevant, query, max_entries, query_embedding, domain_filter)

    def get_approach_skepticism(self, approach: str) -> float:
        return self._m.get_approach_skepticism(approach)

    # ---- writes (timed) ----
    def add_insight(self, insight: str, problem_id: str = "") -> None:
        if self.readonly:
            return
        self._timed_write(self._m.add_insight, insight, problem_id)

    def add_failure(self, failure: str, problem_id: str = "") -> None:
        if self.readonly:
            return
        self._timed_write(self._m.add_failure, failure, problem_id)

    def add_success(self, success: str, problem_id: str = "") -> None:
        if self.readonly:
            return
        self._timed_write(self._m.add_success, success, problem_id)

    def apply_gradients_on_failure(self, failure_context="", domain="", llm_callable=None) -> None:
        self._m.apply_gradients_on_failure(failure_context, domain, llm_callable)

    def apply_gradients_on_success(self, domain: str = "") -> None:
        self._m.apply_gradients_on_success(domain)

    def consolidate(self, llm_callable=None) -> None:
        self._m.consolidate(llm_callable)

    def update_best_paths(self, path_ids) -> None:
        self._m.update_best_paths(path_ids)

    def increment_iteration(self) -> None:
        self._m.increment_iteration()

    def record_failure(self, failure_type, failure_detail) -> None:
        self._m.record_failure(failure_type, failure_detail)

    def record_success(self, success_type, success_detail) -> None:
        self._m.record_success(success_type, success_detail)

    def update_approach_reliability(self, approach, success) -> None:
        self._m.update_approach_reliability(approach, success)

    def extract_strategies(self, *args, **kwargs):
        return self._m.extract_strategies(*args, **kwargs)

    def apply_strategies(self, strategies, problem_id="", embed_callable=None) -> None:
        self._m.apply_strategies(strategies, problem_id, embed_callable)

    def save(self) -> None:
        if self.readonly:
            return
        self._timed_write(self._m.save)

    def ingest_entry(self, text, category="insight", problem_id="", domain="general") -> None:
        fn = {"insight": self._m.add_insight, "failure": self._m.add_failure,
              "success": self._m.add_success}.get(category, self._m.add_insight)
        self._timed_write(fn, text, problem_id)

    def clear(self) -> None:
        self._m.clear()

    def to_dict(self):
        return {"backend": self.name, **self._m.to_dict()}

    def storage_bytes(self) -> int:
        try:
            return os.path.getsize(self.memory_file)
        except OSError:
            return 0
