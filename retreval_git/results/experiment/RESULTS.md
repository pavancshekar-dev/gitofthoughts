# Memory-Backend Experiment — Results

_Generated 2026-06-05 15:49 · model `Qwen/Qwen3.5-9B`_

**Config:** K(study)=40 M(test)=None iterations=1 timeout=Nones backends=['none', 'markdown', 'git', 'vector', 'graph']


## Accuracy by backend × benchmark × agent


### gpqa · tree agent

| backend | n | accuracy | avg wall (s) | avg steps |
|---|---|---|---|---|
| none | 5 | 80.0% | 380 | 3.4 |
| markdown | 5 | 80.0% | 398 | 2.6 |
| git | 5 | 60.0% | 458 | 2.4 |
| vector | 5 | 60.0% | 478 | 1.8 |
| graph | 5 | 80.0% | 411 | 2.4 |

### gpqa · vanilla agent

| backend | n | accuracy | avg wall (s) | avg steps |
|---|---|---|---|---|
| none | 40 | 52.5% | 34 | 1.0 |
| markdown | 40 | 52.5% | 32 | 1.0 |
| git | 40 | 50.0% | 34 | 1.0 |
| vector | 40 | 62.5% | 33 | 1.0 |
| graph | 40 | 50.0% | 32 | 1.0 |

### math500 · vanilla agent

| backend | n | accuracy | avg wall (s) | avg steps |
|---|---|---|---|---|
| none | 40 | 57.5% | 24 | 1.0 |
| markdown | 40 | 55.0% | 25 | 1.0 |
| git | 40 | 52.5% | 25 | 1.0 |
| vector | 40 | 52.5% | 25 | 1.0 |
| graph | 40 | 52.5% | 25 | 1.0 |

## Transfer gain Δ = acc(backend) − acc(none)  (paired, 95% bootstrap CI)

| benchmark | agent | backend | Δ (pp) | 95% CI |
|---|---|---|---|---|
| gpqa | tree | markdown | +0.0 | [+0.0, +0.0] |
| gpqa | tree | git | -20.0 | [-60.0, +0.0] |
| gpqa | tree | vector | -20.0 | [-60.0, +0.0] |
| gpqa | tree | graph | +0.0 | [+0.0, +0.0] |
| gpqa | vanilla | markdown | +0.0 | [-12.5, +12.5] |
| gpqa | vanilla | git | -2.5 | [-15.0, +10.0] |
| gpqa | vanilla | vector | +10.0 | [-2.5, +22.5] |
| gpqa | vanilla | graph | -2.5 | [-12.5, +7.5] |
| math500 | vanilla | markdown | -2.5 | [-10.0, +5.0] |
| math500 | vanilla | git | -5.0 | [-12.5, +0.0] |
| math500 | vanilla | vector | -5.0 | [-12.5, +0.0] |
| math500 | vanilla | graph | -5.0 | [-12.5, +0.0] |

## Cost per backend

| benchmark | backend | write ms/entry | storage | read ms/query |
|---|---|---|---|---|
| gpqa | markdown | 0.51 | 68.9 KB | 0.00 |
| gpqa | git | 15.433 | 191.4 KB | 48.02 |
| gpqa | vector | 30.394 | 656.2 KB | 20.32 |
| gpqa | graph | 0.138 | 184.4 KB | 0.35 |
| math500 | markdown | 0.247 | 61.4 KB | 0.00 |
| math500 | git | 14.569 | 170.8 KB | 39.34 |
| math500 | vector | 28.366 | 640.2 KB | 14.05 |
| math500 | graph | 0.126 | 175.1 KB | 0.38 |

## Figures

![accuracy](figs/accuracy.png)

![transfer](figs/transfer_delta.png)
