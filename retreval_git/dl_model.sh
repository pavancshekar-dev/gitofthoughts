#!/usr/bin/env bash
export PATH="$HOME/.local/bin:$PATH"
export HF_HUB_DISABLE_XET=1
export HF_HUB_ENABLE_HF_TRANSFER=0
VENV=/workspace/retreval_git/.venv
echo "=== [$(date)] downloading Qwen/Qwen3.5-9B (xet disabled) ==="
"$VENV/bin/python" -c "from huggingface_hub import snapshot_download; p=snapshot_download('Qwen/Qwen3.5-9B'); print('PATH', p)" 2>&1 | tail -15
echo "dl rc=$? [$(date)]"
