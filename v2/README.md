# GitOfThoughts

**A git-native, agent-agnostic, durable reasoning substrate.**

The reasoning process *is* a git repository. A problem is a repo, a reasoning step
is a commit (with real parents — a true DAG), parallel attempts are **worktrees**,
combining results is a real **`git merge`**, and any coding agent can do a node's work.

```
problem / run          ->  a git repo
a reasoning step        ->  a commit with REAL parent pointers (a true DAG)
an exploration path     ->  a branch        (explore/<id>)
a decomposed subtask    ->  a branch        (feat/<id>)
a parallel try          ->  a git worktree on that branch
combining results       ->  a real `git merge` (LLM/union merge driver on conflict)
scores / status         ->  git notes + tags + commit trailers
memory retrieval        ->  git log --grep / pickaxe -S
```

The reasoning algorithm is a **meta-loop over coding agents**, not a hardcoded LLM
call — so ReTreVal-style tree search is just one *strategy* over the substrate.

## Architecture (layers)

```
Strategies     TreeSearch (ToT) · WorkflowDAG · (autoresearch loop …)   build the node DAG
Executor       LocalThreadExecutor (concurrent worktrees) · HatchetExecutor (durable)
Harness        AgentHarness.run(task, workdir) -> NodeResult            does a node's work
               mock · claude_cli · (aider · openhands · codex …)
Git substrate  ThoughtRepo: repo=problem, commit=node, branch=path,     state + memory
               worktree=parallel try, merge=compose, notes/tags=scores
```

## Quick start

```bash
./run_ui.sh                       # UI at http://localhost:8400  (zero config, mock harness)
```

Or headless:

```bash
PYTHONPATH=. .venv/bin/python -m got.cli "What is 17 * 3?" --gold 51 --k 4 --depth 2
PYTHONPATH=. .venv/bin/python -m got.cli "Fix the bug in utils.py" --harness claude_cli
PYTHONPATH=. .venv/bin/python -m got.cli "Build a parser" --strategy workflow_dag \
    --subtask "lexer" --subtask "grammar" --subtask "tests"
```

Or from Python:

```python
from got.engine import Engine
eng = Engine(harness="mock", strategy="tree_search")     # or harness="claude_cli"
out = eng.run("A ball is thrown up at 20 m/s; max height? (g=10)", config={"k": 4, "max_depth": 2})
print(out["best_answer"], out["solution_sha"])
```

Inspect any run as plain git:

```bash
git -C runs/<problem_id> log --all --graph --oneline --decorate   # the reasoning DAG
git -C runs/<problem_id> show <sha>:node/output.json              # a node's typed output
git -C runs/<problem_id> log --all --grep=energy                  # memory search
```

## The UI

`./run_ui.sh` → enter a problem, pick a **strategy** (tree_search / workflow_dag) and a
**harness** (mock / claude_cli), set branch count *k* and depth, and Run. You watch nodes
stream in and see the **git DAG** build live — parallel `explore/*` branches fanning out,
the winner merged into `main` as `solution`. Click any node to inspect its structured
input / output / scores / diff.

## Harnesses (any coding agent)

A node's work is delegated to an `AgentHarness` (`got/harness/`). Built in:
- **mock** — deterministic, offline; for tests and the zero-config demo.
- **claude_cli** — real `claude -p` headless agent, runs inside the node's worktree.

Adding one is implementing `run(task: NodeTask, workdir: Path) -> NodeResult`. The
framework owns committing (it diffs `HEAD_before..after`), so harnesses that only edit
files and harnesses that self-commit are handled uniformly. Stubs for aider / openhands /
codex follow the same interface.

## Executors

- **LocalThreadExecutor** (default) — sibling nodes run **concurrently**, each in its own
  git worktree. No external infra. This is what the tests exercise.
- **HatchetExecutor** (optional, `pip install hatchet-sdk` + a running Hatchet engine) —
  each node is a durable task, so a crashed/restarted worker resumes the run. Side effects
  (worktree, agent, commit) live in the idempotent task; branch/worktree names are derived
  from the node id so retries overwrite cleanly. See `got/executor/hatchet_exec.py`.

## Tests

```bash
PYTHONPATH=. .venv/bin/python -m pytest -q
```

Covers: real-parent DAG, parallel worktrees not corrupting the repo, the merge driver
reconciling conflicting result files, true concurrency (a barrier harness), strategy
end-to-end, and clean failure handling.

## Claude Code skill

Drive the framework from inside Claude Code (e.g. "try 4 approaches and merge the
best", "decompose and integrate", "resume the crashed run"):

```bash
chmod +x skill/install.sh && ./skill/install.sh         # ~/.claude/skills/
# or  ./skill/install.sh --project   for ./.claude/skills/
```

Then invoke `/gitofthoughts`. See `skill/gitofthoughts/SKILL.md`.

## Durable / crash-resume

Every node is a durable git commit, so a crashed run resumes from git — no infra:

```bash
.venv/bin/python demos/crash_resume.py     # kills a run mid-flight, then resumes it
# in your own runs:  --id <problem_id> --resume   reuses already-committed nodes
```

The optional `HatchetExecutor` adds cross-machine durable execution (needs a Hatchet
engine + Postgres); the default local executor already resumes from git on one host.

## Status / roadmap

Done: git substrate · mock + real (claude_cli) harness · generic CommandHarness +
aider/openhands/codex/goose adapters · concurrent-worktree executor · tree_search +
workflow_dag strategies · live UI · working merge driver · **git-backed crash-resume** ·
**Claude Code skill** · 26 tests.
Next: deepen the Hatchet durable path into strategy-as-workflow with a cross-machine
crash-resume test · an autoresearch-loop strategy · real-agent benchmarking (GPQA arm).
