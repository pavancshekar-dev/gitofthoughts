"""VectorBackend — embeddings + ANN retrieval (sentence-transformers + chromadb).

The semantic substrate: each lesson is embedded with all-MiniLM-L6-v2 (CPU — the
GPU is owned by vLLM) and stored in a persistent chromadb collection with cosine
distance. Retrieval is nearest-neighbour over the query embedding, with an optional
domain metadata filter. This is the contrast against lexical retrieval (markdown
Jaccard / git grep): does semantic matching surface more relevant priors?
"""
from __future__ import annotations

import hashlib
import os
from typing import Optional

from src.utils.memory_backend import LiteEntry, MemoryBackend

_EMBED_MODEL = "sentence-transformers/all-MiniLM-L6-v2"


def _sha16(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def _dir_bytes(path: str) -> int:
    total = 0
    for root, _d, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


class VectorBackend(MemoryBackend):
    def __init__(self, persist_dir: str, model_name: str = _EMBED_MODEL):
        super().__init__("vector")
        os.makedirs(persist_dir, exist_ok=True)
        self.persist_dir = persist_dir

        from sentence_transformers import SentenceTransformer
        import chromadb

        self._embed_model = SentenceTransformer(model_name, device="cpu")
        self._client = chromadb.PersistentClient(path=persist_dir)
        self._col = self._client.get_or_create_collection(
            "memory", metadata={"hnsw:space": "cosine"}
        )

    def _embed(self, text: str):
        return self._embed_model.encode(text, normalize_embeddings=True).tolist()

    def _add(self, text: str, category: str, problem_id: str, domain: str = "general"):
        if not text or not text.strip():
            return
        self._col.upsert(
            ids=[_sha16(text)],
            embeddings=[self._embed(text)],
            documents=[text],
            metadatas=[{"category": category, "problem_id": problem_id, "domain": domain or "general"}],
        )
        self._entries.append(LiteEntry(content=text, category=category, domain=domain, problem_id=problem_id))

    # ---- writes ----
    def add_insight(self, insight: str, problem_id: str = "", domain: str = "general") -> None:
        if self.readonly:
            return
        self._timed_write(self._add, insight, "insight", problem_id, domain)

    def add_failure(self, failure: str, problem_id: str = "", domain: str = "general") -> None:
        if self.readonly:
            return
        self._timed_write(self._add, failure, "failure", problem_id, domain)

    def add_success(self, success: str, problem_id: str = "", domain: str = "general") -> None:
        if self.readonly:
            return
        self._timed_write(self._add, success, "success", problem_id, domain)

    def ingest_entry(self, text, category="insight", problem_id="", domain="general") -> None:
        self._timed_write(self._add, text, category, problem_id, domain)

    # ---- reads ----
    def get_relevant(self, query, max_entries=3, query_embedding=None, domain_filter=None) -> str:
        def _q():
            if self._col.count() == 0 or not query:
                return ""
            where = {"domain": domain_filter} if domain_filter else None
            try:
                r = self._col.query(
                    query_embeddings=[self._embed(query)],
                    n_results=min(max_entries, self._col.count()),
                    where=where,
                )
            except Exception:
                return ""
            docs = (r.get("documents") or [[]])[0]
            metas = (r.get("metadatas") or [[]])[0]
            lines = []
            for d, m in zip(docs, metas):
                cat = (m or {}).get("category", "insight")
                lines.append(f"- ({cat}) {d}")
            return "\n".join(lines)
        return self._timed_read(_q)

    def get_summary(self) -> str:
        def _s():
            n = self._col.count()
            if n == 0:
                return ""
            got = self._col.get(limit=min(n, 8))
            docs = got.get("documents") or []
            metas = got.get("metadatas") or []
            lines = ["MEMORY (vector):"]
            for d, m in zip(docs, metas):
                cat = (m or {}).get("category", "insight")
                lines.append(f"  - [{cat}] {d[:160]}")
            return "\n".join(lines)
        return self._timed_read(_s)

    def storage_bytes(self) -> int:
        return _dir_bytes(self.persist_dir)

    def to_dict(self):
        return {"backend": self.name, "entries": len(self._entries), "count": self._col.count()}
