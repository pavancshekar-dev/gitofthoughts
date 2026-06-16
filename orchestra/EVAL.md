# Orchestra — Evaluation (v0.1)

First evaluation of Agent Orchestra on a **real benchmark** (GPQA-Diamond, graduate-level
multiple-choice science). Two questions:

1. **Functional** — does the framework actually run a real workload end-to-end: typed
   `State`/`Delta` at every boundary, the Composite patterns, durable per-problem
   checkpoints, async fan-out — without crashing or losing outputs?
2. **Scientific** — do Orchestra's orchestration *patterns* beat a single agent on accuracy?

Model: **Qwen2.5-7B-Instruct** (local vLLM, OpenAI-compatible). Harness:
[`benchmarks/eval_gpqa.py`](benchmarks/eval_gpqa.py). Honest protocol mirrors the
GitOfThoughts memory eval so the numbers are comparable: the gold answer never enters any
prompt; answers are scored post-hoc with the shared extractor (parsed field → letter-in-text
→ regex → one uniform LLM force-extract, applied to every arm); deltas vs the `single`
baseline use a **paired bootstrap 95% CI** (CI crossing 0 ⇒ not significant).

## Arms (all on the same backend/model — fair)
| arm | composition | calls/problem |
|---|---|---|
| `single` | one `Agent` (baseline ≈ single chain-of-thought) | 1 |
| `sequential` | `Sequential(solver, reviser)` — solve, then a second pass may correct | 2 |
| `iterative` | `IterativeRefinement(solver, critic, converge=approved, max_iter=3)` | up to 6 |

## Results (GPQA-Diamond, n=100)
| arm | acc | Δ vs single [95% CI] | avg calls | median wall |
|---|---|---|---|---|
| single | 33.0% | baseline | 1.0 | 1.3 s |
| sequential | 34.0% | +1.0 [−3.0, +5.0] (ns) | 2.0 | 2.9 s |
| iterative | 37.0% | +4.0 [−6.0, +15.0] (ns) | 5.9 | 12.3 s |

`single` lands at 33.0% — essentially the published Qwen2.5-7B-Instruct GPQA-Diamond score
(~33.8%), which validates that the harness measures the model faithfully.

## Verdict (honest)
- **Functional: pass.** All 300 workflow runs (3 arms × 100) completed with **0 crashes and
  0 empty predictions**. Typed `Delta`s, the Composite `Sequential`/`IterativeRefinement`
  patterns, async fan-out (8-way), and durable `LocalCheckpointRuntime` checkpoints all worked
  on a real workload. Orchestra does what it claims at the coordination layer.
- **Scientific: no significant accuracy gain from the patterns.** Both `sequential` (+1.0) and
  `iterative` (+4.0) are within the bootstrap noise band of the single-agent baseline (both CIs
  cross 0). `iterative` is nominally best but costs ~6× the LLM calls and ~9× the wall-clock
  for an unproven gain — and its critic almost never approves, so it runs the full 3 iterations
  nearly every time. This matches the GitOfThoughts finding on Qwen3.5-9B: for a fixed model on
  GPQA-MCQ, **test-time revision/iteration does not beat greedy single-shot**; the bottleneck is
  the base model, not the orchestration.

## What the eval surfaced about Orchestra v0.1 (and was fixed)
- `Agent._parse` originally dropped the entire delta when the model returned slightly malformed
  JSON (code fences, a value truncated at the token limit, or plain `key: value` text — all
  common on a 7B). Hardened to recover declared fields from fenced/truncated/unquoted output
  (see [`orchestra/agent.py`](orchestra/agent.py)). Without this a weak model silently loses
  answers — a real robustness gap for any JSON-coercing backend.
- `VLLMBackend` previously always sent `chat_template_kwargs={"enable_thinking": false}`, a
  **Qwen3-only** template variable. Now gated to `qwen3*` models so Qwen2.5 (and others) work.

## Reproduce
```bash
# vLLM serving Qwen/Qwen2.5-7B-Instruct on :8000
python benchmarks/eval_gpqa.py --n 100 --arms single,sequential,iterative \
    --tag orch_gpqa_q25 --fresh --workers 8
python benchmarks/analyze.py results/orch_gpqa_q25.csv single single,sequential,iterative
```
Data: [`results/orch_gpqa_q25.csv`](results/orch_gpqa_q25.csv).
