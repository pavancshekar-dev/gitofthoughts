"""
Three-Tier Adaptive Memory for GitOfThoughts.

Inspired by:
- Mem0: LLM-judged CRUD (ADD/UPDATE/DELETE/NONE) + semantic retrieval
- GEPA: Pareto strategy archive + execution trace reflection
- TextGrad: Textual gradient flow + momentum for strategy refinement

Entries store *generalizable strategies* (not problem logs). Retrieval uses
embedding-based cosine similarity with keyword fallback. Confidence is updated
via TextGrad-style gradients on success/failure.
"""
from __future__ import annotations

import hashlib
import math
import re
import string
from dataclasses import dataclass, field, asdict
from typing import List, Dict, Any, Optional, Callable, Tuple
from pathlib import Path
from datetime import datetime
import json
import os
import fcntl


# ---------------------------------------------------------------------------
# Stopwords for keyword extraction (common English words to ignore)
# ---------------------------------------------------------------------------
_STOPWORDS = frozenset(
    "a an the is are was were be been being have has had do does did will would "
    "shall should may might can could of in to for on with at by from as into "
    "through during before after above below between out off over under again "
    "further then once here there when where why how all both each few more most "
    "other some such no nor not only own same so than too very and but if or "
    "because until while about against it its this that these those i me my we "
    "our you your he him his she her they them their what which who whom".split()
)


# ---------------------------------------------------------------------------
# MemoryEntry dataclass
# ---------------------------------------------------------------------------
@dataclass
class MemoryEntry:
    """A single structured memory entry with confidence tracking."""
    id: str                            # SHA256[:16] of normalized content
    content: str                       # Generalizable strategy (not a problem log)
    category: str                      # "insight" | "failure" | "success"
    created_at: str                    # ISO timestamp
    updated_at: str                    # ISO timestamp of last refinement
    version: int = 1                   # Refinement count
    confidence: float = 0.5            # 0.0-1.0
    hit_count: int = 0                 # Times used when problem succeeded
    miss_count: int = 0                # Times used when problem failed
    gradients: List[str] = field(default_factory=list)       # Last 3 critiques
    source_problems: List[str] = field(default_factory=list) # Problem IDs
    domain: str = "general"            # "math", "physics", "cs", "general", etc.
    tags: List[str] = field(default_factory=list)             # e.g. ["algebra", "verification"]
    embedding: Optional[List[float]] = None                  # Sentence embedding for semantic retrieval
    active: bool = True                # False = soft-deleted (Mem0-style)

    def to_dict(self) -> Dict[str, Any]:
        d = asdict(self)
        # Skip embedding in serialization if None to save space
        if d.get('embedding') is None:
            d.pop('embedding', None)
        return d

    @classmethod
    def from_dict(cls, d: Dict[str, Any]) -> "MemoryEntry":
        return cls(**{k: v for k, v in d.items() if k in cls.__dataclass_fields__})


# ---------------------------------------------------------------------------
# Memory
# ---------------------------------------------------------------------------
class Memory:
    """
    Persistent memory system for storing reasoning insights.
    Backed by a .md file — survives across program runs with no entry limit.

    Features over the original:
    - MemoryEntry objects with confidence, hit/miss counts, gradients
    - Keyword-based deduplication (Jaccard similarity)
    - TextGrad-inspired gradient refinement on failure/success
    - Periodic consolidation (merge similar, retire low-confidence)
    - Backward-compatible load from legacy string-list format
    """

    def __init__(self, memory_file: Optional[str] = None, auto_save: bool = False,
                 max_working_size: int = 10, load_on_init: bool = False,
                 git_backed: bool = False, git_repo_dir: Optional[str] = None,
                 git_problem_id: Optional[str] = None):
        if memory_file is None:
            project_root = Path(__file__).parent.parent.parent
            memory_file = str(project_root / "memory.md")
        self.memory_file = memory_file
        self.auto_save = auto_save
        self.max_working_size = max_working_size
        self.load_on_init = load_on_init

        # Optional git backend — when set, delegates retrieval and add_* methods
        self._git = None
        if git_backed and git_repo_dir and git_problem_id:
            try:
                from src.utils.git_memory import GitMemory
                self._git = GitMemory(repo_dir=git_repo_dir, problem_id=git_problem_id)
            except Exception:
                pass

        # Structured entries (replaces plain string lists)
        self.entries: List[MemoryEntry] = []

        # Legacy lists kept as *views* for backward compat with get_summary callers
        self.best_paths: List[str] = []
        self.iteration_count: int = 0

        # Aggregate stats (unchanged from original)
        self.failure_patterns: Dict[str, int] = {}
        self.success_patterns: Dict[str, int] = {}
        self.problem_type_performance: Dict[str, List[bool]] = {}
        self.approach_reliability: Dict[str, float] = {}
        self.failure_details: List[Dict[str, Any]] = []
        self.success_details: List[Dict[str, Any]] = []

        self._dirty = False

        if self.load_on_init:
            self._load()

    # ------------------------------------------------------------------
    # Text normalization & keyword extraction
    # ------------------------------------------------------------------
    @staticmethod
    def _normalize_text(text: str) -> str:
        """Lowercase, strip punctuation/whitespace."""
        text = text.lower()
        text = text.translate(str.maketrans("", "", string.punctuation))
        return " ".join(text.split())

    @staticmethod
    def _extract_keywords(text: str) -> set:
        """Extract meaningful keywords (minus stopwords)."""
        normalized = Memory._normalize_text(text)
        words = set(re.findall(r"\b[a-z]{2,}\b", normalized))
        return words - _STOPWORDS

    @staticmethod
    def _content_hash(text: str) -> str:
        """SHA256[:16] of normalized content."""
        return hashlib.sha256(Memory._normalize_text(text).encode()).hexdigest()[:16]

    # ------------------------------------------------------------------
    # Embedding & cosine similarity (with keyword fallback)
    # ------------------------------------------------------------------
    @staticmethod
    def _cosine_similarity(a: List[float], b: List[float]) -> float:
        """Cosine similarity between two vectors."""
        dot = sum(x * y for x, y in zip(a, b))
        norm_a = math.sqrt(sum(x * x for x in a))
        norm_b = math.sqrt(sum(x * x for x in b))
        if norm_a == 0 or norm_b == 0:
            return 0.0
        return dot / (norm_a * norm_b)

    def _find_similar_by_embedding(
        self, embedding: List[float], category: Optional[str] = None, threshold: float = 0.75
    ) -> Optional[MemoryEntry]:
        """Find most similar active entry using cosine similarity on embeddings."""
        if not embedding:
            return None
        best_entry = None
        best_score = 0.0
        for entry in self.entries:
            if not entry.active:
                continue
            if category and entry.category != category:
                continue
            if entry.embedding is None:
                continue
            sim = self._cosine_similarity(embedding, entry.embedding)
            if sim >= threshold and sim > best_score:
                best_score = sim
                best_entry = entry
        return best_entry

    # ------------------------------------------------------------------
    # Strategy extraction prompt (Mem0-style LLM-judged CRUD)
    # ------------------------------------------------------------------
    STRATEGY_EXTRACTION_PROMPT = """You are a meta-learning system analyzing a problem-solving attempt.
Extract GENERALIZABLE reasoning strategies — NOT problem-specific facts or logs.

## Problem Context
- Domain: {domain}
- Subject: {subject}
- Question: {question}
- Predicted Answer: {predicted}
- Expected Answer: {expected}
- Outcome: {outcome}
- Judge Reasoning: {judge_reasoning}

## Existing Memory Strategies
{existing_strategies}

## Instructions
For each strategy you identify, decide one action:
- ADD: Genuinely new strategy not covered by existing memory
- UPDATE: Refines or extends an existing strategy (provide the existing_id)
- DELETE: An existing strategy is contradicted by this evidence (provide the existing_id)
- NONE: No meaningful change needed

Focus on:
1. What reasoning TECHNIQUE worked or failed (not the specific answer)
2. What VERIFICATION step was missing or helped
3. What DOMAIN KNOWLEDGE pattern is reusable
4. What COMMON MISTAKE to avoid in similar problems

Return valid JSON (and NOTHING else):
{{
  "strategies": [
    {{
      "action": "ADD|UPDATE|DELETE|NONE",
      "existing_id": null,
      "content": "strategy text (1-2 sentences, generalizable)",
      "category": "insight|failure|success",
      "domain": "{domain}",
      "tags": ["tag1", "tag2"]
    }}
  ]
}}"""

    def extract_strategies(
        self,
        question: str,
        predicted: str,
        expected: str,
        is_correct: bool,
        domain: str = "general",
        subject: str = "",
        judge_reasoning: str = "",
        llm_callable: Optional[Callable] = None,
    ) -> List[Dict[str, Any]]:
        """Extract generalizable strategies from a problem-solving attempt via LLM.

        Returns list of strategy dicts with 'action', 'content', 'category', etc.
        If no LLM callable, falls back to heuristic extraction.
        """
        outcome = "CORRECT" if is_correct else "INCORRECT"

        # Build existing strategies summary for the LLM
        existing_lines = []
        for i, entry in enumerate(self.entries):
            if not entry.active:
                continue
            existing_lines.append(
                f"  [{i}] id={entry.id} ({entry.category}, {entry.domain}): {entry.content}"
            )
        existing_str = "\n".join(existing_lines) if existing_lines else "  (none yet)"

        if llm_callable is not None:
            prompt = self.STRATEGY_EXTRACTION_PROMPT.format(
                domain=domain,
                subject=subject,
                question=question[:500],
                predicted=predicted[:300],
                expected=expected[:300],
                outcome=outcome,
                judge_reasoning=judge_reasoning[:300],
                existing_strategies=existing_str,
            )
            try:
                response = llm_callable(prompt)
                # Parse JSON from response (handle markdown code fences)
                text = response.strip()
                if text.startswith("```"):
                    text = re.sub(r"^```(?:json)?\s*", "", text)
                    text = re.sub(r"\s*```$", "", text)
                data = json.loads(text)
                return data.get("strategies", [])
            except (json.JSONDecodeError, Exception) as e:
                # Fall through to heuristic
                pass

        # Heuristic fallback: extract a basic strategy
        strategies = []
        if is_correct:
            strategies.append({
                "action": "ADD",
                "existing_id": None,
                "content": f"For {domain}/{subject} problems: the approach used here was effective. "
                           f"Verify answers match expected format before submitting.",
                "category": "success",
                "domain": domain,
                "tags": [domain.lower(), subject.lower()] if subject else [domain.lower()],
            })
        else:
            # Analyze what went wrong
            if not predicted or not predicted.strip():
                failure_desc = f"For {domain}/{subject} problems: ensure the solver produces an answer within the time limit. Empty answers indicate the approach was too slow or got stuck."
            elif predicted != expected:
                failure_desc = f"For {domain}/{subject} problems: verify intermediate steps carefully. The predicted answer diverged from expected, suggesting a reasoning or computation error."
            else:
                failure_desc = f"For {domain}/{subject} problems: review the solution methodology — the approach produced an incorrect result."
            strategies.append({
                "action": "ADD",
                "existing_id": None,
                "content": failure_desc,
                "category": "failure",
                "domain": domain,
                "tags": [domain.lower(), subject.lower()] if subject else [domain.lower()],
            })

        return strategies

    def apply_strategies(
        self,
        strategies: List[Dict[str, Any]],
        problem_id: str = "",
        embed_callable: Optional[Callable] = None,
    ) -> None:
        """Apply extracted strategies to memory (Mem0-style ADD/UPDATE/DELETE/NONE)."""
        for strat in strategies:
            action = strat.get("action", "NONE").upper()
            content = strat.get("content", "").strip()
            category = strat.get("category", "insight")
            domain = strat.get("domain", "general")
            tags = strat.get("tags", [])
            existing_id = strat.get("existing_id")

            if not content:
                continue

            if action == "ADD":
                # Compute embedding if available
                embedding = None
                if embed_callable:
                    try:
                        embedding = embed_callable(content)
                    except Exception:
                        pass
                # Check for duplicates before adding
                if embedding:
                    existing = self._find_similar_by_embedding(embedding, category, threshold=0.8)
                else:
                    keywords = self._extract_keywords(content)
                    existing = self._find_similar(keywords, category, threshold=0.7)

                if existing:
                    # Merge instead of duplicate
                    self._merge_entries(existing, content, problem_id)
                    existing.domain = domain
                    if tags:
                        existing.tags = list(set(existing.tags + tags))
                else:
                    now = datetime.now().isoformat()
                    entry = MemoryEntry(
                        id=self._content_hash(content),
                        content=content,
                        category=category,
                        created_at=now,
                        updated_at=now,
                        version=1,
                        confidence=0.5,
                        hit_count=1,
                        miss_count=0,
                        gradients=[],
                        source_problems=[problem_id] if problem_id else [],
                        domain=domain,
                        tags=tags,
                        embedding=embedding,
                        active=True,
                    )
                    self.entries.append(entry)
                self._dirty = True

            elif action == "UPDATE" and existing_id is not None:
                # Find the entry to update
                target = None
                for entry in self.entries:
                    if entry.id == existing_id:
                        target = entry
                        break
                if target:
                    target.content = content
                    target.id = self._content_hash(content)
                    target.version += 1
                    target.updated_at = datetime.now().isoformat()
                    target.domain = domain
                    if tags:
                        target.tags = list(set(target.tags + tags))
                    if problem_id and problem_id not in target.source_problems:
                        target.source_problems.append(problem_id)
                    # Re-embed
                    if embed_callable:
                        try:
                            target.embedding = embed_callable(content)
                        except Exception:
                            pass
                    self._dirty = True

            elif action == "DELETE" and existing_id is not None:
                # Soft-delete (Mem0-style)
                for entry in self.entries:
                    if entry.id == existing_id:
                        entry.active = False
                        entry.updated_at = datetime.now().isoformat()
                        self._dirty = True
                        break

            # NONE: do nothing

    # ------------------------------------------------------------------
    # Deduplication helpers
    # ------------------------------------------------------------------
    def _find_similar(self, keywords: set, category: str, threshold: float = 0.6) -> Optional[MemoryEntry]:
        """Find existing entry with Jaccard similarity above threshold."""
        if not keywords:
            return None
        best_entry = None
        best_score = 0.0
        for entry in self.entries:
            if entry.category != category:
                continue
            entry_kw = self._extract_keywords(entry.content)
            if not entry_kw:
                continue
            intersection = keywords & entry_kw
            union = keywords | entry_kw
            jaccard = len(intersection) / len(union) if union else 0.0
            if jaccard >= threshold and jaccard > best_score:
                best_score = jaccard
                best_entry = entry
        return best_entry

    def _merge_entries(self, existing: MemoryEntry, new_text: str, problem_id: str = "") -> None:
        """Merge new text into existing entry: keep longer/more detailed version."""
        now = datetime.now().isoformat()
        # Keep the more detailed content
        if len(new_text) > len(existing.content):
            existing.content = new_text
            existing.id = self._content_hash(new_text)
        existing.updated_at = now
        existing.version += 1
        existing.hit_count += 1
        if problem_id and problem_id not in existing.source_problems:
            existing.source_problems.append(problem_id)

    # ------------------------------------------------------------------
    # Core add methods (with dedup)
    # ------------------------------------------------------------------
    def _add_entry(self, text: str, category: str, problem_id: str = "") -> None:
        """Add an entry with deduplication."""
        if not text or not text.strip():
            return

        content_id = self._content_hash(text)

        # 1. Exact duplicate check
        for entry in self.entries:
            if entry.id == content_id and entry.category == category:
                entry.hit_count += 1
                entry.updated_at = datetime.now().isoformat()
                if problem_id and problem_id not in entry.source_problems:
                    entry.source_problems.append(problem_id)
                self._dirty = True
                return

        # 2. Semantic overlap check (Jaccard > 0.6)
        keywords = self._extract_keywords(text)
        similar = self._find_similar(keywords, category, threshold=0.6)
        if similar is not None:
            self._merge_entries(similar, text, problem_id)
            self._dirty = True
            return

        # 3. Truly novel — create new MemoryEntry
        now = datetime.now().isoformat()
        entry = MemoryEntry(
            id=content_id,
            content=text,
            category=category,
            created_at=now,
            updated_at=now,
            version=1,
            confidence=0.5,
            hit_count=1,
            miss_count=0,
            gradients=[],
            source_problems=[problem_id] if problem_id else [],
        )
        self.entries.append(entry)
        self._dirty = True

        if self.auto_save:
            self._save()

    def add_insight(self, insight: str, problem_id: str = "") -> None:
        """Add a successful reasoning insight (with dedup)."""
        if self._git:
            self._git.add_insight(insight, problem_id)
        self._add_entry(insight, "insight", problem_id)

    def add_failure(self, failure: str, problem_id: str = "") -> None:
        """Add a failed reasoning pattern to avoid (with dedup)."""
        if self._git:
            self._git.add_failure(failure, problem_id)
        self._add_entry(failure, "failure", problem_id)

    def add_success(self, success: str, problem_id: str = "") -> None:
        """Add a successful reasoning pattern (with dedup)."""
        if self._git:
            self._git.add_success(success, problem_id)
        self._add_entry(success, "success", problem_id)

    # ------------------------------------------------------------------
    # TextGrad-inspired gradient methods
    # ------------------------------------------------------------------
    def apply_gradients_on_failure(
        self, failure_context: str = "", domain: str = "", llm_callable: Callable = None
    ) -> None:
        """
        On failure: decrease confidence of relevant entries, store textual gradient.
        If llm_callable is provided and an entry accumulates 3+ gradients, refine it.

        Only penalizes entries in the same domain (or general entries).
        """
        for entry in self.entries:
            if not entry.active or entry.confidence <= 0.2:
                continue
            # Only penalize entries in the relevant domain
            if domain and entry.domain != "general" and entry.domain != domain:
                continue

            # Decrease confidence
            entry.confidence = max(0.0, entry.confidence - 0.1)
            entry.miss_count += 1
            entry.updated_at = datetime.now().isoformat()

            # Generate textual gradient (critique)
            gradient = f"[{domain}] Strategy didn't help: {failure_context[:200]}"
            entry.gradients.append(gradient)
            # Keep only last 3 gradients
            if len(entry.gradients) > 3:
                entry.gradients = entry.gradients[-3:]

            # If 3+ gradients accumulated and LLM available, refine
            if len(entry.gradients) >= 3 and llm_callable is not None:
                self._refine_entry(entry, llm_callable)

        self._dirty = True

    def apply_gradients_on_success(self, domain: str = "") -> None:
        """On success: increase confidence and hit_count for relevant entries."""
        for entry in self.entries:
            if not entry.active or entry.confidence <= 0.2:
                continue
            # Only boost entries in the relevant domain
            if domain and entry.domain != "general" and entry.domain != domain:
                continue
            entry.confidence = min(1.0, entry.confidence + 0.1)
            entry.hit_count += 1
            entry.updated_at = datetime.now().isoformat()
        self._dirty = True

    def _refine_entry(self, entry: MemoryEntry, llm_callable: Callable) -> None:
        """Use LLM to rewrite entry content based on accumulated gradients (TextGrad-style)."""
        gradients_text = "\n".join(f"- {g}" for g in entry.gradients)

        # Check for momentum: recurring themes in gradients suggest bigger changes needed
        recurring = len(entry.gradients) >= 3
        momentum_note = (
            "\nIMPORTANT: Similar feedback has recurred multiple times. "
            "Make a MORE SIGNIFICANT change to the strategy — the previous refinements were insufficient."
            if recurring else ""
        )

        prompt = (
            f"Refine this reasoning strategy based on recent problem-solving feedback.\n\n"
            f"Current strategy ({entry.category}, domain={entry.domain}): {entry.content}\n\n"
            f"Recent feedback (textual gradients):\n{gradients_text}\n"
            f"{momentum_note}\n"
            f"Rewrite the strategy to be more accurate and actionable. "
            f"It must be GENERALIZABLE (not specific to any single problem). "
            f"Keep it concise (1-2 sentences). Output ONLY the refined strategy text."
        )
        try:
            refined = llm_callable(prompt)
            if refined and len(refined.strip()) > 10:
                refined = refined.strip()
                # Strip thinking blocks from Qwen-style models
                import re
                refined = re.sub(r'<think>.*?</think>', '', refined, flags=re.DOTALL).strip()
                # If LLM returned full reasoning process, extract just the final strategy
                if 'Thinking Process:' in refined or 'Analyze the Request:' in refined:
                    lines = [l.strip() for l in refined.split('\n') if l.strip()]
                    # Take the last non-empty substantial line as the strategy
                    for line in reversed(lines):
                        if len(line) > 20 and not line.startswith('*') and not line.startswith('#'):
                            refined = line
                            break
                # Enforce max length — strategies should be concise
                if len(refined) > 300:
                    refined = refined[:300].rsplit('.', 1)[0] + '.'
                if len(refined) > 10:
                    entry.content = refined
                    entry.id = self._content_hash(entry.content)
                    entry.version += 1
                    entry.gradients = []
                    entry.updated_at = datetime.now().isoformat()
        except Exception:
            pass

    def consolidate(self, llm_callable: Callable = None) -> None:
        """
        Periodic consolidation (call every ~5 iterations):
        1. Soft-delete entries with confidence < 0.2 (Mem0-style, recoverable)
        2. Merge entries with high similarity within same category
        3. Optionally synthesize related entries via LLM (GEPA-style reflection)
        """
        # 1. Soft-delete low-confidence entries (don't hard-delete)
        for entry in self.entries:
            if entry.active and entry.confidence < 0.2:
                entry.active = False
                entry.updated_at = datetime.now().isoformat()

        # 2. Merge similar active entries within each category
        active_entries = [e for e in self.entries if e.active]
        for category in ("insight", "failure", "success"):
            cat_entries = [e for e in active_entries if e.category == category]
            merged_ids = set()
            for i, e1 in enumerate(cat_entries):
                if e1.id in merged_ids:
                    continue
                for e2 in cat_entries[i + 1:]:
                    if e2.id in merged_ids:
                        continue
                    # Use embedding similarity if available, else Jaccard
                    similar = False
                    if e1.embedding and e2.embedding:
                        sim = self._cosine_similarity(e1.embedding, e2.embedding)
                        similar = sim >= 0.85
                    else:
                        kw1 = self._extract_keywords(e1.content)
                        kw2 = self._extract_keywords(e2.content)
                        union = kw1 | kw2
                        if union:
                            jaccard = len(kw1 & kw2) / len(union)
                            similar = jaccard >= 0.7

                    if similar:
                        # Merge e2 into e1 — use LLM to synthesize if available
                        if llm_callable:
                            try:
                                synth_prompt = (
                                    f"Synthesize these two related strategies into one concise strategy (1-2 sentences):\n"
                                    f"1. {e1.content}\n"
                                    f"2. {e2.content}\n\n"
                                    f"Output ONLY the synthesized strategy text."
                                )
                                synthesized = llm_callable(synth_prompt)
                                if synthesized and len(synthesized.strip()) > 10:
                                    e1.content = synthesized.strip()
                                    e1.id = self._content_hash(e1.content)
                            except Exception:
                                pass
                        else:
                            self._merge_entries(e1, e2.content)

                        e1.confidence = max(e1.confidence, e2.confidence)
                        e1.hit_count += e2.hit_count
                        e1.miss_count += e2.miss_count
                        e1.tags = list(set(e1.tags + e2.tags))
                        for pid in e2.source_problems:
                            if pid not in e1.source_problems:
                                e1.source_problems.append(pid)
                        merged_ids.add(e2.id)

            # Soft-delete merged entries
            for entry in self.entries:
                if entry.id in merged_ids:
                    entry.active = False

        self._dirty = True

    # ------------------------------------------------------------------
    # Legacy public API (unchanged signatures)
    # ------------------------------------------------------------------
    def update_best_paths(self, path_ids: List[str]) -> None:
        self.best_paths = path_ids
        self._dirty = True
        if self.auto_save:
            self._save()

    def increment_iteration(self) -> None:
        self.iteration_count += 1
        self._dirty = True
        if self.auto_save:
            self._save()

    def record_failure(self, failure_type: str, failure_detail: Dict[str, Any]) -> None:
        self.failure_patterns[failure_type] = self.failure_patterns.get(failure_type, 0) + 1
        self.failure_details.append({
            'type': failure_type,
            'detail': failure_detail,
            'iteration': self.iteration_count
        })
        self._dirty = True
        if self.auto_save:
            self._save()

    def record_success(self, success_type: str, success_detail: Dict[str, Any]) -> None:
        self.success_patterns[success_type] = self.success_patterns.get(success_type, 0) + 1
        self.success_details.append({
            'type': success_type,
            'detail': success_detail,
            'iteration': self.iteration_count
        })
        self._dirty = True
        if self.auto_save:
            self._save()

    def record_problem_type_result(self, problem_type: str, success: bool) -> None:
        if problem_type not in self.problem_type_performance:
            self.problem_type_performance[problem_type] = []
        self.problem_type_performance[problem_type].append(success)
        self._dirty = True
        if self.auto_save:
            self._save()

    def update_approach_reliability(self, approach: str, success: bool) -> None:
        if approach not in self.approach_reliability:
            self.approach_reliability[approach] = 0.5
        current = self.approach_reliability[approach]
        success_val = 1.0 if success else 0.0
        self.approach_reliability[approach] = 0.8 * current + 0.2 * success_val
        self._dirty = True
        if self.auto_save:
            self._save()

    def save(self) -> None:
        """Explicitly save to disk (only if there are changes)."""
        if self._dirty:
            self._save()
            self._dirty = False

    def get_approach_skepticism(self, approach: str) -> float:
        if approach not in self.approach_reliability:
            return 0.0
        reliability = self.approach_reliability.get(approach, 0.5)
        return max(0.0, 1.0 - reliability) * 0.4

    # ------------------------------------------------------------------
    # get_summary — confidence-weighted, prioritized output
    # ------------------------------------------------------------------
    def get_summary(self) -> str:
        """
        Confidence-weighted, prioritized summary.
        When git_backed, prepends git history summary before the in-memory summary.
        """
        if self._git:
            git_summary = self._git.get_summary()
            legacy = self._legacy_get_summary()
            if git_summary and git_summary != "No memory insights yet.":
                return f"[GIT HISTORY]\n{git_summary}\n\n[SESSION]\n{legacy}"
            return legacy
        return self._legacy_get_summary()

    def _legacy_get_summary(self) -> str:
        """Original confidence-weighted summary from in-memory entries."""
        def _tag(conf: float) -> str:
            if conf >= 0.7:
                return "[HIGH]"
            elif conf >= 0.5:
                return "[MED]"
            return "[LOW]"

        def _sort_key(e: MemoryEntry) -> float:
            return e.confidence * max(e.hit_count, 1)

        active = [e for e in self.entries if e.active and e.confidence > 0.3]
        insights = sorted([e for e in active if e.category == "insight"], key=_sort_key, reverse=True)[:5]
        failures = sorted([e for e in active if e.category == "failure"], key=_sort_key, reverse=True)[:5]
        successes = sorted([e for e in active if e.category == "success"], key=_sort_key, reverse=True)[:3]

        summary: List[str] = []

        if insights:
            summary.append("INSIGHTS:")
            for i, e in enumerate(insights, 1):
                content = e.content[:200] if len(e.content) > 200 else e.content
                summary.append(f"  {i}. {_tag(e.confidence)} {content}")

        if successes:
            summary.append("\nSUCCESSFUL PATTERNS:")
            for i, e in enumerate(successes, 1):
                content = e.content[:200] if len(e.content) > 200 else e.content
                summary.append(f"  {i}. {_tag(e.confidence)} {content}")

        if failures:
            summary.append("\nFAILURES TO AVOID:")
            for i, e in enumerate(failures, 1):
                content = e.content[:200] if len(e.content) > 200 else e.content
                summary.append(f"  {i}. {_tag(e.confidence)} {content}")

        if self.best_paths:
            summary.append(f"\nBEST PATHS: {', '.join(self.best_paths)}")

        domain_stats = self.get_domain_stats_compact()
        if domain_stats:
            summary.append(f"\nDOMAIN PERFORMANCE: {domain_stats}")

        return "\n".join(summary) if summary else "No memory insights yet."

    def get_domain_stats_compact(self) -> str:
        """Compact one-line domain performance summary."""
        if not self.problem_type_performance:
            return ""
        parts = []
        for ptype, results in sorted(self.problem_type_performance.items()):
            total = len(results)
            wins = sum(results)
            parts.append(f"{ptype}: {wins}/{total}")
        return " | ".join(parts)

    # ------------------------------------------------------------------
    # get_relevant — query-based retrieval (for KV cache efficiency)
    # ------------------------------------------------------------------
    def get_relevant(
        self,
        query: str,
        max_entries: int = 3,
        query_embedding: Optional[List[float]] = None,
        domain_filter: Optional[str] = None,
    ) -> str:
        """Retrieve memory entries most relevant to the query.

        When git_backed, merges git-history results with in-memory results.
        """
        git_results = ""
        if self._git:
            git_results = self._git.get_relevant(query, domain=domain_filter)

        if not query or not self.entries:
            return git_results

        legacy = self._legacy_get_relevant(query, max_entries, query_embedding, domain_filter)
        if git_results and legacy:
            return f"{git_results}\n{legacy}"
        return git_results or legacy

    def _legacy_get_relevant(
        self,
        query: str,
        max_entries: int = 3,
        query_embedding: Optional[List[float]] = None,
        domain_filter: Optional[str] = None,
    ) -> str:
        """Original keyword/embedding retrieval from in-memory entries."""
        if not query or not self.entries:
            return ""

        # Score each active entry
        scored: List[Tuple[float, MemoryEntry]] = []
        has_embeddings = query_embedding is not None

        query_keywords = self._extract_keywords(query)

        for entry in self.entries:
            if not entry.active or entry.confidence <= 0.3:
                continue
            if domain_filter and entry.domain != domain_filter and entry.domain != "general":
                continue

            score = 0.0

            # Embedding-based scoring (primary if available)
            if has_embeddings and entry.embedding is not None:
                sim = self._cosine_similarity(query_embedding, entry.embedding)
                score = sim * entry.confidence
            elif query_keywords:
                # Keyword fallback
                entry_keywords = self._extract_keywords(entry.content)
                if entry_keywords:
                    overlap = len(query_keywords & entry_keywords)
                    if overlap > 0:
                        # Normalize by union size for better relevance
                        union = len(query_keywords | entry_keywords)
                        score = (overlap / union) * entry.confidence

            if score > 0:
                scored.append((score, entry))

        if not scored:
            # Fallback: return domain-filtered summary
            summary = self.get_summary()
            return summary[:300] if summary != "No memory insights yet." else ""

        scored.sort(key=lambda x: x[0], reverse=True)
        top = scored[:max_entries]

        def _tag(conf: float) -> str:
            if conf >= 0.7:
                return "[HIGH]"
            elif conf >= 0.5:
                return "[MED]"
            return "[LOW]"

        lines = []
        for _, entry in top:
            domain_label = f" [{entry.domain}]" if entry.domain != "general" else ""
            lines.append(f"- {_tag(entry.confidence)} ({entry.category}{domain_label}) {entry.content}")
        return "\n".join(lines)

    # ------------------------------------------------------------------
    # Convenience properties for backward compat
    # ------------------------------------------------------------------
    @property
    def insights(self) -> List[str]:
        return [e.content for e in self.entries if e.category == "insight"]

    @property
    def failures(self) -> List[str]:
        return [e.content for e in self.entries if e.category == "failure"]

    @property
    def successes(self) -> List[str]:
        return [e.content for e in self.entries if e.category == "success"]

    # ------------------------------------------------------------------
    # File I/O — with backward compatibility
    # ------------------------------------------------------------------
    def _load(self) -> None:
        """Load memory from .md file. Auto-detects legacy vs new format."""
        if not os.path.exists(self.memory_file):
            return
        try:
            with open(self.memory_file, 'r') as f:
                content = f.read()
            marker_start = "<!-- JSON_DATA_START -->"
            marker_end = "<!-- JSON_DATA_END -->"
            idx_s = content.find(marker_start)
            idx_e = content.find(marker_end)
            if idx_s == -1 or idx_e == -1:
                return
            json_str = content[idx_s + len(marker_start):idx_e].strip()
            data = json.loads(json_str)

            # Load aggregate stats
            self.failure_patterns = data.get("failure_patterns", {})
            self.success_patterns = data.get("success_patterns", {})
            self.problem_type_performance = data.get("problem_type_performance", {})
            self.approach_reliability = data.get("approach_reliability", {})
            self.failure_details = data.get("failure_details", [])
            self.success_details = data.get("success_details", [])
            self.iteration_count = data.get("iteration_count", 0)
            self.best_paths = data.get("best_paths", [])

            # --- Detect format ---
            if "entries" in data and isinstance(data["entries"], list):
                # New format: structured MemoryEntry dicts
                for d in data["entries"][-self.max_working_size * 3:]:
                    try:
                        self.entries.append(MemoryEntry.from_dict(d))
                    except Exception:
                        continue
            else:
                # Legacy format: plain string lists → auto-convert
                now = datetime.now().isoformat()
                for text in data.get("insights", [])[-self.max_working_size:]:
                    self.entries.append(MemoryEntry(
                        id=self._content_hash(text), content=text, category="insight",
                        created_at=now, updated_at=now,
                    ))
                for text in data.get("failures", [])[-self.max_working_size:]:
                    self.entries.append(MemoryEntry(
                        id=self._content_hash(text), content=text, category="failure",
                        created_at=now, updated_at=now,
                    ))
                for text in data.get("successes", [])[-self.max_working_size:]:
                    self.entries.append(MemoryEntry(
                        id=self._content_hash(text), content=text, category="success",
                        created_at=now, updated_at=now,
                    ))

        except (json.JSONDecodeError, IOError):
            pass  # Start fresh if corrupted

    def _save(self) -> None:
        """Persist current memory state to .md file with confidence scores."""
        now = datetime.now().strftime("%Y-%m-%d %H:%M:%S")
        lines: List[str] = []
        lines.append("# GitOfThoughts Memory")
        lines.append(f"\n_Last updated: {now}_\n")

        def _tag(conf: float) -> str:
            if conf >= 0.7:
                return "[HIGH]"
            elif conf >= 0.5:
                return "[MED]"
            return "[LOW]"

        # --- Insights (active only in human-readable section) ---
        insight_entries = [e for e in self.entries if e.category == "insight" and e.active]
        lines.append("## Insights")
        if insight_entries:
            for i, e in enumerate(insight_entries, 1):
                domain_label = f" [{e.domain}]" if e.domain != "general" else ""
                lines.append(f"{i}. {_tag(e.confidence)} (v{e.version}, conf={e.confidence:.2f}{domain_label}) {e.content}")
        else:
            lines.append("_No insights yet._")

        # --- Successes ---
        success_entries = [e for e in self.entries if e.category == "success" and e.active]
        lines.append("\n## Successes")
        if success_entries:
            for i, e in enumerate(success_entries, 1):
                domain_label = f" [{e.domain}]" if e.domain != "general" else ""
                lines.append(f"{i}. {_tag(e.confidence)} (v{e.version}, conf={e.confidence:.2f}{domain_label}) {e.content}")
        else:
            lines.append("_No successes recorded yet._")

        # --- Failures ---
        failure_entries = [e for e in self.entries if e.category == "failure" and e.active]
        lines.append("\n## Failures to Avoid")
        if failure_entries:
            for i, e in enumerate(failure_entries, 1):
                domain_label = f" [{e.domain}]" if e.domain != "general" else ""
                lines.append(f"{i}. {_tag(e.confidence)} (v{e.version}, conf={e.confidence:.2f}{domain_label}) {e.content}")
        else:
            lines.append("_No failures recorded yet._")

        # --- Best Paths ---
        lines.append("\n## Best Paths")
        if self.best_paths:
            lines.append(", ".join(self.best_paths))
        else:
            lines.append("_None yet._")

        # --- Approach Reliability ---
        lines.append("\n## Approach Reliability")
        if self.approach_reliability:
            for approach, score in sorted(self.approach_reliability.items(), key=lambda x: x[1], reverse=True):
                lines.append(f"- **{approach}**: {score:.2f}")
        else:
            lines.append("_No approach data yet._")

        # --- Problem Type Performance ---
        lines.append("\n## Problem Type Performance")
        if self.problem_type_performance:
            for ptype, results in self.problem_type_performance.items():
                total = len(results)
                wins = sum(results)
                rate = (wins / total * 100) if total > 0 else 0
                lines.append(f"- **{ptype}**: {wins}/{total} ({rate:.0f}%)")
        else:
            lines.append("_No problem type data yet._")

        # --- Detailed Success Records ---
        lines.append("\n## Detailed Success Records")
        if self.success_details:
            for rec in self.success_details:
                pid = rec.get('detail', {}).get('problem_id', '?')
                stype = rec.get('type', 'unknown')
                approach = rec.get('detail', {}).get('approach', '?')
                lines.append(f"- Problem `{pid}` | type: {stype} | approach: {approach}")
        else:
            lines.append("_No detailed success records yet._")

        # --- Detailed Failure Records ---
        lines.append("\n## Detailed Failure Records")
        if self.failure_details:
            for rec in self.failure_details:
                pid = rec.get('detail', {}).get('problem_id', '?')
                ftype = rec.get('type', 'unknown')
                approach = rec.get('detail', {}).get('approach', '?')
                lines.append(f"- Problem `{pid}` | type: {ftype} | approach: {approach}")
        else:
            lines.append("_No detailed failure records yet._")

        # --- Stats ---
        active_count = sum(1 for e in self.entries if e.active)
        inactive_count = len(self.entries) - active_count
        lines.append(f"\n## Stats")
        lines.append(f"- Total iterations: {self.iteration_count}")
        lines.append(f"- Active entries: {active_count} (+ {inactive_count} soft-deleted)")
        lines.append(f"- Strategies: {len(insight_entries)}")
        lines.append(f"- Successes: {len(success_entries)}")
        lines.append(f"- Failures: {len(failure_entries)}")
        lines.append(f"- Detailed success records: {len(self.success_details)}")
        lines.append(f"- Detailed failure records: {len(self.failure_details)}")

        # --- Hidden JSON block for structured reload ---
        data = {
            "entries": [e.to_dict() for e in self.entries],
            "best_paths": self.best_paths,
            "iteration_count": self.iteration_count,
            "failure_patterns": self.failure_patterns,
            "success_patterns": self.success_patterns,
            "problem_type_performance": self.problem_type_performance,
            "approach_reliability": self.approach_reliability,
            "failure_details": self.failure_details,
            "success_details": self.success_details,
        }
        lines.append("\n<!-- JSON_DATA_START -->")
        lines.append(json.dumps(data, indent=2))
        lines.append("<!-- JSON_DATA_END -->")

        md_content = "\n".join(lines) + "\n"

        # Atomic write with file lock
        tmp_path = self.memory_file + ".tmp"
        with open(tmp_path, 'w') as f:
            fcntl.flock(f.fileno(), fcntl.LOCK_EX)
            f.write(md_content)
            f.flush()
            os.fsync(f.fileno())
            fcntl.flock(f.fileno(), fcntl.LOCK_UN)
        os.replace(tmp_path, self.memory_file)

    # ------------------------------------------------------------------
    # Remaining public API
    # ------------------------------------------------------------------
    def to_dict(self) -> Dict[str, Any]:
        return {
            "entries": len(self.entries),
            "insights": self.insights,
            "failures": self.failures,
            "successes": self.successes,
            "best_paths": self.best_paths,
            "iterations": self.iteration_count,
            "failure_patterns": self.failure_patterns,
            "success_patterns": self.success_patterns,
            "problem_type_performance": self.problem_type_performance,
            "approach_reliability": self.approach_reliability,
            "total_failures": len(self.failure_details),
            "total_successes": len(self.success_details),
        }

    def clear(self) -> None:
        """Clear all memory (both in-memory and file)."""
        self.entries.clear()
        self.best_paths.clear()
        self.iteration_count = 0
        self.failure_patterns.clear()
        self.success_patterns.clear()
        self.problem_type_performance.clear()
        self.approach_reliability.clear()
        self.failure_details.clear()
        self.success_details.clear()
        self._dirty = True
        self._save()

    def __del__(self):
        if hasattr(self, '_dirty') and self._dirty:
            try:
                self._save()
            except Exception:
                pass

    def __repr__(self) -> str:
        return (f"Memory(entries={len(self.entries)}, "
                f"iterations={self.iteration_count}, "
                f"file={self.memory_file})")
