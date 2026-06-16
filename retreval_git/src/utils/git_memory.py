"""
Git-backed memory and reasoning tree for GitOfThoughts.

Each problem session gets a git repo where:
- Tree nodes become commits on the master branch (one per scored node)
- Persistent insights/failures/successes live on the 'memory' branch
- Tags label nodes as 'success_X', 'failed_X', or 'best'
"""
from __future__ import annotations

import hashlib
import json
import re
from datetime import datetime
from pathlib import Path
from typing import Any, List, Optional

try:
    import git as gitpython
    HAS_GIT = True
except ImportError:
    HAS_GIT = False


class GitMemory:
    """
    Git-backed storage for reasoning tree nodes and cross-session memory.

    Repository layout per problem ({repo_dir}/{problem_id}/):
      .git/
      problem.md      — initialized with problem_id
      thought.md      — overwritten on each node commit
      scores.json     — overwritten on each node commit
      trace.jsonl     — overwritten on each node commit
      metadata.json   — overwritten on each node commit
      memory/         — written on 'memory' branch (insights/failures/successes)

    Branches:
      master  — session tree (scored node commits, one per node)
      memory  — persistent cross-session memory entries
    """

    def __init__(self, repo_dir: str, problem_id: str, remote: Optional[str] = None):
        if not HAS_GIT:
            raise ImportError("gitpython is required: pip install gitpython>=3.1.40")

        self.problem_id = problem_id
        self.remote = remote

        session_dir = Path(repo_dir) / problem_id
        session_dir.mkdir(parents=True, exist_ok=True)
        self.session_dir = session_dir

        if (session_dir / '.git').exists():
            self.repo = gitpython.Repo(str(session_dir))
        else:
            self.repo = gitpython.Repo.init(str(session_dir))
            with self.repo.config_writer() as cfg:
                cfg.set_value("user", "name", "GitOfThoughts")
                cfg.set_value("user", "email", "retreval@research.local")
            # Initial commit on master to establish branch history
            init_file = session_dir / 'problem.md'
            init_file.write_text(
                f"# Problem: {problem_id}\n\n"
                f"Initialized: {datetime.now().isoformat()}\n",
                encoding='utf-8',
            )
            self.repo.index.add(['problem.md'])
            self.repo.index.commit(
                f"INIT: {problem_id}\n\nProblemId: {problem_id}\n"
                f"CreatedAt: {datetime.now().isoformat()}\n"
            )
            # Create memory branch off this initial commit
            self.repo.create_head('memory')

    # ------------------------------------------------------------------
    # Session tree operations
    # ------------------------------------------------------------------

    def commit_node(self, node: dict, react_traces: list, scores: dict) -> str:
        """Write node files and commit to session repo. Returns commit SHA or ''."""
        try:
            node_id = node.get('id', 'unknown')
            thought = node.get('thought', '')
            depth = node.get('depth', 0)
            parent_id = node.get('parent_id', '')
            domain = node.get('domain', 'general')
            tags = node.get('tags', [])
            refinement_count = node.get('refinement_count', 0)
            rationale = ''
            if isinstance(node.get('metadata'), dict):
                rationale = node['metadata'].get('score_rationale', '')

            combined = float(scores.get('combined', 0.0))
            local_s = float(scores.get('local', 0.0))
            cross_s = float(scores.get('cross', 0.0))

            (self.session_dir / 'thought.md').write_text(thought, encoding='utf-8')
            (self.session_dir / 'scores.json').write_text(json.dumps({
                'local_score': local_s,
                'cross_score': cross_s,
                'combined_score': combined,
                'rationale': rationale,
                'complexity': node.get('complexity', 1),
            }, indent=2), encoding='utf-8')
            (self.session_dir / 'trace.jsonl').write_text(
                '\n'.join(json.dumps(step) for step in react_traces),
                encoding='utf-8',
            )
            (self.session_dir / 'metadata.json').write_text(json.dumps({
                'node_id': node_id,
                'parent_id': parent_id,
                'depth': depth,
                'domain': domain,
                'tags': tags,
                'refinement_count': refinement_count,
                'problem_id': self.problem_id,
            }, indent=2), encoding='utf-8')

            self.repo.index.add(['thought.md', 'scores.json', 'trace.jsonl', 'metadata.json'])

            thought_preview = thought[:60].replace('\n', ' ').strip()
            msg = (
                f"[NODE:{node_id}] [SCORE:{combined:.2f}] {thought_preview}\n\n"
                f"Domain: {domain}\n"
                f"Tags: {','.join(tags) if tags else 'none'}\n"
                f"Refinement: {refinement_count}\n"
                f"Status: scored\n"
                f"NodeId: {node_id}\n"
                f"ParentId: {parent_id}\n"
                f"ProblemId: {self.problem_id}\n"
            )
            commit = self.repo.index.commit(msg)

            # Attach scores as git notes (non-destructive metadata, no history rewrite)
            try:
                self.repo.git.notes(
                    'add', '-f', '-m',
                    f"confidence=0.5 local={local_s:.3f} cross={cross_s:.3f} "
                    f"combined={combined:.3f} domain={domain}",
                    commit.hexsha,
                )
            except Exception:
                pass

            return commit.hexsha
        except Exception:
            return ''

    def tag_node(self, node_id: str, tag: str) -> None:
        """Tag HEAD with {tag}_{node_id} (e.g. 'failed_A1', 'success_B2', 'best')."""
        try:
            tag_name = f"{tag}_{node_id}".replace('/', '_')
            existing = {t.name for t in self.repo.tags}
            if tag == 'best' and tag_name in existing:
                self.repo.delete_tag(tag_name)
            if tag_name not in existing or tag == 'best':
                self.repo.create_tag(tag_name)
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Memory branch operations
    # ------------------------------------------------------------------

    def _active_branch(self) -> str:
        try:
            return self.repo.active_branch.name
        except Exception:
            return 'master'

    def _checkout(self, branch: str) -> None:
        try:
            self.repo.git.checkout(branch)
        except Exception:
            pass

    def add_insight(self, text: str, problem_id: str = '') -> None:
        self._add_memory_entry(text, 'INSIGHT', problem_id)

    def add_failure(self, text: str, problem_id: str = '') -> None:
        self._add_memory_entry(text, 'FAILURE', problem_id)

    def add_success(self, text: str, problem_id: str = '') -> None:
        self._add_memory_entry(text, 'SUCCESS', problem_id)

    def _add_memory_entry(self, text: str, category: str, problem_id: str = '') -> None:
        if not text or not text.strip():
            return
        prev_branch = self._active_branch()
        try:
            self._checkout('memory')
            h = hashlib.sha256(text.encode()).hexdigest()[:8]
            mem_dir = self.session_dir / 'memory'
            mem_dir.mkdir(exist_ok=True)
            entry_file = mem_dir / f'{category.lower()}_{h}.md'
            entry_file.write_text(
                f"# [{category}]\n\n{text}\n\n"
                f"---\nProblemId: {problem_id}\nCreatedAt: {datetime.now().isoformat()}\n",
                encoding='utf-8',
            )
            rel_path = str(entry_file.relative_to(self.session_dir))
            self.repo.index.add([rel_path])
            self.repo.index.commit(
                f"[{category}] {text[:60]}\n\n"
                f"Category: {category.lower()}\nProblemId: {problem_id}\n"
            )
        except Exception:
            pass
        finally:
            self._checkout(prev_branch)

    # ------------------------------------------------------------------
    # Memory retrieval
    # ------------------------------------------------------------------

    def get_summary(self) -> str:
        """Summarize memory from git log --all (both master tree and memory branch)."""
        try:
            log_out = self.repo.git.log('--all', '--pretty=format:%s%n%b', '-50')
            if not log_out.strip():
                return "No memory insights yet."

            insights, failures, successes = [], [], []
            for line in log_out.split('\n'):
                line = line.strip()
                if not line:
                    continue
                if '[INSIGHT]' in line:
                    insights.append(re.sub(r'\[INSIGHT\]\s*', '', line)[:200])
                elif '[FAILURE]' in line:
                    failures.append(re.sub(r'\[FAILURE\]\s*', '', line)[:200])
                elif '[SUCCESS]' in line:
                    successes.append(re.sub(r'\[SUCCESS\]\s*', '', line)[:200])
                elif '[NODE:' in line:
                    m = re.search(r'\[SCORE:([\d.]+)\]', line)
                    if m and float(m.group(1)) >= 0.7:
                        content = re.sub(r'\[NODE:[^\]]+\]\s*\[SCORE:[^\]]+\]\s*', '', line).strip()
                        if content:
                            insights.append(content[:200])

            parts: List[str] = []
            if insights[:5]:
                parts.append("INSIGHTS:")
                parts.extend(f"  {i+1}. {s}" for i, s in enumerate(insights[:5]))
            if successes[:3]:
                parts.append("\nSUCCESSFUL PATTERNS:")
                parts.extend(f"  {i+1}. {s}" for i, s in enumerate(successes[:3]))
            if failures[:5]:
                parts.append("\nFAILURES TO AVOID:")
                parts.extend(f"  {i+1}. {s}" for i, s in enumerate(failures[:5]))
            return '\n'.join(parts) if parts else "No memory insights yet."
        except Exception:
            return "No memory insights yet."

    def get_relevant(self, query: str, domain: Optional[str] = None) -> str:
        """grep + pickaxe search through git history for relevant entries."""
        if not query:
            return ""
        results: List[str] = []
        keywords = [w for w in query.split() if len(w) >= 3][:5]
        try:
            for kw in keywords:
                try:
                    out = self.repo.git.log('--all', f'--grep={kw}', '--pretty=format:%s', '-5')
                    for line in out.split('\n'):
                        line = line.strip()
                        if line and line not in results:
                            results.append(line)
                except Exception:
                    pass
            # Pickaxe: search file content changes
            try:
                q = query[:50].replace("'", "").replace('"', '')
                out = self.repo.git.log('--all', f'-S{q}', '--pretty=format:%s', '-3')
                for line in out.split('\n'):
                    line = line.strip()
                    if line and line not in results:
                        results.append(line)
            except Exception:
                pass
        except Exception:
            pass

        if not results:
            return ""
        if domain:
            filtered = [r for r in results if domain.lower() in r.lower()]
            if filtered:
                results = filtered

        lines = []
        for r in results[:5]:
            r = re.sub(r'\[NODE:[^\]]+\]\s*\[SCORE:[^\]]+\]\s*', '', r).strip()
            if r:
                lines.append(f"- {r[:200]}")
        return '\n'.join(lines)

    # ------------------------------------------------------------------
    # Gradient methods via git notes
    # ------------------------------------------------------------------

    def apply_gradients_on_failure(self, failure_context: Any = '',
                                    domain: str = '', llm_callable=None) -> None:
        try:
            commits = list(self.repo.iter_commits('HEAD', max_count=3))
            for c in commits:
                try:
                    self.repo.git.notes('append', '-m',
                        f"failure[{domain}]: {str(failure_context)[:80]}", c.hexsha)
                except Exception:
                    pass
        except Exception:
            pass

    def apply_gradients_on_success(self, domain: str = '') -> None:
        try:
            commits = list(self.repo.iter_commits('HEAD', max_count=3))
            for c in commits:
                try:
                    self.repo.git.notes('append', '-m', f"success[{domain}]", c.hexsha)
                except Exception:
                    pass
        except Exception:
            pass

    # ------------------------------------------------------------------
    # Visualization and remote sync
    # ------------------------------------------------------------------

    def get_exploration_history(self) -> str:
        """Return compact git log --graph for debugging."""
        try:
            return self.repo.git.log('--all', '--oneline', '--graph', '-20')
        except Exception:
            return ""

    def export_tree_as_dot(self) -> str:
        """Export session tree as graphviz dot format."""
        try:
            log = self.repo.git.log('--all', '--pretty=format:%H %P %s', '--topo-order')
            lines = ['digraph reasoning_tree {', '  rankdir=TB;']
            for entry in log.strip().split('\n'):
                parts = entry.split(' ', 2)
                if not parts:
                    continue
                sha = parts[0][:8]
                parent = parts[1][:8] if len(parts) > 1 and parts[1] else ''
                label = (parts[2][:40] if len(parts) > 2 else sha).replace('"', '\\"')
                lines.append(f'  "{sha}" [label="{label}"];')
                if parent and parent != sha:
                    lines.append(f'  "{parent}" -> "{sha}";')
            lines.append('}')
            return '\n'.join(lines)
        except Exception:
            return 'digraph reasoning_tree {}'

    def push(self) -> None:
        if self.remote:
            try:
                self.repo.git.push(self.remote, 'memory')
            except Exception:
                pass

    def pull(self) -> None:
        if self.remote:
            try:
                self.repo.git.fetch(self.remote)
                self.repo.git.merge(f'{self.remote}/memory')
            except Exception:
                pass
