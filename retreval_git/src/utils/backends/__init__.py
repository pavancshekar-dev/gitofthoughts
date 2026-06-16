"""Memory backend factory.

`make_backend(name)` returns a MemoryBackend implementation selected by the
`MEMORY_BACKEND` env var (or explicit name). Each concrete backend is imported
lazily so optional deps (chromadb, networkx, sentence-transformers) are only
required when that backend is actually used.

Backends:
  none      — no cross-problem memory (ablation control)
  markdown  — wraps the legacy Memory (memory.md; Jaccard/embedding dedup + confidence)
  git       — single shared git repo; entries on a 'memory' branch, grep/pickaxe retrieval
  vector    — sentence-transformers (MiniLM, CPU) + chromadb cosine ANN
  graph     — networkx lesson/concept graph; spread-activation retrieval
"""
from __future__ import annotations

import os
from typing import Optional

from src.utils.memory_backend import MemoryBackend


def make_backend(name: Optional[str] = None, **kw) -> MemoryBackend:
    name = (name or os.getenv("MEMORY_BACKEND", "markdown") or "markdown").lower().strip()

    if name in ("none", "off", ""):
        from src.utils.backends.none_backend import NoneBackend
        return NoneBackend()

    if name in ("markdown", "md"):
        from src.utils.backends.markdown_backend import MarkdownBackend
        return MarkdownBackend(**kw)

    if name == "git":
        from src.utils.backends.git_backend import GitBackend
        repo_dir = kw.pop("repo_dir", None) or os.getenv(
            "MEMORY_BACKEND_DIR", "results/experiment/mem_git"
        )
        return GitBackend(repo_dir=repo_dir, **kw)

    if name in ("vector", "vectordb", "chroma"):
        from src.utils.backends.vector_backend import VectorBackend
        persist_dir = kw.pop("persist_dir", None) or os.getenv(
            "MEMORY_BACKEND_DIR", "results/experiment/mem_vector"
        )
        return VectorBackend(persist_dir=persist_dir, **kw)

    if name in ("graph", "graphdb", "networkx"):
        from src.utils.backends.graph_backend import GraphBackend
        path = kw.pop("path", None) or os.getenv(
            "MEMORY_BACKEND_DIR", "results/experiment/mem_graph"
        )
        return GraphBackend(path=path, **kw)

    raise ValueError(f"unknown MEMORY_BACKEND: {name!r}")
