# GitOfThoughts

**Tree-of-Thoughts reasoning where the reasoning tree *is* a git repository.**

Every reasoning step is a git commit. Scores are git notes. Wins/losses are git tags. Looking things up in memory is `git log --grep`. Backtracking is `git checkout`.

---

## Results — GPQA-Diamond (graduate-level science MCQ)

Model: Qwen3.5-9B · 100 questions · same gold answers across all arms · fairness-audited, no answer leakage.

| Approach | Accuracy |
|---|:---:|
| Vanilla Qwen3.5-9B | 33% |
| v3 (5× self-consistency) | 34% |
| **GitOfThoughts (this repo)** | **47%** |

**+14 points over vanilla, +13 over v3.**

- On the questions it had time to finish, accuracy was **87%** (47 / 54) — the lower headline is purely a wall-clock issue (timeouts), not a reasoning issue.
- By domain: **Physics 76%**, **Biology 67%** (Chemistry lags at 22% — long multi-step synthesis chains ran out of time).
- The win comes from **MCQ-aware tree expansion**: the agent spawns 4 branches, one arguing *for* each of A/B/C/D, then commits to the strongest.

Full breakdown, confusion matrix, and fairness audits: [`GPQA_DIAMOND_RESULTS.md`](GPQA_DIAMOND_RESULTS.md)

---

## The idea in one picture

```
git commit   →  a reasoning step (the "thought")
git notes    →  its scores (local / cross / combined)
git tags     →  success / failed
branches     →  different lines of reasoning
git log      →  searching memory
```

The git DAG you get after a run literally *is* the agent's reasoning tree — you can browse it with plain git.

---

## Quick start

```bash
pip install gitpython google-generativeai langgraph langchain-core python-dotenv sympy pulp

# .env has GIT_MEMORY=1 and your provider key already
python3 src/agents/agent_main.py \
  --prompt "A ball is thrown upward at 20 m/s. How high does it go?" \
  --iters 2 \
  --save results/my_run.json
```

## Look at the reasoning tree

```bash
# The reasoning tree as a git graph
git -C results/git_trees/<id> log --all --oneline --graph

# The best node's full reasoning
git -C results/git_trees/<id> show HEAD:thought.md

# Search memory by keyword
git -C results/git_trees/<id> log --all --grep="calculus"

# Which nodes succeeded / failed
git -C results/git_trees/<id> tag -l
```

## What a run produces

```
results/git_trees/<problem_id>/
  .git/          ← the reasoning tree itself
  thought.md     ← best node's final reasoning
  scores.json    ← {local, cross, combined}
  trace.jsonl    ← step-by-step ReAct trace
  metadata.json  ← node_id, parent_id, depth, domain
```

---

## Key files

| File | Role |
|---|---|
| `src/utils/git_memory.py` | Core: a git repo per problem; commit / tag / search |
| `src/utils/git_tree.py` | Tree ops: commit_node, tag_node, export as dot |
| `src/utils/memory.py` | Memory system, delegates to the git backend |
| `src/tools/scoring.py` | Commits a node after it's scored |
| `src/tools/feedback.py` | Tags a node success / failed |
| `src/agents/agent_langgraph.py` | Wires the git tree into the LangGraph pipeline |
| `src/agents/agent_main.py` | CLI: `--prompt`, `--iters`, `--save`, `--log-file` |

## Settings (`.env`)

| Variable | Default | What it does |
|---|---|---|
| `GIT_MEMORY` | `1` | Turn the git tree on/off |
| `GIT_TREES_DIR` | `results/git_trees` | Where per-problem repos go |
| `LLM_PROVIDER` | `gemini` | `gemini` \| `openai` \| `vllm` \| `ollama` |

## Reproduce the GPQA results

```bash
# 1. serve the model (separate shell)
VLLM_USE_FLASHINFER_SAMPLER=0 vllm serve Qwen/Qwen3.5-9B \
  --port 8000 --max-model-len 32768 --gpu-memory-utilization 0.85 \
  --enable-prefix-caching --dtype bfloat16 --enforce-eager --language-model-only

# 2. run all three arms
NUM=100 bash benchmarks/run_all_arms.sh

# 3. audit fairness (no answer leakage)
python benchmarks/fairness_audit.py
```
