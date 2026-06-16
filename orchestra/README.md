# Agent Orchestra

**A typed, durable, composable orchestration layer for AI agents.** Not another agent
framework — a typed coordination layer *between* existing agents (Claude Code, Codex, raw
APIs, local vLLM). The glue, not the foundations.

> Durability via a pluggable runtime · typed state via Pydantic deltas on an append-only
> ledger · composable patterns that share the Agent protocol (Composite). v0.1.

## Why
Multi-agent workflows are powerful but fragile: composing them (hand-off, parallelism,
retry, patterns like iterative refinement) means reinventing infra every time — crashes
lose progress, state leaks between agents as unstructured strings, common patterns get
rebuilt from scratch. Orchestra fixes the coordination layer once.

## Install / test
```bash
pip install -e ".[dev]"          # pydantic only (+ pytest for dev)
pytest -q                        # 10 tests, fully offline (MockBackend)
python examples/example_02_sequential.py            # offline demo
ORCHESTRA_BACKEND=vllm python examples/example_02_sequential.py   # real model
```

## Hello world (the whole thing)
```python
from orchestra import Agent, Workflow, State, Delta, Sequential, LocalCheckpointRuntime
from orchestra.backends.agents import VLLMBackend

class TaskState(State):
    task: str; plan: str = ""; code: str = ""

class PlanDelta(Delta):
    writes = {"plan"}; plan: str
class CodeDelta(Delta):
    writes = {"code"}; code: str

be = VLLMBackend()
planner = Agent("planner", be, input_schema=TaskState, output_schema=PlanDelta,
                instruction="Plan the implementation.")
coder   = Agent("coder",   be, input_schema=TaskState, output_schema=CodeDelta,
                instruction="Write the code.")

wf = Workflow(TaskState, Sequential(planner, coder),
              runtime=LocalCheckpointRuntime("runs/hello.json"))
final = await wf.run(TaskState(task="Build a CLI for word-count"))
# Durable (crashes resume), typed (Pydantic at every boundary), ~20 lines.
```

## The five-layer stack (all pluggable)
| Layer | Role | v0.1 |
|---|---|---|
| **4 · Meta-patterns** | composable orchestration (`Sequential`, `Parallel`, `IterativeRefinement`, …) | these three; statically type-checked at construction |
| **3 · Typed state & memory** | immutable append-only ledger of typed `Delta`s; token-bounded context | `State`/`Delta`/`Ledger`/`ContextStrategy.priority` |
| **2 · Environment state** | fork/snapshot/merge backends | LocalFS (protocol defined; GitWorktree/forkd later) |
| **1 · Durability runtime** | checkpoint, replay, crash-resume | `LocalCheckpointRuntime` (real); `HatchetRuntime` adapter stubbed |
| **0 · Agent harnesses** | the LLM engines behind one `invoke()` | `Mock`, `VLLM`; `ClaudeCode`/`Anthropic` adapters (available if CLI/key present) |

## Core ideas
- **State is an append-only ledger.** Agents read a snapshot and return a **`Delta`** (a typed
  diff with a declared `writes` set); deltas fold into state; nothing is overwritten. Markovian
  agents → unit-testable (mock state in, assert delta out).
- **Composite.** Every `Pattern` has the same protocol as an `Agent` (`name`, `write_set()`,
  `run(state, ctx)`), so a `Parallel` can contain an `IterativeRefinement` containing agents that
  are themselves whole workflows. Turtles all the way down, statically type-checked.
- **Parallel is safe by construction.** Branches must have **disjoint write-sets** (checked at
  `__init__`) so merges are commutative — no container-per-branch needed.
- **Durable by default.** Each agent leaf is checkpointed by its tree path; on replay a completed
  node returns its cached delta instead of re-invoking the LLM (try `example_01` twice).

## Status (v0.1)
✅ State/Delta/Ledger · ContextStrategy.priority · Mock+VLLM backends · Sequential/Parallel/
IterativeRefinement · construction-time static analysis (type + write-set) · LocalCheckpointRuntime
crash-resume · 10 passing tests · 4 examples (offline + live vLLM verified).

**Deferred (v0.2+):** MCTS/Debate/Evolutionary/Reflection patterns · GitWorktree & forkd microVM
environment backends · live Hatchet/Flyte durability adapters · memory consolidation · Codex/OpenClaw
harnesses. The protocols for all of these are defined; the point of v0.1 is the spine.

## Evaluation
First real-workload eval on GPQA-Diamond (Qwen2.5-7B-Instruct, n=100): the framework ran all
300 workflows with **0 crashes / 0 lost outputs** (durable, typed, composed) — but the
orchestration *patterns* gave **no significant accuracy gain** over a single agent
(`sequential` +1.0, `iterative` +4.0; both 95% CIs cross 0, iterative at ~6× the cost). The
bottleneck is the base model, not the coordination. Full write-up + honest verdict in
[`EVAL.md`](EVAL.md).

See [`docs/ARCHITECTURE.md`](docs/ARCHITECTURE.md) and the original spec
[`docs/orchestra-architecture.html`](docs/orchestra-architecture.html).
