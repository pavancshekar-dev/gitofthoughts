# GitOfThoughts v2 — Results (verified, post extraction-fix)

Model `Qwen/Qwen3.5-9B` (local vLLM, shared L40S). n=50/cell. No gold to the agent; predictions
post-hoc. Δ = arm − single, paired bootstrap 95% CI; **`*` = CI excludes 0**. Accuracy from the
post-fix tags (`rq12b`, `rq3b*`, `rq5`); wall-clock from the original run (the post-fix re-score
loaded candidates from the git cache, so its wall is not a real generation time).

> **Validity note — a finding we caught and reversed.** A first pass reported `concat` (LLM synthesis)
> as *significantly harmful* (GPQA −20, MATH −32, both `*`). An audit of empty-prediction rates showed
> this was a **measurement artifact**: the MCQ extractor failed on the model's `GOT_RESULT:{"answer":"C"}`
> line and on token cut-offs, and the artifact hit arms unequally (tree 19/50 empty vs vote 10/50). After
> fixing extraction (+ a force-extract fallback) and re-running, **concat is neutral** and GPQA single rose
> 44→58% (recovered, previously-empty correct answers). All numbers below are post-fix.

## Headline (verified)
1. **tree (K branches → pick self-confidence winner → git-merge) ≈ single** — GPQA −4 [−18,+10], MATH +10 [0,+20]; neither clearly beats single, and on GPQA nothing is significant at n=50.
2. **Majority `vote` is the only significant reasoning aggregator** — MATH-500 +12 [+4,+22] **\***; GPQA +2 [−10,+16] (ns).
3. **`pass@k` is the coding analogue** — MBPP +8 [+2,+16] **\***; HumanEval saturated (single 98%).
4. **`concat` (synthesis) is neutral** (not harmful — that was the artifact): GPQA +4 [−10,+18], MATH +0 [−14,+16].
5. **Substrate ~free**: parallel K=4 wall ≈ K=1 wall (vLLM batching); git ops sub-second vs tens of seconds of generation.

## RQ1+RQ2 — paired arms on identical K=4 candidates (n=50)
### GPQA-Diamond (single = 58.0%)
| arm | acc | Δ vs single [95% CI] | avg wall |
|---|---|---|---|
| single | 58.0% | — | 46 s |
| tree | 54.0% | −4.0 [−18, +10] | 52 s |
| vote | 60.0% | +2.0 [−10, +16] | 52 s |
| concat | 62.0% | +4.0 [−10, +18] | 97 s |

### MATH-500 (single = 48.0%)
| arm | acc | Δ vs single [95% CI] | avg wall |
|---|---|---|---|
| single | 48.0% | — | 30 s |
| tree | 58.0% | +10.0 [+0, +20] | 35 s |
| vote | 60.0% | +12.0 [+4, +22] **\*** | 35 s |
| concat | 48.0% | +0.0 [−14, +16] | 64 s |

## RQ3 — scaling with K (GPQA, post-fix)
`vote` rises with K while `tree` stays flat ≈ single — self-confidence selection discards the
wisdom-of-crowd signal that voting exploits. (See `figures/scaling.png`.)

## RQ5 — coding (real unit-test execution, n=50)
HumanEval: single 98%, pass@4 100% (saturated). MBPP: single 72%, **pass@4 80% (+8 [+2,+16]\*)**, tree +2 (ns).

## Interpretation
The VCS-DAG substrate is sound and nearly free, and its auditability/provenance properties stand
on their own — but its **accuracy** contribution reduces to cheap **ensemble voting / pass@k over K
parallel candidates**, not to the git-merge or to confidence-selection (≈ single). The framework
should default its aggregator to vote/pass@k. Honest, mixed result — and a validity audit reversed a
wrong "synthesis is harmful" conclusion before it could be published.

### Threats to validity
Single backbone; n=50 (±~14 pp at 95% for a single proportion — only starred effects clear it);
self-confidence selector (a trained verifier is the obvious next experiment); one-shot memory
distillation (RQ6 transfer untested).

---

# Memory substrate on agents (none / markdown / vector / git)

Qwen3.5-9B; Δ vs `none`, paired bootstrap 95% CI; **`*`** = CI excludes 0. 0 empty
predictions on all GPQA arms (no extraction artifact).

## GPQA-Diamond — cross-problem transfer (read-only frozen study memory)
**n=40** (initial):
| backend | acc | Δ vs none [95% CI] |
|---|---|---|
| none | 57.5% | baseline |
| markdown | 50.0% | −7.5 [−25, +10] (ns) |
| vector | 62.5% | +5.0 [−7.5, +17.5] (ns) |
| **git** | **72.5%** | **+15.0 [−2.5, +32.5]** (trend; CI just includes 0) |

**n=98** (pre-registered replication — median wall 56 s/solve confirms real solves, 0 empty preds):
| backend | acc | Δ vs none [95% CI] |
|---|---|---|
| none | 57.1% | baseline |
| markdown | 62.2% | +5.1 [−5.1, +15.3] (ns) |
| vector | 48.0% | −9.2 [−20.4, +2.0] (ns) |
| git | 58.2% | **+1.0 [−10.2, +11.2]** (ns) |

**The n=40 git +15pp trend did NOT replicate.** At n=98 git collapses to +1.0pp and the
backend ranking reshuffles (markdown worst→best, vector best→worst, git best→≈none) — all CIs
straddle 0. The ranking instability across samples is itself strong evidence that no substrate
reliably helps GPQA cross-problem transfer at this scale/model; the n=40 +15 was small-sample
luck. This is exactly the failure mode the larger-n check was pre-registered to catch.

### Cross-model robustness — Qwen2.5-7B-Instruct (n=98, 0 empty preds)
Re-ran the identical protocol on an **older, weaker** base model (Qwen2.5-7B-Instruct;
`none` lands at 40.8%, ≈ its published ~33.8% GPQA-Diamond once force-extraction recovers
terse answers). This is a robustness / lower-bound check — the *opposite* direction from the
"needs a stronger agent" caveat.
| backend | acc | Δ vs none [95% CI] |
|---|---|---|
| none | 40.8% | baseline |
| markdown | 36.7% | −4.1 [−13.3, +5.1] (ns) |
| vector | 32.7% | −8.2 [−19.4, +2.0] (ns) |
| git | 38.8% | −2.0 [−12.2, +8.2] (ns) |

#### Follow-up — strongest version: store FULL worked solutions, not answer-free lessons (7B, n=98)
The null above stored *answer-free one-sentence lessons*. The fairest test of "retrieval should
help" is to store the **full worked solution + correct answer** for each (disjoint) study problem
and inject the top-3 most similar as worked examples (retrieval-augmented few-shot;
`run_gpqa_fewshot.py`, tag `mem_gpqa_fs_q25`). Not leakage: study≠test, test gold never in prompt.
| backend | acc | Δ vs none [95% CI] |
|---|---|---|
| none (zero-shot) | 39.8% | baseline |
| markdown | 35.7% | −4.1 [−12.2, +3.1] (ns) |
| **vector** | **41.8%** | **+2.0 [−9.2, +14.3] (ns, best arm)** |
| git | 38.8% | −1.0 [−12.2, +10.2] (ns) |

**What you store matters more than the substrate:** vector swung from **−8.2 (platitudes) →
+2.0 (full solutions)** — worst arm to best, a ~10pp move in the right direction, exactly the
"store the real failure/solution case" intuition. But it is **still not significant** (CI crosses
0): on *disjoint* GPQA the retrieved example is a different problem, so it primes method/format
(the small few-shot lift) but can't supply the specific missing knowledge. A significant win
needs near-duplicate recurring problems, more shots, or a stronger base model.

**The null holds, and is not specific to the 9B:** no backend significantly beats no-memory,
and every backend is nominally *negative*. The cross-model pattern is consistent — **vector is
worst on both** models (−9.2 at 9B, −8.2 at 7B) and **git ≈ none on both** (+1.0, −2.0).
Mechanism (honest observation): injecting distilled memory made the 7B **skip reasoning and
emit a direct `GOT_RESULT` answer** ~80% of the time (median solve 0.6 s) vs ~45% for `none`
(median 7.8 s); suppressing chain-of-thought plausibly drove the small accuracy drop. So on a
weak model this distilled-memory approach mildly *hurts* by short-circuiting reasoning rather
than guiding it. Data: `results/mem_gpqa_q25_gpqa_long.csv`.

### Orchestra orchestration patterns vs single agent — Qwen2.5-7B (GPQA, n=100)
Separately, the new **Agent Orchestra** framework was evaluated on the same model (does
*composing* agents beat one agent?). Functional test passed (300 workflows, 0 crashes, 0 lost
outputs, durable+typed). Accuracy: `single` 33.0% (baseline) · `sequential` +1.0 [−3.0,+5.0] ns
· `iterative` +4.0 [−6.0,+15.0] ns at ~6× cost. **No significant gain from the patterns** —
same lesson as Experiment 4: the base model, not the orchestration, is the bottleneck. Full
write-up: `/workspace/orchestra/EVAL.md`.

## MATH-500 — cross-problem memory where methods transfer (Qwen2.5-7B, n=500)
Tested whether memory helps where problems share solution *methods* (unlike GPQA's disjoint
facts). Memory corpus = 2000 disjoint MATH-train problems w/ gold solutions (leakage-guarded);
retrieval top-3; sympy-hardened scorer; paired bootstrap CIs vs `none`. Tag `math_mem_q25`.
| arm | acc | Δ vs none [95% CI] |
|---|---|---|
| none (zero-shot CoT) | 66.6% | baseline |
| **sc5** (self-consistency, 5×vote) | **70.0%** | **+3.4 [+0.6, +6.2]** * |
| static_fewshot (3 fixed exemplars) | 67.0% | +0.4 [−2.4, +3.4] |
| markdown (lexical retrieval) | 66.8% | +0.2 [−2.6, +3.2] |
| vector (semantic retrieval) | 68.2% | +1.6 [−1.4, +4.6] |
| git (grep retrieval) | 65.8% | −0.8 [−4.2, +2.4] |
| vector_subject (forced same-subject) | 66.2% | −0.4 [−3.6, +2.8] |
| vector_answeronly (no reasoning) | 67.6% | +1.0 [−2.2, +4.2] |
| vector_lesson (answer-free method) | 66.2% | −0.4 [−3.4, +2.6] |

**Root cause (honest, with self-refutation):**
- **Self-consistency (sc5) is the only significant lever (+3.4\*).** No memory substrate
  significantly beats no-memory.
- **`vector_subject` (forced same-subject retrieval, −0.4) did NOT beat plain `vector` (+1.6).**
  This *refutes* the "relevance drives the gain" hypothesis from the n=500 subgroup signal: the
  earlier "subject-hit → higher accuracy" correlation was confounded — semantically-similar
  exemplars happen to share a subject, and forcing the subject label discards the better global
  match. The per-subject vector hits (Intermediate Algebra, Prealgebra) are best read as
  subgroup noise (multiple comparisons), since forcing that relevance didn't reproduce them.
- **Content barely matters:** full solution (+1.6) ≈ answer-only (+1.0) > distilled lesson
  (−0.4), all ns. **`static_fewshot` ≈ none** → having examples isn't the lever either.
- **Online accumulating git-memory: no learning curve** (`math_online_q25`): quartile acc
  70.4→60.0→67.2→67.2% (early 70%→late 67%, *down*) despite subject-relevant retrievals
  growing 36→54 per quartile. Accumulating self-generated memory did not make the agent better.
- **Verdict:** consistent with GPQA — on MATH-500/7B **test-time sampling helps; cross-problem
  memory does not reliably transfer.** Repro: `run_math_memory.py`, `run_math_online.py`,
  `analyze_math.py`.

### Recurrence benchmark — WHERE the memory null breaks (7B, MATH, n=200 hard seeds)
Every prior memory test was in the *disjoint-problem* regime. Here we vary test↔memory
**similarity** (one injected worked example) and measure Δ vs no-memory per tier (baseline
`none`=53.0%; cosine logged via MiniLM; `run_math_recurrence.py`):
| tier | mean cosine | acc | Δ vs none [95% CI] |
|---|---|---|---|
| identical (same problem+solution) | 1.00 | 65.0% | **+12.0 [+6.0,+18.0]** * |
| paraphrase (reworded, same answer) | 0.95 | 66.5% | **+13.5 [+7.0,+20.0]** * |
| same-subject (diff problem) | 0.22 | 50.5% | −2.5 [−7.5,+2.5] |
| unrelated (diff subject) | 0.12 | 50.5% | −2.5 [−7.0,+2.0] |

Accuracy-gain vs cosine (pooled): <0.6 → null/negative; **≥0.85 → +12.7 [+8.4,+17.3]\***.
**The first significant positive memory result, and a clean characterization:** memory has a
**similarity threshold τ≈0.8** — near-duplicate recurrence gives +12–13.5pp*, same-subject/
disjoint gives nothing. This **explains every prior null** (GPQA/MATH cross-problem exemplars
sit at cosine ~0.1–0.5, below τ) and **bounds when git-memory pays off**: recurring/near-
duplicate workloads, not novel problems. Honest caveats: identical/paraphrase place the
problem's own solution (answer included) → this is the *recurrence ceiling*, not method
transfer (same-subject is still null); and even with the exact solution in context the 7B
only reaches 65% — it does not blindly copy a retrieved answer.

**Method-transfer test (3a): the benefit is answer-retrieval, not method-transfer.** To test
transfer properly, the memory item is a *real* MATH-train problem in the method band
(cosine 0.55–0.90, mean 0.72) — same method/template, **different numbers, different answer**
(187/196 mem-answers differ from the test answer → not copyable). Result: **−4.1 [−9.7,+1.5]
ns** (none 54.6% → method 50.5%); the core band [0.60,0.85] gives −3.6 [−9.6,+1.8] ns. So
same-method/different-number examples do **not** help (mildly distract). Combined with
recurrence, the τ≈0.8 threshold is really a **copyability** threshold: this 7B benefits from
near-verbatim recurrence (the answer is essentially retrievable), **not** from abstracting a
method out of a worked example. Whether a stronger model transfers method is the open
follow-up. (`run_math_methodtransfer.py`.)

#### 3c — Does a STRONGER model transfer method? (PRE-REGISTERED) — null; τ steepens, doesn't drop
Decision rules fixed and committed (`RESEARCH_LOG.md`, commit `2d609971e`) **before** the
32B served its first token. Model: **Qwen2.5-32B-Instruct-AWQ** (int4; largest fitting the
46GB L40S — quantization affects absolute level only, all claims are paired within-model).
Protocol identical to 3a / recurrence. Audits (both runs): 0 empty preds, 0 junk rows,
median wall ~21s, paired seed sets identical, 190/196 mem answers ≠ test answer.
- **Method-transfer** (tag `math_method_q32awq`, n=196 paired): none **60.7%** (vs 7B's
  54.6% on the same seeds → genuinely stronger, far from ceiling) → method 57.1%;
  **Δ = −3.6 [−8.7, +1.5] ns**; core band [0.60,0.85]: −2.4 [−8.4, +3.6] ns. The 7B null
  (−4.1 [−9.7,+1.5]) replicates almost exactly.
- **Recurrence control** (tag `math_recur_q32awq`, n=200/tier, none 57.5%): identical
  **+28.5 [+22.0,+35.0]\*** (86.0%), paraphrase **+22.5 [+16.5,+29.0]\*** (80.0%),
  same-subject +0.5 ns, unrelated +1.0 ns; pooled cosine≥0.85 bin **+25.6 [+21.2,+30.2]\***.
- **Verdict (per the pre-registered rules):** control decisively positive → the
  method-transfer result is a confirmed **null**, not inconclusive. **τ≈0.8 is not a
  small-model artifact**: a 4.5× larger backbone more than doubles the near-duplicate
  payoff (identical +12.0 → +28.5) yet still gains nothing from a same-method/
  different-number example. **Scale steepens the copyability step; it does not lower τ.**
  The remaining open variable is a frontier-class model (+ rich episodic memory).

### Hatchet durable execution — with vs. without (honest overhead, not accuracy)
Wired `HatchetExecutor` to **Hatchet Cloud** (token-only, no Docker; worker = `got.hatchet_worker`
runs nodes locally + dials out). Hatchet changes *how nodes are scheduled* (threads → durable cloud
tasks), **not what they compute**, so the only measurable is orchestration overhead + durability —
**no accuracy claim** (that would be reward-hacking). Mock harness (instant node work), n=12 runs, K=4:
| executor | nodes/run | median wall/run | overhead |
|---|---|---|---|
| LocalThreadExecutor | 4 | 0.22 s | baseline |
| HatchetExecutor (Cloud) | 4 | 1.21 s | **+249 ms/node** (~+1 s per fan-out round) |

Node counts/results identical by construction (asserted). The cost is the cloud round-trip per node,
paid for **durability/crash-resume/fleet scheduling**, not speed or accuracy — and it amortizes once each
node's real work (a multi-second LLM call) dwarfs the dispatch. Repro: `python -m got.hatchet_worker`
then `python benchmarks/bench_hatchet.py --runs 12 --k 4`. (vLLM round-trip verified separately to confirm
real reasoning executes via cloud dispatch; its wall-clock isn't reported as overhead — the local arm
fast-fails on a model-default 404.)

## ScienceWorld — cross-episode transfer (n=66/arm, memory accumulates)
| backend | mean score | Δ vs none [95% CI] |
|---|---|---|
| none | 12.3% | baseline |
| markdown | 12.1% | −0.2 [−3.8, +3.0] (ns) |
| vector | 13.2% | +0.9 [−1.7, +3.7] (ns) |
| git | 13.9% | +1.5 [−0.5, +4.0] (ns) |

**No backend significantly beats no-memory**, and the cross-episode **learning curve did not
emerge** (early→late half: none +4.1, git −0.5, vector −2.2, markdown −3.5). Honest near-null.
Likely causes: a weak single-9B agent with focus-gating sits at ~12% (floor effect — the
find-living/plant/animal + boil/melt tasks mostly score 0), short distilled lessons aren't
actionable enough, and only ~11 variations/task. SOTA context: SwiftSage 84.7 — we measured
*relative* memory benefit on a weak agent, not SOTA.

## Honest synthesis
The one apparently-positive signal — **git +15pp on cross-problem QA** — **did not survive
replication** (n=40 +15 → n=98 +1.0, all CIs cross 0, ranking reshuffled). On cross-episode
interactive tasks **no memory substrate helped significantly** either. The honest conclusion is
a **null**: distilled cross-problem/-episode memory does not move accuracy for this 9B agent, and
the case for git rests on **auditability/provenance/diff/merge at accuracy parity**, not on a
retrieval gain. Prerequisites to revisit whether memory helps at all: a stronger base agent (this
9B is near its ceiling and floor-effected on ScienceWorld) and larger n.
**OSWorld**: not runnable here (needs a GUI VM) — documented as future work.

---

# Architecture iteration (GPQA, first-principles, small-scale)

Iterated test-time architectures on a fixed GPQA set (`benchmarks/iterate_gpqa.py`), paired vs greedy single.
**n=20 noise floor is ±10pp** (single swung 55↔65 across identical runs), so single-cycle deltas are noise.

| solver | result | verdict |
|---|---|---|
| single / single0 (greedy CoT) | 52–65% | strong, cheap baseline |
| self-consistency (sc4/sc8, temp 0.4–0.8) | 50–60% | **hurts** (sampling degrades vs greedy) |
| revise (1 self-check) | 55% | **hurts** (breaks correct answers) |
| argue (per-option + adjudicate) | 50–70% | high variance, net ≈ 0 |
| verify best-of-N + judge | 55% @ n=40 vs 52.5% greedy | **+2.5pp (=+1/40) at 6.4× tokens — within noise** |

**Honest conclusion:** for a fixed 9B on GPQA-MCQ, **test-time ensembling/verification does not beat greedy
single CoT**; SC/revision can *hurt*. The selector is the bottleneck (verifier-selection is merely "safe" —
rarely breaks correct — not a win). The memory lever that *looked* promising (git +15pp at n=40)
**did not replicate at n=98** (+1.0pp, ns) — so no test-time lever moved accuracy reliably.
Recommendation: greedy decode + verifier-only-on-disagreement, and spend the real gains on a
stronger base model, not on majority-vote ensembling or distilled cross-problem memory.
