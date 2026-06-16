#!/usr/bin/env bash
# A stand-in coding agent for tests: edits a file in cwd and emits a GOT_RESULT.
echo "fake agent received prompt: $*"
echo "feature implemented by fake agent" > implemented.txt
mkdir -p src && echo "def f(): return 42" > src/feature.py
echo 'GOT_RESULT: {"answer": "done-42", "confidence": 0.88}'
