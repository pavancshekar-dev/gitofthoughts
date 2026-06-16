#!/usr/bin/env bash
# Serve the configured model via vLLM on :8000 (default Qwen2.5-7B-Instruct).
# Multimodal-capable arch -> --language-model-only. Override with VLLM_MODEL.
export PATH="$HOME/.local/bin:$PATH"
export HF_HUB_DISABLE_XET=1
export VLLM_USE_FLASHINFER_SAMPLER=0   # box has no nvcc; FlashInfer sampler JIT fails
# /home/node/.cache is root-owned & unwritable -> redirect all tool caches to /workspace,
# but keep HF model cache where the 19GB weights already live.
export HF_HOME=/home/node/.cache/huggingface
export XDG_CACHE_HOME=/workspace/.cache
export VLLM_CACHE_ROOT=/workspace/.cache/vllm
export FLASHINFER_WORKSPACE_BASE=/workspace/.cache/flashinfer
export TRITON_CACHE_DIR=/workspace/.cache/triton
export VLLM_ATTENTION_BACKEND=FLASH_ATTN   # avoid flashinfer (needs nvcc); L40S supports flash-attn
mkdir -p /workspace/.cache/vllm /workspace/.cache/flashinfer /workspace/.cache/triton
VENV=/workspace/retreval_git/.venv
MODEL="${VLLM_MODEL:-Qwen/Qwen2.5-7B-Instruct}"
echo "=== [$(date)] vllm serve $MODEL ==="
exec "$VENV/bin/vllm" serve "$MODEL" \
  --port 8000 \
  --max-model-len "${VLLM_MAXLEN:-32768}" \
  --gpu-memory-utilization "${VLLM_GPU_UTIL:-0.65}" \
  --enable-prefix-caching \
  --dtype "${VLLM_DTYPE:-bfloat16}" \
  --enforce-eager \
  --language-model-only
