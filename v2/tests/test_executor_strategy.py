"""Tests for the executor (concurrent worktrees) and strategies (end-to-end)."""
import threading

from got.executor.local import LocalThreadExecutor
from got.engine import Engine
from got.gitcmd import git
from got.harness.base import AgentHarness, register_harness
from got.repo import ThoughtRepo
from got.schema import Node, NodeKind, NodeResult, NodeTask


def _children(k):
    return [Node(id=f"n{i}", kind=NodeKind.explore, parent_ids=["root"],
                 task=NodeTask(prompt="p", extra={"angle": f"a{i}"}))
            for i in range(k)]


def test_executor_runs_all_children_with_real_parents(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    ex = LocalThreadExecutor(max_workers=4)
    from got.harness.mock import MockHarness
    nodes = ex.run_nodes(r, root, _children(5), MockHarness())
    assert len(nodes) == 5
    for n in nodes:
        assert n.commit_sha and n.result and n.result.ok
        assert git(r.root, "rev-parse", f"{n.commit_sha}^") == root
    # each child got its own branch
    branches = git(r.root, "branch", "--list", "explore/*")
    assert branches.count("explore/") == 5


def test_executor_actually_runs_concurrently(tmp_path):
    """A harness that blocks until N are in-flight proves real parallelism."""
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    barrier = threading.Barrier(3, timeout=10)

    class BarrierHarness:
        name = "barrier"
        auto_commits = False
        available = True

        def run(self, task, workdir):
            barrier.wait()  # only returns if 3 run at once
            (workdir / "a.md").write_text("x")
            return NodeResult(ok=True, text="ok", score=0.5)

    nodes = LocalThreadExecutor(max_workers=3).run_nodes(
        r, root, _children(3), BarrierHarness())
    assert all(n.result.ok for n in nodes)  # barrier didn't time out -> concurrent


def test_tree_search_picks_best_and_merges(tmp_path):
    eng = Engine(root_dir=tmp_path, harness="mock", strategy="tree_search")
    out = eng.run("What is 6 * 7?", config={"k": 4, "max_depth": 1, "gold": "42"})
    assert out["best_answer"] == "42"
    assert out["best_score"] >= 0.9
    # a solution tag exists and main has the answer
    r = ThoughtRepo(tmp_path, out["problem_id"])
    assert "solution" in git(r.root, "tag", "-l")
    assert "best" in git(r.root, "tag", "-l")


def test_workflow_dag_decomposes_into_feat_branches(tmp_path):
    eng = Engine(root_dir=tmp_path, harness="mock", strategy="workflow_dag")
    out = eng.run("Build a thing", config={"subtasks": ["part a", "part b", "part c"]})
    r = ThoughtRepo(tmp_path, out["problem_id"])
    feats = git(r.root, "branch", "--list", "feat/*")
    assert feats.count("feat/") == 3
    assert "solution" in git(r.root, "tag", "-l")


def test_failed_harness_becomes_failed_node(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")

    class BoomHarness:
        name = "boom"
        auto_commits = False
        available = True

        def run(self, task, workdir):
            raise RuntimeError("kaboom")

    nodes = LocalThreadExecutor().run_nodes(r, root, _children(2), BoomHarness())
    assert all(n.status.value == "failed" for n in nodes)
    # no worktrees left dangling even on failure
    assert git(r.root, "worktree", "list").count("\n") == 0
