"""got cross-episode memory adapter.

Wraps retreval_git's MemoryBackend implementations {none, markdown, vector, git}
so `got` gets a pluggable cross-episode/cross-problem memory with a single source
of truth (we IMPORT, not vendor). Used by the benchmark runners to inject retrieved
lessons into node prompts (the `task.input["context"]` slot the vLLM harness already
appends) and to accumulate lessons after each problem/episode.

Backends and their store kwarg:
  none      -> no-op control (get_relevant -> "")
  markdown  -> a single memory.md (Jaccard/embedding dedup, confidence)
  vector    -> chromadb persistent dir + MiniLM (CPU) cosine retrieval
  git       -> ONE shared repo; lessons commit to a 'memory' branch, git-grep retrieval
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

_RG = "/workspace/retreval_git"
if _RG not in sys.path:
    sys.path.insert(0, _RG)


class GotMemory:
    """Minimal cross-episode memory interface, delegating to a retreval_git backend."""

    def __init__(self, backend_name: str, store_dir: str | Path, readonly: bool = False):
        from src.utils.backends import make_backend  # noqa: E402

        self.name = backend_name
        self.store_dir = str(store_dir)
        Path(self.store_dir).mkdir(parents=True, exist_ok=True)
        # backends read these env vars in their factory/ctor
        os.environ["MEMORY_BACKEND_DIR"] = self.store_dir
        if readonly:
            os.environ["MEMORY_READONLY"] = "1"
        else:
            os.environ.pop("MEMORY_READONLY", None)

        kw: dict = {}
        if backend_name == "git":
            # ONE shared repo; fixed problem_id => all lessons accumulate on one
            # 'memory' branch (cross-episode), not a repo-per-problem.
            kw["repo_dir"] = self.store_dir
            kw["problem_id"] = "cross_episode_memory"
        elif backend_name in ("vector", "chroma"):
            kw["persist_dir"] = self.store_dir
        elif backend_name in ("markdown", "md"):
            kw["memory_file"] = str(Path(self.store_dir) / "memory.md")
        self._b = make_backend(backend_name, **kw)
        self.readonly = readonly

    # --- read ---
    def get_relevant(self, query: str, max_entries: int = 3) -> str:
        try:
            return self._b.get_relevant(query, max_entries=max_entries) or ""
        except Exception:
            return ""

    # --- write (accumulate a lesson) ---
    def add(self, text: str, kind: str = "insight", problem_id: str = "",
            domain: str = "general") -> None:
        if self.readonly or not text or not text.strip():
            return
        try:
            self._b.ingest_entry(text, kind, problem_id, domain)
        except Exception:
            pass

    def save(self) -> None:
        try:
            self._b.save()
        except Exception:
            pass

    # --- cost/diagnostics ---
    def cost_report(self) -> dict:
        try:
            return self._b.cost_report()
        except Exception:
            return {"backend": self.name}

    def storage_bytes(self) -> int:
        try:
            return self._b.storage_bytes()
        except Exception:
            return 0


def make_memory(name: str | None, store_dir: str | Path, readonly: bool = False) -> GotMemory:
    return GotMemory((name or "none"), store_dir, readonly)
