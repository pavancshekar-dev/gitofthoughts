"""GraphBackend — associative memory over a networkx knowledge graph.

The structurally-distinct substrate. Two node types:
  - lesson nodes  : one per stored insight/failure/success
  - concept nodes : keywords extracted from lesson text
Edges: lesson--concept ("mentions"), and concept--concept co-occurrence (weighted
by how often two keywords appear in the same lesson).

Retrieval is spread-activation, not nearest-neighbour or grep: query keywords seed
concept nodes, activation diffuses one hop across co-occurrence edges, and lessons
are ranked by the total activation arriving through their concepts. This tests
whether associative traversal surfaces priors that lexical/semantic matching miss.
"""
from __future__ import annotations

import os
import pickle
import re
from typing import Optional

from src.utils.memory_backend import LiteEntry, MemoryBackend

_STOP = {
    "the", "a", "an", "and", "or", "but", "if", "then", "else", "for", "to", "of", "in",
    "on", "at", "by", "is", "are", "was", "were", "be", "been", "with", "as", "that",
    "this", "it", "its", "from", "into", "we", "you", "they", "i", "so", "not", "can",
    "will", "use", "using", "used", "each", "all", "any", "which", "what", "when", "how",
    "your", "our", "their", "do", "does", "did", "has", "have", "had", "than", "more",
    "most", "some", "such", "no", "yes", "may", "might", "should", "would", "could",
}


def _keywords(text: str, limit: int = 12):
    words = re.findall(r"[a-zA-Z][a-zA-Z\-]{2,}", (text or "").lower())
    seen, out = set(), []
    for w in words:
        if w in _STOP or w in seen:
            continue
        seen.add(w)
        out.append(w)
        if len(out) >= limit:
            break
    return out


class GraphBackend(MemoryBackend):
    def __init__(self, path: str):
        super().__init__("graph")
        import networkx as nx  # noqa
        self._nx = nx
        os.makedirs(path, exist_ok=True)
        self.path = path
        self.graph_file = os.path.join(path, "graph.pickle")
        if os.path.exists(self.graph_file):
            with open(self.graph_file, "rb") as fh:
                self._g = pickle.load(fh)
        else:
            self._g = nx.Graph()
        self._lesson_seq = sum(1 for _n, d in self._g.nodes(data=True) if d.get("type") == "lesson")

    # ---- internal ----
    def _add(self, text: str, category: str, problem_id: str, domain: str = "general"):
        if not text or not text.strip():
            return
        lid = f"L{self._lesson_seq}"
        self._lesson_seq += 1
        self._g.add_node(lid, type="lesson", content=text, category=category,
                         domain=domain or "general", problem_id=problem_id, active=True)
        kws = _keywords(text)
        for w in kws:
            cid = f"C:{w}"
            if not self._g.has_node(cid):
                self._g.add_node(cid, type="concept")
            self._g.add_edge(lid, cid, kind="mentions")
        # concept co-occurrence
        for i in range(len(kws)):
            for j in range(i + 1, len(kws)):
                a, b = f"C:{kws[i]}", f"C:{kws[j]}"
                if self._g.has_edge(a, b):
                    self._g[a][b]["weight"] = self._g[a][b].get("weight", 1) + 1
                else:
                    self._g.add_edge(a, b, kind="cooccur", weight=1)
        self._entries.append(LiteEntry(content=text, category=category, domain=domain, problem_id=problem_id))

    def _persist(self):
        with open(self.graph_file, "wb") as fh:
            pickle.dump(self._g, fh)

    # ---- writes ----
    def add_insight(self, insight: str, problem_id: str = "", domain: str = "general") -> None:
        if self.readonly:
            return
        self._timed_write(self._add, insight, "insight", problem_id, domain)
        self._persist()

    def add_failure(self, failure: str, problem_id: str = "", domain: str = "general") -> None:
        if self.readonly:
            return
        self._timed_write(self._add, failure, "failure", problem_id, domain)
        self._persist()

    def add_success(self, success: str, problem_id: str = "", domain: str = "general") -> None:
        if self.readonly:
            return
        self._timed_write(self._add, success, "success", problem_id, domain)
        self._persist()

    def ingest_entry(self, text, category="insight", problem_id="", domain="general") -> None:
        self._timed_write(self._add, text, category, problem_id, domain)
        self._persist()

    # ---- reads ----
    def get_relevant(self, query, max_entries=3, query_embedding=None, domain_filter=None) -> str:
        def _q():
            if self._g.number_of_nodes() == 0 or not query:
                return ""
            seeds = [f"C:{w}" for w in _keywords(query) if self._g.has_node(f"C:{w}")]
            if not seeds:
                return ""
            activation = {c: 1.0 for c in seeds}
            # one hop across co-occurrence edges (decayed)
            for c in seeds:
                for nbr in self._g.neighbors(c):
                    if self._g.nodes[nbr].get("type") != "concept":
                        continue
                    w = self._g[c][nbr].get("weight", 1)
                    activation[nbr] = activation.get(nbr, 0.0) + 0.5 * (w / (w + 1.0))
            # score lessons by activation arriving through their concepts
            scores = {}
            for cid, act in activation.items():
                for nbr in self._g.neighbors(cid):
                    nd = self._g.nodes[nbr]
                    if nd.get("type") != "lesson" or not nd.get("active", True):
                        continue
                    if domain_filter and nd.get("domain") != domain_filter:
                        continue
                    scores[nbr] = scores.get(nbr, 0.0) + act
            if not scores:
                return ""
            ranked = sorted(scores.items(), key=lambda kv: kv[1], reverse=True)[:max_entries]
            lines = []
            for lid, _s in ranked:
                nd = self._g.nodes[lid]
                lines.append(f"- ({nd.get('category', 'insight')}) {nd.get('content', '')}")
            return "\n".join(lines)
        return self._timed_read(_q)

    def get_summary(self) -> str:
        def _s():
            lessons = [d for _n, d in self._g.nodes(data=True) if d.get("type") == "lesson"]
            if not lessons:
                return ""
            lines = [f"MEMORY (graph: {len(lessons)} lessons, "
                     f"{sum(1 for _n, d in self._g.nodes(data=True) if d.get('type') == 'concept')} concepts):"]
            for d in lessons[:8]:
                lines.append(f"  - [{d.get('category', 'insight')}] {d.get('content', '')[:160]}")
            return "\n".join(lines)
        return self._timed_read(_s)

    def storage_bytes(self) -> int:
        try:
            return os.path.getsize(self.graph_file)
        except OSError:
            return 0

    def to_dict(self):
        return {"backend": self.name, "entries": len(self._entries),
                "nodes": self._g.number_of_nodes(), "edges": self._g.number_of_edges()}
