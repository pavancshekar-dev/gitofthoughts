"""Battle-test durability for real: kill the process mid-run, then resume.

    python demos/crash_resume.py            # orchestrates both phases + asserts

Phase 1 runs a tree search whose harness hard-exits (os._exit) after committing
2 nodes — simulating a worker crash. Phase 2 restarts with --resume; the 2
already-committed nodes are reused from git (never re-run) and the run finishes.
Git is the checkpoint store, so the work survives the crash with no extra infra.
"""
from __future__ import annotations

import os
import subprocess
import sys
import threading
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
sys.path.insert(0, str(ROOT))

RUN_ROOT = str(HERE / "_crash_runs")
PID = "crash_demo"
CRASH_AFTER = int(os.getenv("GOT_CRASH_AFTER", "2"))


class CrashHarness:
    name = "crash"
    auto_commits = False
    available = True

    def __init__(self):
        self._n = 0
        self._lock = threading.Lock()

    def run(self, task, workdir):
        from got.schema import NodeResult
        with self._lock:
            self._n += 1
            n = self._n
        if n > CRASH_AFTER:
            print(f"  💥 simulated crash on node #{n} (after {CRASH_AFTER} committed)")
            sys.stdout.flush()
            os._exit(137)
        (Path(workdir) / "answer.md").write_text(f"node {n}\n")
        return NodeResult(ok=True, text=f"node {n}", score=0.6 + 0.05 * n,
                          structured={"answer": str(n)}, harness=self.name)


def phase_crash() -> None:
    from got.engine import Engine
    from got.executor.local import LocalThreadExecutor
    eng = Engine(root_dir=RUN_ROOT, harness=CrashHarness(), strategy="tree_search",
                 executor=LocalThreadExecutor(max_workers=1))  # sequential -> deterministic
    eng.run("Durable demo problem", config={"k": 4, "max_depth": 1}, problem_id=PID,
            on_event=lambda e: print(f"  [{e.kind}] {e.message}"))


def phase_resume() -> dict:
    from got.engine import Engine
    from got.executor.local import LocalThreadExecutor
    eng = Engine(root_dir=RUN_ROOT, harness="mock", strategy="tree_search",
                 executor=LocalThreadExecutor(max_workers=1))
    return eng.run("Durable demo problem", config={"k": 4, "max_depth": 1},
                   problem_id=PID, resume=True,
                   on_event=lambda e: print(f"  [{e.kind}] {e.message}"))


def orchestrate() -> int:
    import shutil
    shutil.rmtree(RUN_ROOT, ignore_errors=True)

    print("── Phase 1: run until it crashes ──────────────────────────")
    p1 = subprocess.run([sys.executable, __file__, "crash"], cwd=str(ROOT))
    assert p1.returncode != 0, "expected the worker to crash (non-zero exit)"
    committed = _count_explore_commits()
    print(f"  → survived on disk after crash: {committed} explore node(s) committed\n")
    assert committed >= 1, "no nodes survived the crash"

    print("── Phase 2: resume from git ───────────────────────────────")
    p2 = subprocess.run([sys.executable, __file__, "resume"], cwd=str(ROOT),
                        capture_output=True, text=True)
    print(p2.stdout, end="")
    resumed = p2.stdout.count("resumed")
    assert p2.returncode == 0, f"resume failed:\n{p2.stderr}"
    assert resumed >= 1, "resume did not reuse any committed node"
    assert "done" in p2.stdout.lower()
    print(f"\n✅ PASS — crashed mid-run, {resumed} node(s) reused from git, run completed.")
    return 0


def _count_explore_commits() -> int:
    from got.repo import ThoughtRepo
    from got.gitcmd import git
    repo = ThoughtRepo(RUN_ROOT, PID)
    out = git(repo.root, "branch", "--list", "explore/*", check=False)
    return out.count("explore/")


if __name__ == "__main__":
    mode = sys.argv[1] if len(sys.argv) > 1 else "orchestrate"
    if mode == "crash":
        phase_crash()
    elif mode == "resume":
        phase_resume()
    else:
        raise SystemExit(orchestrate())
