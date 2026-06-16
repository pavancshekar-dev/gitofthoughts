#!/usr/bin/env bash
cd /workspace/v2; PY=.venv/bin/python
until grep -q "MATH FIX DONE" math_fix.log 2>/dev/null; do sleep 30; done
echo "[$(date)] verification complete -> recompute + rebuild docs"
$PY benchmarks/got_analyze.py --tag rq12b --baseline single > results/rq12b_summary.out 2>&1
$PY benchmarks/build_docs.py > docs_build.log 2>&1
echo "[$(date)] DOCS FINALIZED"
