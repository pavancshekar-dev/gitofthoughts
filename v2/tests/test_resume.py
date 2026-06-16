"""Git-backed durable resume: a restarted run reuses already-committed nodes."""
import threading

from got.executor.local import LocalThreadExecutor
from got.harness.mock import MockHarness
from got.repo import ThoughtRepo
from got.schema import Node, NodeKind, NodeResult, NodeTask


def _children(k):
    return [Node(id=f"n{i}", kind=NodeKind.explore, parent_ids=["root"],
                 task=NodeTask(prompt="p", extra={"angle": f"a{i}"}))
            for i in range(k)]


class CountingHarness:
    """Wraps mock; records which node ids it actually executed."""
    name = "counting"
    auto_commits = False
    available = True

    def __init__(self):
        self.called: list[str] = []
        self._lock = threading.Lock()
        self._mock = MockHarness()

    def run(self, task, workdir):
        with self._lock:
            self.called.append(task.extra.get("angle"))
        return self._mock.run(task, workdir)


def test_resume_reuses_all_committed_nodes(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    # pass 1: commit everything
    first = LocalThreadExecutor().run_nodes(r, root, _children(4), MockHarness())
    shas = {n.id: n.commit_sha for n in first}
    assert all(shas.values())

    # pass 2 with resume: nothing should re-execute, shas identical
    counter = CountingHarness()
    ex = LocalThreadExecutor(resume=True)
    second = ex.run_nodes(r, root, _children(4), counter)
    assert counter.called == []                      # zero re-invocations
    assert {n.id: n.commit_sha for n in second} == shas
    assert all(n.status.value == "done" for n in second)
    assert all(n.result and n.result.score > 0 for n in second)  # results reloaded


def test_resume_only_reruns_missing_nodes(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")

    class HalfFail:
        name = "half"
        auto_commits = False
        available = True

        def run(self, task, workdir):
            angle = task.extra.get("angle")
            if angle in ("a1", "a3"):
                raise RuntimeError("crash")
            (workdir / "a.md").write_text("ok")
            return NodeResult(ok=True, text=angle, score=0.7, harness=self.name)

    LocalThreadExecutor().run_nodes(r, root, _children(4), HalfFail())
    # a0,a2 committed; a1,a3 failed (no commit)

    counter = CountingHarness()
    LocalThreadExecutor(resume=True).run_nodes(r, root, _children(4), counter)
    # only the previously-failed nodes are re-executed
    assert sorted(counter.called) == ["a1", "a3"]


def test_resume_off_by_default_reruns(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("q")
    LocalThreadExecutor().run_nodes(r, root, _children(2), MockHarness())
    counter = CountingHarness()
    LocalThreadExecutor(resume=False).run_nodes(r, root, _children(2), counter)
    assert len(counter.called) == 2                  # no resume -> re-runs
