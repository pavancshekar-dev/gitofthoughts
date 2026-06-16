"""FastAPI UI to drive and watch a git-native reasoning run.

  uvicorn got.server:app --port 8400      (or: python -m got.server)

Enter a problem, pick a strategy + harness, run it, watch nodes stream in, and
see the reasoning as a real git DAG (branches explored in parallel worktrees,
merged into main). Click any node to inspect its structured input/output/diff.
"""
from __future__ import annotations

import os
import threading
import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI
from fastapi.responses import HTMLResponse, JSONResponse, StreamingResponse
from pydantic import BaseModel

from got.engine import Engine
from got.harness.base import get_harness, list_harnesses
from got.repo import ThoughtRepo
from got.strategy import STRATEGIES

RUNS_DIR = Path(__file__).resolve().parent.parent / "runs"
WEB_DIR = Path(__file__).resolve().parent / "web"

app = FastAPI(title="GitOfThoughts")
RUNS: dict[str, dict[str, Any]] = {}


class RunRequest(BaseModel):
    problem: str
    strategy: str = "tree_search"
    harness: str = "mock"
    k: int = 4
    max_depth: int = 1
    gold: str | None = None
    subtasks: list[str] | None = None
    max_workers: int = 4


@app.get("/", response_class=HTMLResponse)
def index() -> str:
    return (WEB_DIR / "index.html").read_text()


def _hatchet_status() -> dict:
    """Honest Hatchet status: SDK present? engine reachable? Never fakes 'connected'."""
    import os
    sdk = False
    try:
        import hatchet_sdk  # noqa: F401
        sdk = True
    except Exception:
        sdk = False
    token = bool(os.getenv("HATCHET_CLIENT_TOKEN"))
    return {
        "connected": False,                       # no engine on this host (no Docker)
        "sdk_installed": sdk,
        "token_present": token,
        "active_executor": "LocalThreadExecutor",
        "reason": ("Hatchet engine needs Postgres (Docker self-host or Hatchet Cloud); "
                   "none is reachable here. Node execution is currently the in-process "
                   "LocalThreadExecutor — the Tasks tab shows the same per-node lifecycle "
                   "(queued→running→done) that a HatchetExecutor would orchestrate."),
    }


def _live_model() -> dict:
    """Report the model actually being served by vLLM (not a hardcoded label)."""
    import json
    import os
    import urllib.request
    base = os.getenv("VLLM_BASE_URL", "http://localhost:8000/v1").rstrip("/")
    try:
        with urllib.request.urlopen(base + "/models", timeout=3) as r:
            served = json.loads(r.read().decode())["data"][0]["id"]
        return {"model": served, "up": True}
    except Exception:
        return {"model": os.getenv("VLLM_MODEL", "(vLLM offline)"), "up": False}


@app.get("/api/meta")
def meta() -> dict:
    return {
        "harnesses": list_harnesses(),
        "strategies": list(STRATEGIES.keys()),
        "executor": "LocalThreadExecutor",
        "hatchet": _hatchet_status(),
        "vllm": _live_model(),
    }


@app.post("/api/run")
def start_run(req: RunRequest) -> dict:
    run_id = uuid.uuid4().hex[:12]
    pid = f"run_{run_id}"           # unique repo per run -> live DAG, no cross-run bleed
    RUNS[run_id] = {"events": [], "finished": False, "result": None,
                    "pid": pid, "req": req.model_dump()}

    def on_event(ev):
        RUNS[run_id]["events"].append(ev.model_dump())

    def worker():
        try:
            # Always target the model vLLM is ACTUALLY serving (avoids 404 model-mismatch:
            # the harness is a pre-built registry singleton whose .model defaulted at import,
            # so we point it at the live served model here; survives 7B<->9B swaps).
            lm = _live_model()
            if req.harness == "vllm" and not lm.get("up"):
                # Fail fast with a visible answer instead of running doomed nodes.
                RUNS[run_id]["events"].append(
                    {"kind": "error", "ts": 0,
                     "message": "vLLM is offline — no model served on :8000; run aborted"})
                RUNS[run_id]["result"] = {
                    "best_answer": ("⚠️ vLLM is offline — no model is being served on :8000, "
                                    "so the vllm harness can't solve any node. Start it with "
                                    "`bash /workspace/retreval_git/serve_vllm.sh` (or switch "
                                    "the harness to 'mock' to demo without a GPU)."),
                    "best_score": 0.0, "n_nodes": 0,
                    "strategy": req.strategy, "harness": req.harness}
                return
            if lm.get("up") and req.harness == "vllm":
                os.environ["VLLM_MODEL"] = lm["model"]
                try:
                    get_harness("vllm").model = lm["model"]
                except Exception:
                    pass
            from got.executor.local import LocalThreadExecutor
            engine = Engine(root_dir=RUNS_DIR, harness=req.harness,
                            executor=LocalThreadExecutor(max_workers=req.max_workers),
                            strategy=req.strategy)
            cfg: dict[str, Any] = {"k": req.k, "max_depth": req.max_depth}
            if req.gold:
                cfg["gold"] = req.gold
            if req.subtasks:
                cfg["subtasks"] = req.subtasks
            result = engine.run(req.problem, config=cfg, problem_id=pid,
                                 on_event=on_event)
            RUNS[run_id]["result"] = result
        except Exception as exc:  # noqa: BLE001
            RUNS[run_id]["events"].append(
                {"kind": "error", "message": f"run failed: {exc}", "ts": 0})
        finally:
            RUNS[run_id]["finished"] = True

    threading.Thread(target=worker, daemon=True).start()
    return {"run_id": run_id}


@app.get("/api/run/{run_id}/events")
def stream_events(run_id: str):
    import asyncio
    import json

    async def gen():
        i = 0
        if run_id not in RUNS:
            yield f"data: {json.dumps({'kind': 'error', 'message': 'no such run'})}\n\n"
            return
        while True:
            run = RUNS[run_id]
            evs = run["events"]
            while i < len(evs):
                yield f"data: {json.dumps(evs[i])}\n\n"
                i += 1
            if run["finished"]:
                payload = {"kind": "_eof", "result": run.get("result")}
                yield f"data: {json.dumps(payload)}\n\n"
                return
            await asyncio.sleep(0.15)

    return StreamingResponse(gen(), media_type="text/event-stream")


def _pid_for(run_id: str) -> str:
    run = RUNS.get(run_id)
    # fall back to the deterministic repo id so persisted chats still load their tree
    return (run or {}).get("pid") or f"run_{run_id}"


@app.get("/api/run/{run_id}/dag")
def get_dag(run_id: str):
    try:
        return ThoughtRepo(RUNS_DIR, _pid_for(run_id)).dag()
    except Exception:
        return JSONResponse({"nodes": []})


@app.get("/api/run/{run_id}/node/{sha}")
def get_node(run_id: str, sha: str):
    try:
        return ThoughtRepo(RUNS_DIR, _pid_for(run_id)).show(sha)
    except Exception:
        return JSONResponse({"error": "no run"}, status_code=404)


@app.get("/api/run/{run_id}/gitlog")
def get_gitlog(run_id: str):
    """The reasoning tree AS REAL GIT — `git log --all --graph` of the run's repo."""
    import subprocess
    repo_dir = RUNS_DIR / _pid_for(run_id)
    try:
        out = subprocess.run(
            ["git", "-C", str(repo_dir), "log", "--all", "--graph", "--oneline",
             "--decorate", "--no-color"],
            capture_output=True, text=True, timeout=10)
        return {"gitlog": out.stdout or out.stderr or "(no commits yet)"}
    except Exception as e:  # noqa: BLE001
        return {"gitlog": f"(git unavailable: {e})"}


def main():
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8400)


if __name__ == "__main__":
    main()
