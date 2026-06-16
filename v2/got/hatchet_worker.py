"""Hatchet worker process: registers `got_solve_node` and executes dispatched nodes
locally (git worktree + harness + commit on this machine), dialing out to Hatchet Cloud.

  HATCHET_CLIENT_TOKEN=... VLLM_MODEL=... python -m got.hatchet_worker
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# load /workspace/.env so HATCHET_CLIENT_TOKEN is present
for ENV in (Path("/workspace/.env"), Path("/workspace/retreval_git/.env")):
    if ENV.exists():
        for line in ENV.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#") and "=" in line:
                k, v = line.split("=", 1)
                os.environ.setdefault(k.strip(), v.strip().strip('"').strip("'"))

sys.path.insert(0, "/workspace/v2")
sys.path.insert(0, "/workspace/retreval_git")

from got.hatchet_app import hatchet, solve_node  # noqa: E402


def main():
    print("[got-worker] starting; registering got_solve_node …", flush=True)
    hatchet.worker("got-worker", workflows=[solve_node]).start()


if __name__ == "__main__":
    main()
