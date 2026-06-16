"""Battle-test edge cases: driver actually runs, conflict-heavy merges,
total failure, deep trees, high concurrency."""
import json

from got.engine import Engine
from got.executor.local import LocalThreadExecutor
from got.gitcmd import git, git_ok
from got.repo import ThoughtRepo
from got.schema import Node, NodeKind, NodeResult, NodeTask


def _node(nid, text, score):
    return Node(id=nid, kind=NodeKind.explore, parent_ids=["root"],
                branch=f"explore/{nid}", task=NodeTask(prompt=text),
                result=NodeResult(text=text, score=score, scores={"local": score}))


def test_merge_driver_actually_runs_and_averages(tmp_path):
    """If the driver runs, the merged output.json score is the AVERAGE of the two
    (a plain `-X theirs` would just pick one). Proves git invoked our driver."""
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    for nid, sc in [("A", 0.8), ("B", 0.4)]:
        wt = r.add_worktree(f"explore/{nid}", root)
        r.commit_node(wt, _node(nid, f"ans-{nid}", sc))
        r.remove_worktree(wt)
    mr = r.merge("integrate", ["explore/A", "explore/B"], "combine", at=root)
    merged = json.loads(git(r.root, "show", f"{mr.sha}:node/output.json"))
    assert abs(merged["score"] - 0.6) < 1e-6      # (0.8 + 0.4) / 2 -> driver ran


def test_conflict_heavy_dag_still_integrates(tmp_path):
    eng = Engine(root_dir=tmp_path, harness="mock", strategy="workflow_dag")
    out = eng.run("X", config={"subtasks": [f"part {i}" for i in range(5)]})
    r = ThoughtRepo(tmp_path, out["problem_id"])
    # main holds a valid merged result and the repo is internally consistent
    merged = git(r.root, "show", "main:node/output.json")
    json.loads(merged)
    assert git_ok(r.root, "fsck", "--no-progress")
    assert "solution" in git(r.root, "tag", "-l")


def test_all_nodes_fail_is_graceful(tmp_path):
    class Boom:
        name = "boom"; auto_commits = False; available = True
        def run(self, task, workdir):
            raise RuntimeError("nope")
    eng = Engine(root_dir=tmp_path, harness=Boom(), strategy="tree_search")
    out = eng.run("Q", config={"k": 3, "max_depth": 1})
    assert out["n_nodes"] == 3
    r = ThoughtRepo(tmp_path, out["problem_id"])
    assert git(r.root, "worktree", "list").count("\n") == 0   # no dangling worktrees


def test_k1_single_node(tmp_path):
    eng = Engine(root_dir=tmp_path, harness="mock", strategy="tree_search")
    out = eng.run("What is 8*8?", config={"k": 1, "max_depth": 1, "gold": "64"})
    assert out["best_answer"] == "64"


def test_deep_tree_depth3(tmp_path):
    eng = Engine(root_dir=tmp_path, harness="mock", strategy="tree_search")
    out = eng.run("explore deeply", config={"k": 3, "max_depth": 3})
    branches = git(ThoughtRepo(tmp_path, out["problem_id"]).root,
                   "branch", "--list", "explore/*")
    assert "explore/d0n0" in branches          # depth-0 frontier explored
    assert out["solution_sha"]                 # converged + merged a winner


def test_high_concurrency_no_corruption(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    from got.harness.mock import MockHarness
    nodes = [Node(id=f"n{i}", kind=NodeKind.explore, parent_ids=["root"],
                  task=NodeTask(prompt="p", extra={"angle": f"a{i}"})) for i in range(8)]
    ran = LocalThreadExecutor(max_workers=8).run_nodes(r, root, nodes, MockHarness())
    assert all(n.commit_sha for n in ran)
    assert git_ok(r.root, "fsck", "--no-progress")          # object store intact
    assert git(r.root, "branch", "--list", "explore/*").count("explore/") == 8
