# Memory-Backend Experiment — Results

_Generated 2026-06-05 08:07 · model `Qwen/Qwen3.5-9B`_

**Config:** K(study)=2 M(test)=1 iterations=1 timeout=240s backends=['none', 'markdown', 'git', 'vector', 'graph']


## Accuracy by backend × benchmark × agent


### gpqa · vanilla agent

| backend | n | accuracy | avg wall (s) | avg steps |
|---|---|---|---|---|
| none | 1 | 100.0% | 40 | 1.0 |
| markdown | 1 | 100.0% | 39 | 1.0 |
| git | 1 | 100.0% | 38 | 1.0 |
| vector | 1 | 100.0% | 37 | 1.0 |
| graph | 1 | 100.0% | 38 | 1.0 |

## Transfer gain Δ = acc(backend) − acc(none)  (paired, 95% bootstrap CI)

| benchmark | agent | backend | Δ (pp) | 95% CI |
|---|---|---|---|---|
| gpqa | vanilla | markdown | +0.0 | [+0.0, +0.0] |
| gpqa | vanilla | git | +0.0 | [+0.0, +0.0] |
| gpqa | vanilla | vector | +0.0 | [+0.0, +0.0] |
| gpqa | vanilla | graph | +0.0 | [+0.0, +0.0] |

## Cost per backend

| benchmark | backend | write ms/entry | storage | read ms/query |
|---|---|---|---|---|
| gpqa | markdown | 0.368 | 3.6 KB | 0.00 |
| gpqa | git | 10.822 | 28.6 KB | 34.08 |
| gpqa | vector | 63.398 | 364.2 KB | 49.64 |
| gpqa | graph | 0.198 | 7.6 KB | 0.22 |

## Figures

![accuracy](figs/accuracy.png)

![transfer](figs/transfer_delta.png)
