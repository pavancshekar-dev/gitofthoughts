#!/usr/bin/env bash
# Overnight memory-substrate experiment: GPQA (solid, first) then ScienceWorld (best-effort).
# Runs under retreval_git/.venv (has ML deps + scienceworld). Resumable; vLLM already on :8000.
cd /workspace/v2
export JAVA_HOME=/workspace/jdk17
export PATH=/workspace/jdk17/bin:$PATH
PY=/workspace/retreval_git/.venv/bin/python

echo "=== [$(date)] GPQA memory arms (study 30, test 40, 4 backends) ==="
$PY benchmarks/run_gpqa_memory.py --study 30 --test 40 \
    --backends none,markdown,vector,git --tag mem_gpqa
echo "=== [$(date)] GPQA MEM DONE ==="

echo "=== [$(date)] ScienceWorld cross-episode (6 tasks x 12 var, 4 backends) ==="
$PY benchmarks/run_scienceworld.py \
    --task-subset find-non-living-thing,find-living-thing,find-plant,find-animal,boil,melt \
    --n-test 12 --backends none,markdown,vector,git --step-limit 40 \
    --tag sw1 --budget-hours 7
echo "=== [$(date)] SCIENCEWORLD DONE ==="
echo "=== [$(date)] OVERNIGHT MEM COMPLETE ==="
