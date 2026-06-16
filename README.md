# GitOfThoughts

**An honest empirical study of git as a reasoning and memory substrate for LLM agents.**

Paper: [`got_v4.pdf`](got_v4.pdf) · Results log: [`v2/RESULTS.md`](v2/RESULTS.md) · Future work: [`retreval_git/FUTURE_WORK.md`](retreval_git/FUTURE_WORK.md)

---

## The central idea

Each reasoning step is a real git commit. Parallel attempts are git worktrees. Combining results is a real `git merge`. Memory retrieval is `git log --grep`.

```
problem / run          →  a git repo
a reasoning step       →  a commit (real parent pointers — true DAG)
an exploration path    →  a branch        (explore/<id>)
a decomposed subtask   →  a branch        (feat/<id>)
a parallel attempt     →  a git worktree
combining results      →  git merge (custom driver averages scores, unions text)
scores / status        →  git notes + tags + commit trailers
memory retrieval       →  git log --grep / pickaxe -S
```

Any run is inspectable as plain git:
```bash
git -C runs/<problem_id> log --all --graph --oneline --decorate   # reasoning DAG
git -C runs/<problem_id> show <sha>:node/output.json              # a node's typed output
git -C runs/<problem_id> log --all --grep=energy                  # memory search
```

---

## Key findings (the honest result)

| Finding | Result |
|---|---|
| Memory substrates on GPQA-Diamond (n=98) | All substrates (git/vector/markdown/graph) within noise vs none |
| Memory substrates on MATH-500 (n=500) | All ns; only lever is self-consistency +3.4pp* |
| Near-identical recurrence (cosine ≥ 0.85) | **+12–28pp*** (strong signal) |
| Same-method/different-number transfer (3a) | −4.1 ns on 7B; −3.6 ns on 32B (null replicates) |
| Scale (32B vs 7B) on recurrence | Doubles copyability gain, does NOT unlock method transfer |
| Hatchet durable execution overhead | +249 ms/node for crash-resume |

**τ ≈ 0.8 cosine is a copyability threshold**, not method-abstraction. Git's real value is **auditability, provenance, diff, and merge at accuracy parity** — not a retrieval boost.

Full tables with 95% CIs: [`v2/RESULTS.md`](v2/RESULTS.md).

---

## Repository structure

```
gitofthoughts/
├── v2/                      # GitOfThoughts v2 engine + all benchmarks
│   ├── got/                 #   Core system
│   │   ├── engine.py        #     Top-level Engine (wires strategy+executor+harness)
│   │   ├── repo.py          #     ThoughtRepo: git-backed durable storage
│   │   ├── schema.py        #     Node / NodeTask / NodeResult / RunEvent types
│   │   ├── merge_driver.py  #     Custom git merge driver (avg scores, union text)
│   │   ├── gitcmd.py        #     Thin subprocess wrapper around git
│   │   ├── strategy/        #     TreeSearch (beam) · WorkflowDAG (feature branches)
│   │   ├── executor/        #     LocalThreadExecutor · HatchetExecutor (durable)
│   │   ├── harness/         #     VLLMHarness · MockHarness · ClaudeCLI · Command
│   │   ├── server.py        #     FastAPI demo UI (live DAG viewer)
│   │   └── cli.py           #     `got` CLI entry point
│   ├── benchmarks/          #   All eval runners and analysis scripts
│   ├── results/             #   Result CSVs + summary MDs (reproducible)
│   ├── tests/               #   26 pytest tests
│   ├── demos/               #   crash_resume.py demo
│   └── RESULTS.md           #   Authoritative results log with 95% CIs
│
├── retreval_git/            # Memory backends (5 impls) + paper source
│   ├── src/
│   │   ├── utils/backends/  #   none · markdown · vector · git · graph
│   │   ├── agents/          #   vanilla_memory_agent · self_consistency · react_executor
│   │   ├── clients/         #   vllm · openai · gemini · ollama
│   │   └── tools/           #   scoring · synthesis · planning · refinement
│   ├── benchmarks/          #   run_gpqa · run_math500 · run_experiment · analyze
│   ├── paper/               #   gitofthoughts_v2.tex · figs/ (LaTeX source)
│   ├── results/             #   GPQA-Diamond + MATH-500 CSVs
│   ├── FUTURE_WORK.md       #   Prioritized next experiments
│   ├── GPQA_DIAMOND_RESULTS.md
│   ├── requirements.txt
│   └── serve_vllm.sh        #   Start vLLM (Qwen2.5-7B on :8000)
│
├── orchestra/               # Typed/durable orchestration framework (separate)
│   ├── orchestra/           #   agent · patterns · runtime · state · workflow
│   ├── benchmarks/          #   eval_gpqa · analyze
│   ├── examples/            #   single · sequential · parallel · iterative
│   ├── tests/               #   test_orchestra.py
│   ├── EVAL.md              #   Functional + accuracy evaluation
│   └── pyproject.toml
│
├── got_v4.pdf               # Latest paper PDF
└── git_agent.png            # Architecture diagram
```

---

## Quick start — GoT engine (v2)

**Requirements**: Python ≥ 3.10, git ≥ 2.5 (for worktrees).

```bash
cd v2
python -m venv .venv && source .venv/bin/activate
pip install -e .          # pydantic, fastapi, uvicorn (core only)

# Zero-config demo UI (MockHarness, no model needed)
./run_ui.sh               # → http://localhost:8400

# Headless CLI (MockHarness)
PYTHONPATH=. python -m got.cli "What is 17 * 3?" --gold 51 --k 4 --depth 2

# With a real agent (needs claude CLI installed)
PYTHONPATH=. python -m got.cli "Fix the bug in utils.py" --harness claude_cli

# Multi-step workflow
PYTHONPATH=. python -m got.cli "Build a parser" --strategy workflow_dag \
    --subtask "lexer" --subtask "grammar" --subtask "tests"
```

Or from Python:
```python
from got.engine import Engine
eng = Engine(harness="mock", strategy="tree_search")
out = eng.run("A ball is thrown up at 20 m/s; max height? (g=10)",
              config={"k": 4, "max_depth": 2})
print(out["best_answer"], out["solution_sha"])
```

Run the tests:
```bash
PYTHONPATH=. python -m pytest -q    # 26 tests: DAG, worktrees, merge driver, strategies
```

---

## Quick start — memory backends + benchmarks (retreval_git)

**Requirements**: vLLM on `:8000` serving Qwen2.5-7B-Instruct (or any OpenAI-compatible endpoint).

```bash
cd retreval_git
pip install -r requirements.txt   # torch, chromadb, sentence-transformers, gitpython, …

# Start the model (separate shell — needs GPU)
bash serve_vllm.sh

# Smoke test all 5 memory backends
python benchmarks/smoke_test.py

# Full GPQA-Diamond evaluation (n=98, all 5 backends)
python benchmarks/run_gpqa.py --n 98 --out results/gpqa_out.csv

# MATH-500 (n=500, memory + self-consistency)
python benchmarks/run_math500.py --n 500 --out results/math_out.csv

# Analyze + print CIs
python benchmarks/analyze_experiment.py results/gpqa_out.csv
```

Memory backend is selected via `MEMORY_BACKEND={none,markdown,vector,git,graph}`.

---

## Reproducing the paper results

All raw CSVs are in `v2/results/` and `retreval_git/results/`. The analysis scripts
reproduce tables and figures from those CSVs without re-running inference.

```bash
# RQ1+RQ2 — aggregation arms
cd v2 && python benchmarks/got_analyze.py --tag rq12 --baseline single

# Memory substrate on MATH-500
python benchmarks/analyze_math.py --csv results/math_mem_q25_long.csv

# Recurrence sweep (τ ≈ 0.8 threshold)
python benchmarks/analyze_recur.py --csv results/math_recur_q25_long.csv

# Method-transfer test
python benchmarks/analyze_recur.py --csv results/math_method_q25_long.csv
```

To re-run inference (needs vLLM + GPU):
```bash
# Set env
export VLLM_BASE_URL=http://localhost:8000/v1
export VLLM_MODEL=Qwen/Qwen2.5-7B-Instruct

# Memory arms (GPQA)
python benchmarks/run_gpqa_memory.py --n 98 --tag mem_gpqa_repro

# Recurrence sweep
python benchmarks/run_math_recurrence.py --n 200 --tag recur_repro
```

---

## Quick start — Orchestra orchestration framework

```bash
cd orchestra
pip install -e .

# Examples
python examples/example_01_single_agent.py
python examples/example_02_sequential.py
python examples/example_03_parallel.py
python examples/example_04_iterative.py

# Tests
python -m pytest -q
```

See [`orchestra/EVAL.md`](orchestra/EVAL.md) for the accuracy evaluation (GPQA-Diamond, 3 arms).

---

## Model setup

All experiments used **Qwen2.5-7B-Instruct** (or Qwen2.5-32B-Instruct-AWQ for the 3c scale test) via vLLM:

```bash
# Download model
bash retreval_git/dl_model.sh

# Serve (adjust GPU utilization to fit your card)
VLLM_USE_FLASHINFER_SAMPLER=0 vllm serve Qwen/Qwen2.5-7B-Instruct \
  --port 8000 --max-model-len 32768 --gpu-memory-utilization 0.85 \
  --enable-prefix-caching --dtype bfloat16 --enforce-eager

# Auto-restart watchdog
bash retreval_git/watchdog_vllm.sh
```

**Note**: `enable_thinking` is a Qwen3-only chat-template parameter — gate it behind a `qwen3` model-name check.

---

## Honesty discipline

Every accuracy claim in this repo carries a paired bootstrap 95% CI. Results where the CI
crosses zero are marked **ns** (not significant). We documented and retracted a +15pp→+1pp
non-replication and an extraction bug that falsely blamed synthesis. The pre-registered
decision rules are committed in commit history before any model runs.

---

## Citation

```bibtex
@article{gitofthoughts2025,
  title   = {GitOfThoughts: Git as a Reasoning and Memory Substrate for LLM Agents},
  author  = {Pavan Shekar},
  year    = {2025},
  url     = {https://github.com/pavancshekar-dev/gitofthoughts}
}
```
