"""The generic CommandHarness drives an arbitrary external CLI agent."""
from pathlib import Path

from got.executor.base import run_one
from got.gitcmd import git
from got.harness import list_harnesses
from got.harness.command import CommandHarness, parse_result
from got.repo import ThoughtRepo
from got.schema import Node, NodeKind, NodeTask

FAKE = str(Path(__file__).parent / "fake_agent.sh")


def test_parse_got_result_line():
    res = parse_result('blah\nGOT_RESULT: {"answer": "x", "confidence": 0.9}', "h")
    assert res.structured["answer"] == "x"
    assert abs(res.score - 0.9) < 1e-6


def test_parse_falls_back_to_last_line():
    res = parse_result("step 1\nstep 2\nthe answer is 7", "h")
    assert res.structured["answer"] == "the answer is 7"
    assert res.score == 0.5


def test_command_harness_runs_external_agent_and_commits(tmp_path):
    r = ThoughtRepo(tmp_path, "p")
    root = r.init("Implement feature X")
    h = CommandHarness("fake", [FAKE, "{prompt}"])
    assert h.available
    node = Node(id="n0", kind=NodeKind.explore, parent_ids=["root"],
                task=NodeTask(prompt="do the thing", extra={"angle": "approach A"}))
    done = run_one(r, node, h, root)
    assert done.status.value == "done"
    assert done.result.structured["answer"] == "done-42"
    assert abs(done.result.score - 0.88) < 1e-6
    # the agent's file edits were captured by the framework's commit
    tree = git(r.root, "show", "--name-only", "--format=", done.commit_sha)
    assert "implemented.txt" in tree and "src/feature.py" in tree


def test_unavailable_adapters_register_but_flag_unavailable():
    names = {h["name"]: h for h in list_harnesses()}
    assert names["mock"]["available"] is True
    # aider/openhands/codex registered even if their CLI isn't installed
    assert "aider" in names and "openhands" in names and "codex" in names
