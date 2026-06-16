---
name: gitofthoughts
description: >
  Run git-native, parallel, durable reasoning over a hard problem or coding task.
  Use when the user wants to explore several approaches at once and keep the best,
  decompose a task into subtasks and integrate them, run a tree-of-thoughts /
  best-of-N search, drive multiple coding-agent attempts and MERGE the results, or
  resume a reasoning run that crashed. Every attempt is a real git branch explored
  in its own worktree; combining results is a real git merge; the whole run is
  durable (resumable from git). Triggers: "try N approaches and merge", "explore
  this in parallel branches", "tree search this", "decompose and integrate",
  "best of N", "resume the reasoning run".
---

# GitOfThoughts

A git-native reasoning substrate: **problem = repo, reasoning step = commit (real
parents), parallel try = git worktree, compose = git merge, any coding agent = a
node's worker.** The reasoning loop is a meta-loop over coding agents.

## Where it lives
Package `got` at `/data/pavan/research/#research_2.0/gitofthoughts/v2`.
Run it with that repo's venv, e.g.:

```bash
cd /data/pavan/research/#research_2.0/gitofthoughts/v2
PYTHONPATH=. .venv/bin/python -m got.cli "<problem>" [options]
```
(Or `pip install -e .` there to get the `got` / `got-ui` commands on PATH.)

## When to use which strategy
- **tree_search** — explore K independent attempts in parallel, score them, keep
  the best (optionally go deeper), merge the winner to `main`. Best for: one hard
  question, best-of-N, MCQ (argue one option per branch).
- **workflow_dag** — split into subtasks, work each on its own `feat/` branch in
  parallel, then merge all into `main`. Best for: build/refactor tasks with parts.

## How to run

Tree search, 4 parallel branches, real coding agent doing each node:
```bash
PYTHONPATH=. .venv/bin/python -m got.cli "Fix the failing auth test" \
    --strategy tree_search --harness claude_cli --k 4 --depth 1
```

Best-of-N on a question with a known answer (deterministic mock harness, offline):
```bash
PYTHONPATH=. .venv/bin/python -m got.cli "What is 17*3?" --gold 51 --k 4 --depth 2
```

Decompose + integrate:
```bash
PYTHONPATH=. .venv/bin/python -m got.cli "Build a JSON parser" \
    --strategy workflow_dag --harness claude_cli \
    --subtask "tokenizer" --subtask "grammar" --subtask "tests"
```

Resume a crashed run (reuses already-committed nodes from git):
```bash
PYTHONPATH=. .venv/bin/python -m got.cli "<same problem>" --id <problem_id> --resume
```

### Options
`--strategy {tree_search,workflow_dag}` · `--harness {mock,claude_cli,aider,codex,openhands,goose}`
· `--k <branches>` · `--depth <levels>` · `--gold <answer>` · `--subtask <text>` (repeatable)
· `--resume --id <problem_id>` · `--workers <n>` · `--root <dir>`

Pick `--harness claude_cli` for real coding/answering; `mock` for a free offline
dry run. Adapters only run if their CLI is installed (check the run output).

## From Python
```python
from got.engine import Engine
out = Engine(harness="claude_cli", strategy="tree_search").run(
    "Optimize this function", config={"k": 4, "max_depth": 1})
print(out["best_answer"], out["solution_sha"])
```

## Inspect a run as plain git
The CLI prints the run's `problem_id` and repo path. Then:
```bash
git -C runs/<problem_id> log --all --graph --oneline --decorate   # the reasoning DAG
git -C runs/<problem_id> show <sha>:node/output.json              # a node's typed result
git -C runs/<problem_id> show <sha>:node/thought.md               # its reasoning
git -C runs/<problem_id> log --all --grep=<keyword>               # memory search
```
Branches `explore/*` and `feat/*` are the attempts; tags `best` / `solution` mark
the winner; the winner is merged into `main`.

## Visual UI
For an interactive, watch-it-build view: `./run_ui.sh` then open http://localhost:8400.

## Notes
- Each run is its own git repo under `runs/<problem_id>/` — safe and inspectable.
- Don't pass secrets in the problem text (it's committed to the run repo).
- Durable production execution (crash-resume across machines) can use the optional
  Hatchet executor; the default local executor already resumes from git on one host.
