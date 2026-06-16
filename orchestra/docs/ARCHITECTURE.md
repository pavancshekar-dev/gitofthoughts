# Agent Orchestra — Architecture

Derived from the v0.1 spec ("Agent Orchestra — Architecture Spec"). This is the
maintainable reference; the original interactive spec is kept alongside as
`orchestra-architecture.html`.

## Thesis
Multi-agent workflows are powerful but fragile the moment you compose them. Orchestra is
the **orchestration protocol** that fixes coordination: a typed layer between existing
agents. Durability via a pluggable runtime; typed state via Pydantic; composable patterns.

## The five layers (all pluggable)
- **L4 Meta-patterns** — the DSL users write: `Sequential`, `Parallel`, `IterativeRefinement`
  (v0.1); MCTS / Debate / Evolutionary / Reflection (later). Statically type-checked at
  construction. Each `Pattern` shares the `Agent` protocol → recursion is free (Composite).
- **L3 Typed state & memory** — `State` (Pydantic), `Delta[State]` (typed diff with a declared
  `writes` set), `Ledger` (append-only; `current_state()` folds, `state_at(seq)` time-travels),
  `ContextStrategy` (token-bounded prompt assembly; `priority` in v0.1).
- **L2 Environment state** — fork/snapshot/restore/prune/merge backends. v0.1 LocalFS; later
  GitWorktree, then **forkd** Firecracker microVMs (≈100 ms COW forks → MCTS-at-scale), LakeFS.
- **L1 Durability runtime** — checkpoint, replay, crash-resume, durable events. v0.1
  `LocalCheckpointRuntime` (file-backed, real). Production target **Hatchet** (durable child
  tasks; needs a Postgres engine) and **Flyte 2.0** (K8s-native) behind the same protocol.
- **L0 Agent harnesses** — the LLM engines behind one `invoke(prompt) -> text`: `Mock`, `VLLM`
  (v0.1, verified), `ClaudeCode` (subprocess), `Anthropic` (API). Hooks (PreToolUse/PostToolUse)
  are the intended interception point for logging side effects to the ledger.

## Core primitives
| | type | role |
|---|---|---|
| State | Pydantic model | the workflow's typed, snapshot-able state |
| Delta[State] | Pydantic model + `writes` | what an agent returns; applied atomically |
| Ledger | append-only log | the history = the memory; fold to current state |
| Agent | backend wrapper | typed in/out schemas + context strategy; a durable leaf |
| Pattern | composite | same protocol as Agent; nests arbitrarily |
| ContextStrategy | prompt builder | token-bounded assembly (pluggable) |

## Composition rule
Every `Pattern` and every `Agent` exposes `name`, `write_set()`, and `run(state, ctx)`. So
anywhere a Pattern fits, an Agent fits, and vice-versa. `Parallel` requires **disjoint
write-sets** across children (validated at construction) so its merge is commutative.

## Static analysis (at `Workflow(...)` construction, before any LLM call)
- every agent operates on the workflow's `State` type;
- every field a delta declares in `writes` exists on that `State`;
- `Parallel` children have disjoint write-sets.

## Durability model
Each agent leaf has a deterministic path in the composition tree (e.g.
`root/0`, `root/iter1/producer`). Its delta is checkpointed by that path. On replay a
completed node returns its cached delta instead of re-invoking the model — so a crashed
30-minute workflow resumes without re-burning tokens. (`LocalCheckpointRuntime` today; the
same contract maps onto Hatchet's durable child tasks.)

## v0.1 scope (disciplined)
IN: 3 patterns, State/Delta/Ledger/Context(priority), LocalFS, LocalCheckpointRuntime,
Mock+VLLM backends, static analysis, 10 tests, 4 examples.
OUT (v0.2+): MCTS/Debate/Evolutionary, GitWorktree/forkd/LakeFS, live Hatchet/Flyte,
memory consolidation, recovery agents, Codex/OpenClaw. Protocols defined; spine first.

## Build plan (4 weeks, from the spec)
1. State layer (State/Delta/Ledger/Context) — pure data, unit-tested.
2. Agent layer + durability (backends, durable invocation).
3. Composition layer (Pattern protocol, Sequential/Parallel, static analysis).
4. IterativeRefinement + README + examples + release.

> Success metric: not stars — one person who isn't us using it for a real workflow.
