#!/usr/bin/env bash
cd /workspace/v2; export MPLCONFIGDIR=/workspace/.cache/mpl
PY=/workspace/retreval_git/.venv/bin/python
until grep -q "OVERNIGHT MEM COMPLETE" overnight_mem.log 2>/dev/null; do sleep 120; done
echo "[$(date)] run complete -> rebuild docs"
$PY benchmarks/build_docs.py > docs_build_mem.log 2>&1
echo "[$(date)] MEM DOCS FINALIZED"
