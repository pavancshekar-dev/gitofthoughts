#!/usr/bin/env bash
# Env bootstrap for the memory-backend experiment. Runs in background; logs to setup.log.
set -uo pipefail
export PATH="$HOME/.local/bin:$PATH"
export UV_CACHE_DIR=/workspace/.uv_cache
VENV=/workspace/retreval_git/.venv
PY="$VENV/bin/python"

echo "=== [$(date)] STEP 1: install vLLM (brings torch+CUDA) ==="
uv pip install --python "$PY" vllm 2>&1 | tail -20
echo "vllm rc=$?"

echo "=== [$(date)] STEP 2: repo + backend deps ==="
uv pip install --python "$PY" \
  langgraph langchain-core python-dotenv gitpython sympy pulp numpy scipy pandas requests \
  openai google-generativeai \
  sentence-transformers chromadb networkx matplotlib \
  datasets 2>&1 | tail -25
echo "deps rc=$?"

echo "=== [$(date)] STEP 3: sanity imports ==="
"$PY" - <<'PYEOF'
mods = ["vllm","torch","langgraph","git","sympy","sentence_transformers","chromadb","networkx","matplotlib","pandas","openai","datasets"]
for m in mods:
    try:
        __import__(m); print("ok ", m)
    except Exception as e:
        print("FAIL", m, "->", repr(e)[:120])
import torch; print("cuda available:", torch.cuda.is_available(), "| torch", torch.__version__)
PYEOF

echo "=== [$(date)] STEP 4: download Qwen/Qwen3.5-9B ==="
"$VENV/bin/huggingface-cli" download Qwen/Qwen3.5-9B --quiet 2>&1 | tail -5 \
  || "$PY" -c "from huggingface_hub import snapshot_download; snapshot_download('Qwen/Qwen3.5-9B')" 2>&1 | tail -10
echo "model download rc=$?"

echo "=== [$(date)] SETUP COMPLETE ==="
