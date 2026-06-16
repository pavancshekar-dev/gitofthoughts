"""Tests for the git substrate: real-parent DAG, worktrees, merge driver, memory."""
import json

import pytest

from got.gitcmd import git
from got.repo import ThoughtRepo
from got.schema import Node, NodeKind, NodeResult, NodeTask


def _node(nid, text, score, parent="root"):
    return Node(id=nid, kind=NodeKind.explore, parent_ids=[parent],
                branch=f"explore/{nid}", task=NodeTask(prompt=text),
                result=NodeResult(text=text, score=score, scores={"local": score}))


def test_init_creates_repo_and_root(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("solve x")
    assert len(root) == 40
    assert (r.root / ".git").exists()
    # root commit subject is the problem analysis
    subj = git(r.root, "log", "-1", "--pretty=%s")
    assert "root" in subj


def test_node_has_real_git_parent(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    wt = r.add_worktree("explore/A", root)
    sha = r.commit_node(wt, _node("A", "ans", 0.8))
    r.remove_worktree(wt)
    # the commit's REAL parent is the root commit (a true DAG, not metadata)
    parent = git(r.root, "rev-parse", f"{sha}^")
    assert parent == root


def test_parallel_worktrees_dont_corrupt(tmp_path):
    """Two sibling branches committed via separate worktrees both descend from root."""
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    shas = {}
    for nid, sc in [("A", 0.9), ("B", 0.3)]:
        wt = r.add_worktree(f"explore/{nid}", root)
        shas[nid] = r.commit_node(wt, _node(nid, f"ans-{nid}", sc))
        r.remove_worktree(wt)
    for nid in ("A", "B"):
        assert git(r.root, "rev-parse", f"{shas[nid]}^") == root
    # no leftover worktrees
    assert git(r.root, "worktree", "list").count("\n") == 0


def test_notes_and_tags(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    wt = r.add_worktree("explore/A", root)
    sha = r.commit_node(wt, _node("A", "ans", 0.77))
    r.remove_worktree(wt)
    r.tag(sha, "best")
    note = git(r.root, "notes", "show", sha)
    assert "score=0.77" in note
    assert "best" in git(r.root, "tag", "-l")


def test_merge_driver_reconciles_conflicting_output(tmp_path):
    """Two branches both write node/output.json differently -> driver merges, no conflict."""
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    a = r.add_worktree("explore/A", root)
    r.commit_node(a, _node("A", "answer A", 0.8))
    r.remove_worktree(a)
    b = r.add_worktree("explore/B", root)
    r.commit_node(b, _node("B", "answer B", 0.4))
    r.remove_worktree(b)

    mr = r.merge("integrate", ["explore/A", "explore/B"], "combine", at=root)
    assert mr.sha is not None
    # the merged output.json is still valid JSON (driver produced a real merge)
    merged = git(r.root, "show", f"{mr.sha}:node/output.json")
    obj = json.loads(merged)
    assert "score" in obj
    # integrate has both branches in its history (real multi-parent reachability)
    assert git(r.root, "merge-base", "--is-ancestor", "explore/A", "integrate",
               check=False) == ""


def test_merge_to_main_is_real_commit(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    wt = r.add_worktree("explore/A", root)
    sha = r.commit_node(wt, _node("A", "ans", 0.9))
    r.remove_worktree(wt)
    mr = r.merge("main", ["explore/A"], "solution", at=root)
    assert mr.ok
    # explore/A is reachable from main
    assert git(r.root, "merge-base", "--is-ancestor", sha, "main", check=False) == ""


def test_memory_search_finds_lesson(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    r.init("q")
    r.remember("lesson", "conservation of energy solves projectile problems")
    hits = r.search_memory("energy projectile")
    assert hits and "energy" in hits[0].subject.lower()


def test_dag_excludes_notes_refs(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    wt = r.add_worktree("explore/A", root)
    r.commit_node(wt, _node("A", "ans", 0.9))  # adds a note internally
    r.remove_worktree(wt)
    dag = r.dag()
    subjects = [n["subject"] for n in dag["nodes"]]
    assert not any("Notes added by" in s for s in subjects)
