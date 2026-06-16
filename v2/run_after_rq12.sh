#!/usr/bin/env bash
# Autonomous overnight queue: wait for RQ12, then RQ5 (coding) + RQ3 (K-scaling),
# analyzing each. Resume-safe (each runner skips done rows). Sequential => no GPU
# contention, clean wall-clock numbers.
cd /workspace/v2
PY=.venv/bin/python

echo "[$(date)] waiting for RQ12 to finish..."
until grep -q "RQ12 DONE" rq12_run.log 2>/dev/null; do sleep 60; done
echo "[$(date)] RQ12 done -> analyze"
$PY benchmarks/got_analyze.py --tag rq12 --baseline single 2>&1 | tee results/rq12_summary.out

echo "[$(date)] RQ5 coding (humaneval, mbpp)"
for b in humaneval mbpp; do
  $PY benchmarks/got_code_bench.py --bench $b --n 50 --k 4 --tag rq5
done
$PY benchmarks/got_analyze.py --tag rq5 --baseline single 2>&1 | tee results/rq5_summary.out

echo "[$(date)] RQ3 K-scaling on gpqa (k=2, k=8; k=1<-single, k=4<-rq12 tree)"
for kk in 2 8; do
  $PY benchmarks/got_bench.py --bench gpqa --n 50 --k $kk --tag rq3k$kk --arms single,tree,vote
done

echo "[$(date)] POST-RQ12 QUEUE DONE"
