#!/usr/bin/env bash
cd /workspace/v2
export JAVA_HOME=/workspace/jdk17 PATH=/workspace/jdk17/bin:$PATH
echo "=== [$(date)] GPQA memory n=100 (study 50, test 100, 4 backends) ==="
/workspace/retreval_git/.venv/bin/python benchmarks/run_gpqa_memory.py \
  --study 50 --test 100 --backends none,markdown,vector,git --tag mem_gpqa100
echo "=== [$(date)] N100 DONE ==="
