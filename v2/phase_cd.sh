#!/usr/bin/env bash
# Phases C (ablations) + D (online git-memory) — runs after Phase B (PID 324350) finishes.
cd /workspace/v2
export HF_DATASETS_CACHE=/workspace/.cache/hf_datasets HF_HUB_DISABLE_XET=1
export VLLM_MODEL=Qwen/Qwen2.5-7B-Instruct
PY=/workspace/retreval_git/.venv/bin/python

echo "=== [$(date)] Phase B already complete -> Phase C ==="

# C1: subject-filtered vector retrieval (ceiling of topical/method relevance)
$PY benchmarks/run_math_memory.py --arms vector_subject --subject-filter \
    --n-test 500 --n-study 2000 --tag math_mem_q25 --workers 8
# C2: content ablation — answer-only (cheap), then answer-free lesson (LLM-distilled)
$PY benchmarks/run_math_memory.py --arms vector_answeronly --content answeronly \
    --n-test 500 --n-study 2000 --tag math_mem_q25 --workers 8
$PY benchmarks/run_math_memory.py --arms vector_lesson --content lesson \
    --n-test 500 --n-study 2000 --tag math_mem_q25 --workers 8

echo "=== [$(date)] Phase C done -> Phase D (online) ==="
$PY benchmarks/run_math_online.py --n-test 500 --tag math_online_q25 --k 3

echo "=== [$(date)] ALL PHASES C+D DONE ==="
