#!/usr/bin/env bash
cd /workspace/v2; PY=.venv/bin/python
echo "[$(date)] rq12b gpqa (all arms, fixed extraction, cached candidates)"
$PY benchmarks/got_bench.py --bench gpqa --n 50 --k 4 --tag rq12b --arms single,tree,vote,concat
for kk in 2 8; do
  echo "[$(date)] rq3b k=$kk"
  $PY benchmarks/got_bench.py --bench gpqa --n 50 --k $kk --tag rq3bk$kk --arms single,tree,vote
done
echo "[$(date)] GPQA FIX DONE"
