"""ThoughtRepo — git IS the state and memory store.

Mapping (the whole point of the library):
    problem / run            -> a git repo
    a reasoning node / step  -> a commit with REAL parent pointers (a true DAG)
    an exploration path      -> a branch  (explore/<id>)
    a decomposed subtask     -> a branch  (feat/<id>)
    a parallel try           -> a git worktree on that branch
    combining results        -> a real `git merge` (LLM/union merge driver on conflict)
    scores / status          -> git notes + tags + commit trailers
    memory retrieval         -> git log --grep / pickaxe -S

Every mutating method is guarded by a re-entrant lock so the LocalThreadExecutor
can drive many worktrees concurrently without corrupting shared refs/index. The
slow part (the coding agent) runs *outside* these methods, so locking the fast
git plumbing costs almost nothing and keeps the repo consistent.
"""
from __future__ import annotations

import json
import shutil
import threading
from pathlib import Path
from typing import Any, Optional

from got.gitcmd import git, git_ok
from got.schema import MemoryHit, MergeResult, Node

# Files written into a node's commit (its structured, git-persisted I/O).
INPUT_FILE = "node/input.json"
OUTPUT_FILE = "node/output.json"
THOUGHT_FILE = "node/thought.md"
# Result files get the LLM/union merge driver applied on conflict.
MERGE_DRIVEN = [OUTPUT_FILE, THOUGHT_FILE]


class ThoughtRepo:
    def __init__(self, root: str | Path, problem_id: str, merge_driver: str | None = None):
        # absolute paths: git worktree add resolves paths against the repo cwd,
        # so a relative path would be misplaced.
        self.root = (Path(root) / problem_id).resolve()
        self.problem_id = problem_id
        self.wt_root = self.root.parent / f"{problem_id}__worktrees"
        self._lock = threading.RLock()
        # merge_driver: dotted path "module:func" used by the registered git driver.
        self._merge_driver = merge_driver or "got.merge_driver:reconcile"

    # ---- lifecycle ---------------------------------------------------------
    def init(self, problem: str, author: str = "GitOfThoughts <got@local>") -> str:
        with self._lock:
            self.root.mkdir(parents=True, exist_ok=True)
            if not (self.root / ".git").exists():
                git(self.root, "init", "-q", "-b", "main")
                name, email = self._split_author(author)
                git(self.root, "config", "user.name", name)
                git(self.root, "config", "user.email", email)
                self._install_merge_driver()
            # idempotent: if this problem repo already has a root, reuse it so a
            # resumed run keeps the SAME root commit (explore branches stay valid).
            existing = git(self.root, "rev-parse", "--verify", "-q", "refs/tags/root",
                           check=False)
            if existing:
                return existing
            (self.root / "node").mkdir(exist_ok=True)
            files = {
                "problem.md": f"# Problem\n\n{problem}\n",
                INPUT_FILE: json.dumps({"problem": problem}, indent=2),
            }
            sha = self._write_commit(self.root, files, "🌱 root: problem analysis",
                                     trailers={"NodeId": "root", "Kind": "root"})
            self.tag(sha, "root")
            # a persistent cross-run memory branch
            if not self._branch_exists("memory"):
                git(self.root, "branch", "memory")
            return sha

    def _install_merge_driver(self) -> None:
        """Register a custom git merge driver so `git merge` reconciles result files."""
        import sys
        mod_func = self._merge_driver
        # Absolute python + absolute script path: the git subprocess has neither our
        # PATH nor PYTHONPATH, so bare `python -m got...` would silently fail. Run the
        # file directly; merge_driver._load_resolver falls back to its local reconcile
        # if the dotted resolver can't be imported.
        driver_py = Path(__file__).resolve().parent / "merge_driver.py"
        driver_cmd = (
            f'"{sys.executable}" "{driver_py}" "%O" "%A" "%B" "{mod_func}"'
        )
        git(self.root, "config", "merge.gotmerge.name", "GitOfThoughts result merge")
        git(self.root, "config", "merge.gotmerge.driver", driver_cmd)
        # Use .git/info/attributes (not a working-tree .gitattributes): it is shared
        # across ALL worktrees and needs no commit, so the driver fires in the
        # throwaway merge worktrees too.
        info = self.root / ".git" / "info"
        info.mkdir(parents=True, exist_ok=True)
        lines = [f"{p} merge=gotmerge\n" for p in MERGE_DRIVEN]
        (info / "attributes").write_text("".join(lines))

    # ---- branches / worktrees ---------------------------------------------
    def head(self, ref: str = "HEAD") -> str:
        return git(self.root, "rev-parse", ref)

    def create_branch(self, name: str, at: str) -> None:
        with self._lock:
            if self._branch_exists(name):
                git(self.root, "branch", "-f", name, at)
            else:
                git(self.root, "branch", name, at)

    def add_worktree(self, branch: str, at: str) -> Path:
        """Create ``branch`` at commit ``at`` and check it out in a fresh worktree."""
        with self._lock:
            self.wt_root.mkdir(parents=True, exist_ok=True)
            safe = branch.replace("/", "__")
            path = self.wt_root / safe
            if path.exists():
                self.remove_worktree(path)
            if self._branch_exists(branch):
                git(self.root, "worktree", "add", "-q", "--force", str(path), branch)
                # `--` disambiguates revision from pathspec: a ref like "memory"
                # is otherwise ambiguous when a path of the same name exists.
                git(path, "reset", "-q", "--hard", at, "--")
            else:
                git(self.root, "worktree", "add", "-q", "-b", branch, str(path), at)
            return path

    def remove_worktree(self, path: Path) -> None:
        with self._lock:
            git_ok(self.root, "worktree", "remove", "--force", str(path))
            if path.exists():
                shutil.rmtree(path, ignore_errors=True)
            git_ok(self.root, "worktree", "prune")

    # ---- committing nodes --------------------------------------------------
    def commit_node(self, work: Path, node: Node, message: str | None = None) -> str:
        """Stage + commit whatever the harness produced in worktree ``work``.

        The node's structured input/output/thought are written alongside the
        agent's file changes, so the commit is a complete, typed record.
        """
        with self._lock:
            res = node.result
            (work / "node").mkdir(exist_ok=True)
            files = {
                INPUT_FILE: json.dumps(node.task.model_dump(), indent=2, default=str),
                OUTPUT_FILE: json.dumps(
                    res.model_dump() if res else {}, indent=2, default=str
                ),
                THOUGHT_FILE: (res.text if res else "") + "\n",
            }
            msg = message or self._node_message(node)
            sha = self._write_commit(work, files, msg, trailers=node.trailers(),
                                     stage_all=True)
            # scores as a git note on the commit
            if res:
                self.add_note(sha, self._score_note(res))
            return sha

    def merge(self, into: str, sources: list[str], message: str,
              at: str | None = None) -> MergeResult:
        """Real `git merge` of ``sources`` into ``into`` (creates multi-parent commits).

        Conflicts in result files are auto-resolved by the registered merge driver.
        Returns a MergeResult with the final sha.
        """
        with self._lock:
            wt = self.add_worktree(into, at or into)
            conflicted: list[str] = []
            resolved: list[str] = []
            try:
                for src in sources:
                    ok = git_ok(wt, "merge", "--no-edit", "-m", message,
                                "-X", "theirs", src)
                    if not ok:
                        # driver couldn't fully resolve -> record conflicts, take union
                        status = git(wt, "diff", "--name-only", "--diff-filter=U",
                                     check=False)
                        conflicted += [f for f in status.splitlines() if f]
                        git_ok(wt, "add", "-A")
                        git_ok(wt, "commit", "--no-edit", "-m", f"{message} (forced)")
                    else:
                        resolved += sources
                sha = git(wt, "rev-parse", "HEAD")
                return MergeResult(ok=not conflicted, sha=sha,
                                   conflicted_files=sorted(set(conflicted)),
                                   driver_resolved=sorted(set(resolved)),
                                   message=message)
            finally:
                self.remove_worktree(wt)

    # ---- durable resume ----------------------------------------------------
    def find_node_commit(self, branch: str, parent_sha: str) -> Optional[str]:
        """Return the tip of ``branch`` iff it's an already-completed node off
        ``parent_sha`` (a child commit carrying node/output.json). Else None.

        This is how a crashed run resumes: git already durably holds the work.
        """
        with self._lock:
            if not self._branch_exists(branch):
                return None
            tip = git(self.root, "rev-parse", branch, check=False)
            if not tip:
                return None
            line = git(self.root, "rev-list", "--parents", "-n", "1", tip, check=False)
            parents = line.split()[1:] if line else []
            if parent_sha not in parents:
                return None
            if not git_ok(self.root, "cat-file", "-e", f"{tip}:{OUTPUT_FILE}"):
                return None
            return tip

    def load_result(self, sha: str):
        """Reconstruct a NodeResult from a committed node (for resume)."""
        from got.schema import NodeResult
        raw = git(self.root, "show", f"{sha}:{OUTPUT_FILE}", check=False)
        try:
            data = json.loads(raw)
            data["commit_sha"] = sha
            return NodeResult.model_validate(data)
        except (json.JSONDecodeError, ValueError):
            return NodeResult(ok=True, commit_sha=sha)

    # ---- notes / tags ------------------------------------------------------
    def add_note(self, sha: str, text: str) -> None:
        with self._lock:
            git_ok(self.root, "notes", "add", "-f", "-m", text, sha)

    def tag(self, sha: str, name: str) -> None:
        with self._lock:
            git_ok(self.root, "tag", "-f", name, sha)

    # ---- memory ------------------------------------------------------------
    def remember(self, category: str, text: str) -> None:
        """Append a lesson onto the persistent `memory` branch."""
        with self._lock:
            wt = self.add_worktree("memory", "memory")
            try:
                mem = wt / "memory"
                mem.mkdir(exist_ok=True)
                key = abs(hash(text)) % (10**8)
                (mem / f"{category}_{key}.md").write_text(text + "\n")
                git(wt, "add", "-A")
                git(wt, "commit", "-q", "-m", f"🧠 {category}: {text[:60]}")
            finally:
                self.remove_worktree(wt)

    def search_memory(self, query: str, limit: int = 5) -> list[MemoryHit]:
        """git log --grep + pickaxe over all refs."""
        with self._lock:
            hits: list[MemoryHit] = []
            seen: set[str] = set()
            for keyword in [w for w in query.split() if len(w) > 3][:5]:
                out = git(self.root, "log", "--all", "-i", f"--grep={keyword}",
                          "--pretty=format:%H\t%s", check=False)
                for line in out.splitlines():
                    if "\t" not in line:
                        continue
                    sha, subj = line.split("\t", 1)
                    if sha in seen:
                        continue
                    seen.add(sha)
                    hits.append(MemoryHit(sha=sha, subject=subj, snippet=subj, score=1.0))
                    if len(hits) >= limit:
                        return hits
            return hits

    # ---- DAG export (for the UI) ------------------------------------------
    def dag(self) -> dict[str, Any]:
        """Return the full commit DAG + refs for visualization."""
        with self._lock:
            out = git(self.root, "log", "--exclude=refs/notes/*", "--all",
                      "--pretty=format:%H|%P|%s|%D", "--topo-order", check=False)
            nodes = []
            for line in out.splitlines():
                parts = line.split("|")
                if len(parts) < 3:
                    continue
                sha, parents, subj = parts[0], parts[1], parts[2]
                refs = parts[3] if len(parts) > 3 else ""
                note = git(self.root, "notes", "show", sha, check=False)
                nodes.append({
                    "sha": sha,
                    "short": sha[:8],
                    "parents": [p for p in parents.split() if p],
                    "subject": subj,
                    "refs": [r.strip() for r in refs.split(",") if r.strip()],
                    "note": note,
                })
            return {"problem_id": self.problem_id, "nodes": nodes}

    def diff(self, sha: str, max_chars: int = 8000) -> str:
        with self._lock:
            d = git(self.root, "show", "--format=", "--no-color", sha, check=False)
            return d[:max_chars]

    def show(self, sha: str) -> dict[str, Any]:
        with self._lock:
            def cat(path):
                return git(self.root, "show", f"{sha}:{path}", check=False)
            return {
                "sha": sha,
                "subject": git(self.root, "log", "-1", "--pretty=%s", sha),
                "body": git(self.root, "log", "-1", "--pretty=%b", sha),
                "input": cat(INPUT_FILE),
                "output": cat(OUTPUT_FILE),
                "thought": cat(THOUGHT_FILE),
                "note": git(self.root, "notes", "show", sha, check=False),
                "diff": git(self.root, "show", "--stat", "--format=", sha, check=False),
            }

    # ---- internals ---------------------------------------------------------
    def _write_commit(self, work: Path, files: dict[str, str], message: str,
                      trailers: dict[str, str] | None = None,
                      stage_all: bool = False) -> str:
        for rel, content in files.items():
            p = work / rel
            p.parent.mkdir(parents=True, exist_ok=True)
            p.write_text(content)
        if stage_all:
            git(work, "add", "-A")
        else:
            git(work, "add", *files.keys())
        full = message
        if trailers:
            full += "\n\n" + "\n".join(f"{k}: {v}" for k, v in trailers.items())
        git(work, "commit", "-q", "--allow-empty", "-m", full)
        return git(work, "rev-parse", "HEAD")

    def _node_message(self, node: Node) -> str:
        score = node.result.score if node.result else 0.0
        preview = (node.result.text[:60] if node.result else node.task.prompt[:60])
        emoji = {"root": "🌱", "explore": "🌿", "feat": "🔧",
                 "merge": "🔀", "solution": "✅"}.get(node.kind.value, "🌿")
        return f"{emoji} {node.kind.value}[{node.id}] score={score:.2f} {preview}".strip()

    def _score_note(self, res) -> str:
        kv = {"score": round(res.score, 4), **{k: round(v, 4) for k, v in res.scores.items()}}
        return " ".join(f"{k}={v}" for k, v in kv.items())

    def _branch_exists(self, name: str) -> bool:
        return git_ok(self.root, "show-ref", "--verify", "--quiet", f"refs/heads/{name}")

    @staticmethod
    def _split_author(author: str) -> tuple[str, str]:
        if "<" in author and ">" in author:
            name = author.split("<")[0].strip()
            email = author.split("<")[1].split(">")[0].strip()
            return name or "GitOfThoughts", email or "got@local"
        return author, "got@local"
