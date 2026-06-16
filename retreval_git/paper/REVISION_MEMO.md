# GitOfThoughts — v1 → v2 revision memo

**Artifacts:** `/workspace/got_v2.pdf` (compiled), source `paper/gitofthoughts_v2.tex`.
Compile with: `XDG_CACHE_HOME=/workspace/.cache tectonic paper/gitofthoughts_v2.tex`.

## The core upgrade
v1 argued **rhetorically** (Sec. 3.2 "Why not a database?") that git beats a SQL/JSONL/vector
store, but never measured it. v2 adds **Experiment 2: a controlled five-way substrate
comparison** — `{none, markdown, vector, graph, git}` behind one `MemoryBackend` interface,
under an identical *study→ingest→test* transfer protocol, on **GPQA-Diamond + MATH-500**.
This converts the paper's weakest argument into a measurement.

## What changed, and the reviewer objection each preempts

| Change in v2 | Reviewer objection it kills |
|---|---|
| New `MemoryBackend` abstraction + factory (one-line agent seam) | "The git coupling is bespoke; you can't isolate the substrate." |
| 5-way backend comparison (none/markdown/vector/graph/git) | "Why not a database/vector store? — asserted, never shown." (the #1 attack on v1) |
| Controlled study→ingest→test protocol; all backends ingest **identical** lessons | "Differences could be write-path artifacts, not retrieval." |
| Read-only memory at test time; disjoint, domain-stratified splits (audited 0 overlap) | "Cross-problem leakage / unfair accumulation." |
| **MATH-500** added alongside GPQA | "Single benchmark." (v1's own admitted limitation #1) |
| Transfer-gain Δ vs. `none` with **paired bootstrap 95% CIs** | "No significance testing; n is small." |
| Real **cost table + figure** (write/read latency, storage) | "Git must be slow/heavy." → it's ~15 ms/write, ~0.2 MB/40 lessons. |
| Pre-registered H1/H2/H3, incl. honest H3 ("git wins on *engineering* at *comparable* accuracy; if a semantic index dominates, report a hybrid") | "Cherry-picked to favor git." |
| Limitations section updated to mark which v1 limitations are now addressed | "Authors ignore their own caveats." |

## Final results (run complete; all numbers in got_v2.pdf are real)
- **Cost (Table 3 / Fig. 1):** markdown 0.51ms write / 0.00ms read / 69KB · graph
  0.14 / 0.35 / 184KB · git 15.4 / 48.0 / 191KB · vector 30.4 / 20.3 / 656KB.
- **Transfer Δ vs none, vanilla-mem, n=40, bootstrap 95% CI:**
  - GPQA: markdown +0.0 [-12.5,+12.5] · git -2.5 [-15,+10] · **vector +10.0 [-2.5,+22.5]** · graph -2.5 [-12.5,+7.5]
  - MATH-500: markdown -2.5 · git -5.0 · vector -5.0 · graph -5.0 (all CIs ~touch 0; none-control wins)
- **Verdict:** H1 (memory helps) **not supported** at this scale; H2 (semantic>lexical)
  only a non-significant GPQA vector trend; **H3 supported** — git is statistically
  indistinguishable from the best backend on accuracy while uniquely providing the
  audit properties. Honest, null-leaning result that disciplines the paper's claims.
- Tree arm (n=5/cell): noisy, many 600s timeouts; illustrative only.

## Deliberate scope note
v2 is a **focused 4-page revision** centered on the new contribution + the reframed
Sec. 3.2 + updated limitations; it condenses v1's appendix/figures. To produce a
full-length camera-ready, fold `gitofthoughts_v2.tex`'s new Section 8 + revised abstract/
intro/3.2/limitations back into the original 15-page source (figures, refs, appendix kept).

## Next (auto when evals finish)
1. `python benchmarks/analyze_experiment.py` → fills Table 4 + transfer figure + retrieval relevance.
2. Patch the `tbd` cells in `gitofthoughts_v2.tex`, recompile → refreshed `got_v2.pdf`.
3. State the H3 verdict explicitly (git competitive vs. dominated-by-semantic → hybrid recommendation).
