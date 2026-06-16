"""GitBackend — cross-problem memory in a single shared git repository.

The thesis under test: a git repo is a viable memory substrate. Insights/failures/
successes are commits on a 'memory' branch; retrieval is `git log --grep` + pickaxe
(`-S`). Unlike the within-problem reasoning tree (one repo per problem), this is ONE
shared repo whose history accumulates across all problems in the study set.

We keep a parallel in-process list of LiteEntry objects so the agent's direct reads
of `memory.entries` (len + `.active`) behave; the source of truth is git.
"""
from __future__ import annotations

import os
import re
from typing import Optional

from src.utils.git_memory import GitMemory
from src.utils.memory_backend import LiteEntry, MemoryBackend

_STOP = {
    "the", "a", "an", "and", "or", "for", "to", "of", "in", "on", "at", "by", "is",
    "are", "was", "were", "be", "with", "as", "that", "this", "it", "its", "from",
    "into", "we", "you", "they", "not", "can", "will", "use", "using", "used", "all",
    "any", "which", "what", "when", "how", "do", "does", "did", "has", "have", "had",
    "than", "more", "most", "some", "such", "may", "might", "should", "would", "could",
}


def _keywords(text: str, limit: int = 10):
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


def _strip_entry(content: str) -> str:
    """Pull the human text out of a memory entry file (drops header + metadata)."""
    lines = []
    for ln in content.splitlines():
        s = ln.strip()
        if not s or s.startswith("#") or s.startswith("---"):
            continue
        if s.startswith("ProblemId:") or s.startswith("CreatedAt:") or s.startswith("Category:"):
            continue
        lines.append(s)
    return " ".join(lines)[:300] if lines else content[:300]


def _dir_bytes(path: str) -> int:
    total = 0
    for root, _dirs, files in os.walk(path):
        for f in files:
            try:
                total += os.path.getsize(os.path.join(root, f))
            except OSError:
                pass
    return total


class GitBackend(MemoryBackend):
    def __init__(self, repo_dir: str, problem_id: str = "cross_problem_memory"):
        super().__init__("git")
        os.makedirs(repo_dir, exist_ok=True)
        self.repo_dir = repo_dir
        self._g = GitMemory(repo_dir=repo_dir, problem_id=problem_id)
        self.session_dir = str(self._g.session_dir)
        # Avoid mid-run gc stalls; enable commit-graph for faster log/grep.
        try:
            self._g.repo.git.config("gc.auto", "0")
            self._g.repo.git.config("core.commitGraph", "true")
        except Exception:
            pass

    def _track(self, text: str, category: str, problem_id: str):
        self._entries.append(LiteEntry(content=text, category=category, problem_id=problem_id))

    # ---- writes ----
    def add_insight(self, insight: str, problem_id: str = "") -> None:
        if self.readonly:
            return
        self._timed_write(self._g.add_insight, insight, problem_id)
        self._track(insight, "insight", problem_id)

    def add_failure(self, failure: str, problem_id: str = "") -> None:
        if self.readonly:
            return
        self._timed_write(self._g.add_failure, failure, problem_id)
        self._track(failure, "failure", problem_id)

    def add_success(self, success: str, problem_id: str = "") -> None:
        if self.readonly:
            return
        self._timed_write(self._g.add_success, success, problem_id)
        self._track(success, "success", problem_id)

    def ingest_entry(self, text, category="insight", problem_id="", domain="general") -> None:
        fn = {"insight": self._g.add_insight, "failure": self._g.add_failure,
              "success": self._g.add_success}.get(category, self._g.add_insight)
        self._timed_write(fn, text, problem_id)
        self._track(text, category, problem_id)

    def apply_gradients_on_failure(self, failure_context="", domain="", llm_callable=None) -> None:
        try:
            self._g.apply_gradients_on_failure(failure_context, domain, llm_callable)
        except Exception:
            pass

    def apply_gradients_on_success(self, domain: str = "") -> None:
        try:
            self._g.apply_gradients_on_success(domain)
        except Exception:
            pass

    # ---- reads ----
    def get_summary(self) -> str:
        return self._timed_read(self._g.get_summary)

    def get_relevant(self, query, max_entries=3, query_embedding=None, domain_filter=None) -> str:
        # Git-native retrieval over FULL entry content: `git grep` across the
        # 'memory' branch tree (not just truncated commit subjects). Rank entry
        # files by how many distinct query keywords they contain. Falls back to
        # GitMemory's commit-message grep/pickaxe if content grep finds nothing.
        def _q():
            kws = [w for w in _keywords(query) if len(w) >= 4][:6]
            if not kws:
                return self._g.get_relevant(query, domain_filter)
            hits = {}  # file -> set(keywords matched)
            for kw in kws:
                try:
                    out = self._g.repo.git.grep("-i", "-l", "-e", kw, "memory", "--", "memory/")
                except Exception:
                    continue
                for line in out.splitlines():
                    # format: "memory:memory/insight_<h>.md"
                    path = line.split(":", 1)[-1].strip()
                    if path:
                        hits.setdefault(path, set()).add(kw)
            if not hits:
                return self._g.get_relevant(query, domain_filter)
            ranked = sorted(hits.items(), key=lambda kv: len(kv[1]), reverse=True)[:max_entries]
            lines = []
            for path, _matched in ranked:
                try:
                    content = self._g.repo.git.show(f"memory:{path}")
                except Exception:
                    continue
                lines.append(f"- {_strip_entry(content)}")
            return "\n".join(lines)
        return self._timed_read(_q)

    def storage_bytes(self) -> int:
        return _dir_bytes(self.session_dir)

    def to_dict(self):
        return {"backend": self.name, "entries": len(self._entries), "repo": self.session_dir}
