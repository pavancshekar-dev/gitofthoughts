#!/usr/bin/env bash
# Run all three GPQA-Diamond arms in sequence.
# Assumes vLLM is already running on localhost:8000 with Qwen/Qwen3.5-9B.
#
# Usage:
#   bash benchmarks/run_all_arms.sh                # 198 questions, no self-consistency
#   NUM=20 bash benchmarks/run_all_arms.sh         # 20 questions for fast smoke
#   ARMS="vanilla v3" bash benchmarks/run_all_arms.sh   # subset of arms
set -euo pipefail

cd /workspace/retreval_git
source .venv/bin/activate

NUM=${NUM:-198}
TIMEOUT_VANILLA=${TIMEOUT_VANILLA:-90}
TIMEOUT_V3=${TIMEOUT_V3:-180}
TIMEOUT_GIT=${TIMEOUT_GIT:-240}
ARMS=${ARMS:-"vanilla v3 git"}

# Force vLLM provider regardless of .env LLM_PROVIDER setting
export LLM_PROVIDER=vllm
export VLLM_MODEL=Qwen/Qwen3.5-9B
export VLLM_BASE_URL=${VLLM_BASE_URL:-http://localhost:8000/v1}
# Disable Qwen3.5 thinking mode by default for agent internal calls (massively
# reduces latency). Vanilla baseline call already explicitly sets enable_thinking=False.
export VLLM_ENABLE_THINKING=${VLLM_ENABLE_THINKING:-0}
export MAX_OUTPUT_TOKENS=${MAX_OUTPUT_TOKENS:-768}

# Sanity: vLLM reachable?
if ! curl -fs "$VLLM_BASE_URL/models" >/dev/null 2>&1; then
  echo "[fatal] vLLM not reachable at $VLLM_BASE_URL"
  exit 1
fi

echo "=== plan: arms=$ARMS num=$NUM ==="

if [[ " $ARMS " == *" vanilla "* ]]; then
  echo
  echo "=== ARM 1/3: vanilla baseline ==="
  GPQA_MODE=1 \
    python benchmarks/run_gpqa.py --arm vanilla \
      --num "$NUM" --timeout "$TIMEOUT_VANILLA"
fi

if [[ " $ARMS " == *" v3 "* ]]; then
  echo
  echo "=== ARM 2/3: v3 (5x self-consistency, no search) ==="
  PYTHONPATH=/workspace/retreval_v3:/workspace/retreval_git \
    python benchmarks/run_gpqa.py --arm v3 \
      --num "$NUM" --timeout "$TIMEOUT_V3"
fi

if [[ " $ARMS " == *" git "* ]]; then
  echo
  echo "=== ARM 3/3: retreval_git agent ==="
  GPQA_MODE=1 GIT_MEMORY=1 RETREVAL_FRESH_MEMORY=1 \
    MAX_FEEDBACK_LOOPS=2 REACT_MAX_STEPS=6 MAX_DEPTH=2 \
    python benchmarks/run_gpqa.py --arm git \
      --num "$NUM" --timeout "$TIMEOUT_GIT"
fi

echo
echo "=== all arms complete; summaries in results/gpqa_diamond/ ==="
ls -1t results/gpqa_diamond/ | head -20
