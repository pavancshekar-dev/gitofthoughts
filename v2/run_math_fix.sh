#!/usr/bin/env bash
cd /workspace/v2; PY=.venv/bin/python
until grep -q "GPQA FIX DONE" gpqa_fix.log 2>/dev/null; do sleep 30; done
echo "[$(date)] math500 rq12b (cached single/tree/vote + concat re-run)"
$PY benchmarks/got_bench.py --bench math500 --n 50 --k 4 --tag rq12b --arms single,tree,vote,concat
echo "[$(date)] MATH FIX DONE"
