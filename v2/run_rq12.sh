#!/usr/bin/env bash
cd /workspace/v2
for b in gpqa math500; do
  echo "=== [$(date)] RQ12 $b ==="
  .venv/bin/python benchmarks/got_bench.py --bench $b --n 50 --k 4 --tag rq12 --arms single,tree,vote,concat
done
echo "=== [$(date)] RQ12 DONE ==="
