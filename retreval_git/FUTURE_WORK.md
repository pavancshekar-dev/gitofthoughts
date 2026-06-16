# GitOfThoughts — Future Work & Next Experiments

First-principles roadmap, written *from the evidence we have*. Every prior accuracy lever
we tested (memory substrate, test-time architecture, retrieval relevance, online
accumulation) came back **null except self-consistency**, across 2 models, 2 benchmarks,
2 transfer regimes, and up to n=500. So the future work is not "tune the memory" — it is
to attack the **two variables our design held fixed** (base-model strength, memory
*richness*) and to lean into git's **one unique, untested capability** (mergeable
multi-agent memory). Items are ordered by expected leverage ÷ cost.

---

## Tier 1 — Highest leverage (directly attacks the null)

### 1. Frontier / stronger backbone (the decisive missing variable)
**Why:** Both backbones (Qwen3.5-9B, Qwen2.5-7B) sit near their competence ceiling — which
is *why* test-time compute plateaus and ScienceWorld floors at ~12%. A weak model cannot
exploit a retrieved hint; a strong one might. This is the single experiment most likely to
*break the memory null*.
**Do:** Re-run Experiments 2–5 (5-backend study→ingest→test; MATH-500 n=500; GPQA n≈200;
ScienceWorld) on a strong open model (Qwen2.5-32B/72B or Llama-3.3-70B) and one frontier
API model (Claude / GPT-class) as a ceiling.
**Pre-register:** "memory Δ vs none clears a paired 95% CI on ≥1 benchmark." If it stays
null even on a frontier model, that is a *strong, publishable* claim about distilled
cross-problem memory. If it breaks, we've found the regime where git-memory pays off.
**Cost:** GPU/API budget; harness already model-agnostic (`VLLM_MODEL` / Anthropic backend).
**Update (3c done):** the open-weights end of this axis is now tested — Qwen2.5-32B-AWQ
replicates the method-transfer null while doubling the near-duplicate gain. The 32B/72B
bullet is partially answered; what remains decisive is the **frontier API model**.

### 2. Rich episodic memory vs. one-shot distilled lessons
**Why:** Every memory arm so far stored a *short, answer-free distillation*. The content
ablation (full-solution ≈ answer-only ≈ lesson, all ns) suggests the bottleneck may be
*what we store*, not *that we store*. Humans transfer from full worked examples, not
one-liners.
**Do:** Store and retrieve **full reasoning traces / trajectories** (the entire ReAct or
solution trace), with a context-budgeted retriever (rerank → fit top-k traces in the
window). Compare against the distilled-lesson arm head-to-head.
**Pre-register:** rich-trace memory > distilled-lesson memory > none.
**Cost:** medium; reuses the `MemoryBackend` + git substrate (traces are already commits).

### 3. Recurring problems — ✅ DONE (found the threshold; opens 3 follow-ups)
**Result (n=200 hard MATH seeds, 7B):** memory has a **similarity threshold τ≈0.8**.
Near-duplicate/paraphrase retrieval (cosine≥0.85) gives **+12–13.5pp\*** (first significant
positive memory result); same-subject/disjoint (cosine≤0.22) gives nothing (−2.5, ns). This
*explains* every prior null (benchmarks sit at cosine 0.1–0.5) and *bounds* memory's value
to recurring workloads. See `run_math_recurrence.py`, paper Table~\ref{tab:recur}.
**Follow-ups this opens:**
- **3a. Method-transfer at the boundary — ✅ DONE (null on 7B).** Memory = a real
  same-method/different-number problem (cosine 0.72, answer not copyable): **−4.1
  [−9.7,+1.5] ns**. So the τ≈0.8 threshold is really about **copyability** — this 7B
  benefits from near-verbatim recurrence (answer-retrieval), *not* from abstracting a
  method. This makes **3c (stronger model) the key question**: does a model that *can*
  abstract method show transfer where the 7B cannot? (`run_math_methodtransfer.py`.)
- **3b. Real recurring stream.** Replay a support-ticket / repeated-bug dataset (genuine
  recurrence) and measure cumulative memory value end-to-end.
- **3c. Does a stronger model lower τ? — ✅ DONE (null on 32B; τ steepens, doesn't drop).**
  Pre-registered rerun on Qwen2.5-32B-Instruct-AWQ (rules committed before the run):
  method band **−3.6 [−8.7,+1.5] ns** (7B: −4.1) while the near-duplicate control **more
  than doubles** (identical +28.5\*, paraphrase +22.5\* vs 7B's +12/+13.5\*). A 4.5×
  scale-up makes copyable memory more valuable without unlocking method-transfer — τ is
  a property of *example-based prompting in this model family up to 32B*, not of a weak
  7B. The remaining variable: a frontier-class model (API), ideally with rich episodic
  memory (item 2).

---

## Tier 2 — Lean into git's unique capability

### 4. Mergeable multi-agent memory (the thing only git can do)
**Why:** `git merge` of two agents' `memory` branches is GoT's structurally unique
operation — no vector/flat store offers commutative, conflict-surfacing experience fusion.
We *described* it but never *evaluated* it.
**Do:** Run N agents in parallel (different seeds / tool-sets / problem shards), each
accumulating a `memory` branch; periodically `git merge` their branches (3-way, with a
lesson-level merge driver) and measure whether the *fused* memory beats any single agent's.
**Pre-register:** merged-N memory > best-single-agent memory on held-out problems.
**Payoff:** if positive, this is the paper's *positive* git-specific result; if null, it's
an honest bound on collaborative memory.

### 5. Self-consistency × memory (combine the one lever with the substrate)
**Why:** SC is the only significant lever (+3.4pp* on MATH-500). Memory is null *alone*. Do
they compose — e.g., retrieval-conditioned SC, or memory that stores *which* sampled path
won?
**Do:** SC where each sample is conditioned on a different retrieved exemplar; and a memory
that records verified winning traces to bias future sampling. Measure vs SC-alone.

### 6. Learned selector / process-reward model (the recurring bottleneck)
**Why:** Across all 5 experiments the *selector/aggregator* was the bottleneck (tree
confidence-selection ≈ single; verifier best-of-N only "safe"). A trained verifier / PRM,
not a heuristic score, is the obvious fix.
**Do:** Train a lightweight verifier / process-reward model on the git-logged
(trace → outcome) pairs we already store, and use it as the node selector. Compare to the
$s=0.6\,s_\text{local}+0.4\,s_\text{cross}$ heuristic.
**Bonus:** the training data is *free* — it's the commit history.

---

## Tier 3 — Scale, breadth, and the auditability product

### 7. Durable/distributed execution at scale (Hatchet fleet)
We wired `HatchetExecutor` (durable cloud tasks, +249 ms/node, accuracy-neutral). Next:
a **worker fleet** for MCTS-at-scale (forkd/Firecracker COW forks for ~100 ms branch
snapshots), rate-limited model queues, and crash-resume of 500-problem sweeps. Tests
whether the git-as-shared-state model scales to distributed workers pushing branches.

### 8. ScienceWorld with a non-floored agent
The cross-episode learning-curve test was floor-limited (~12%). Re-run with a Tier-1
strong backbone + better tool scaffolding so the agent is non-degenerate, then ask whether
*any* memory substrate produces a learning curve when the agent can actually act.

### 9. OSWorld / GUI agents
Needs a GUI VM (VMware/KVM) the headless host can't provide; the interactive multi-turn
harness is the reusable substrate. Run once a cloud GUI VM is available.

### 10. Auditability as the deliverable (git's real value, productized)
Our honest thesis is that git's value is *audit, not accuracy*. Make that a first-class
contribution: (a) **leakage detection at scale** — `git log -S"$gold"` as a CI gate over
thousands of runs; (b) **signed reasoning** (`git commit -S`) for tamper-evident agent
traces; (c) **incident-review tooling** — diff a confident-wrong answer against a correct
sibling. Evaluate with a user study (the README's success metric: one external user).

---

## Tier 4 — Methodology & framing (keep the bar high)

- **Pre-registration as standard.** Every accuracy claim states n, the CI, and the
  decision rule *before* the run (as we did for the +15→+1 replication). Keep it.
- **Multiple seeds for wall-clock/budget numbers** (currently single-seed).
- **Adversarial self-checks.** The `vector_subject` arm refuted our own relevance
  hypothesis; institutionalize "for every positive subgroup signal, design the arm that
  would *kill* it."
- **Negative-result writeup.** The strongest framing of this work is a rigorous negative
  result (cf. "Are Emergent Abilities a Mirage?"): *memory substrate is not an accuracy
  lever; test-time sampling and base-model strength are.* Target a venue/track that values
  reproducible negatives and reusable artifacts.

---

## One-line summary
We have a clean, robust **negative result** on memory-as-accuracy and a **positive,
underused asset** in git's mergeable provenance. The next paper should either *break the
memory null* with a frontier model + rich episodic memory + a recurrence benchmark (Tier 1),
or *prove git's unique value* via mergeable multi-agent memory and auditability tooling
(Tier 2/3) — both are honest, falsifiable, and high-leverage.
