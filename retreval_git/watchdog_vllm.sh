#!/usr/bin/env bash
# Keep vLLM alive for the overnight run: restart serve_vllm.sh if the API drops.
cd /workspace/retreval_git
while true; do
  if ! curl -fs http://localhost:8000/v1/models >/dev/null 2>&1; then
    echo "[$(date)] vLLM DOWN -> restarting"
    pgrep -f 'bin/vllm serve' | xargs -r kill 2>/dev/null
    pgrep -f 'EngineCore' | xargs -r kill 2>/dev/null
    sleep 5
    nohup bash serve_vllm.sh > vllm.log 2>&1 &
    sleep 150   # give it time to load before checking again
  fi
  sleep 60
done
