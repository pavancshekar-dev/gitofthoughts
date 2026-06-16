"""v0.1 test suite — runs offline with MockBackend (no LLM, no network)."""
import asyncio
import tempfile

import pytest

from orchestra import (
    Agent, Delta, IterativeRefinement, LocalCheckpointRuntime, Parallel,
    Sequential, State, Workflow,
)
from orchestra.backends.agents import MockBackend
from orchestra.state import Ledger


# ---- fixtures: a tiny coding-task domain ----
class TaskState(State):
    task: str
    plan: str = ""
    code: str = ""
    review: str = ""
    approved: bool = False
    iteration: int = 0


class PlanDelta(Delta):
    writes = {"plan"}
    plan: str


class CodeDelta(Delta):
    writes = {"code", "iteration"}
    code: str
    iteration: int


class ReviewDelta(Delta):
    writes = {"review", "approved"}
    review: str
    approved: bool


class ResearchDelta(Delta):
    writes = {"plan"}
    plan: str


def agent(name, schema, responder=None):
    return Agent(name, MockBackend(responder), input_schema=TaskState, output_schema=schema)


# ---- state / delta / ledger ----
def test_state_apply_is_immutable():
    s = TaskState(task="x")
    s2 = s.apply(PlanDelta(plan="P"))
    assert s.plan == "" and s2.plan == "P" and s2.task == "x"


def test_ledger_fold_and_timetravel():
    s0 = TaskState(task="x")
    led = Ledger(s0)
    led.append("a", PlanDelta(plan="P"))
    led.append("b", CodeDelta(code="C", iteration=1))
    assert led.current_state().plan == "P"
    assert led.current_state().code == "C"
    assert led.state_at(1).code == ""  # before the code delta


def test_delta_requires_writes():
    with pytest.raises(TypeError):
        class Bad(Delta):  # no writes
            x: int


# ---- composition ----
async def _run(wf, init):
    return await wf.run(init)


def test_sequential_threads_state():
    plan = agent("plan", PlanDelta, lambda p, s: {"plan": "do X"})
    code = agent("code", CodeDelta, lambda p, s: {"code": "print(1)", "iteration": 1})
    wf = Workflow(TaskState, Sequential(plan, code),
                  runtime=LocalCheckpointRuntime(tempfile.mktemp()))
    out = asyncio.run(_run(wf, TaskState(task="t")))
    assert out.plan == "do X" and out.code == "print(1)"


def test_parallel_disjoint_merges():
    a = agent("a", PlanDelta, lambda p, s: {"plan": "P"})
    b = agent("b", CodeDelta, lambda p, s: {"code": "C", "iteration": 1})
    wf = Workflow(TaskState, Parallel(a, b),
                  runtime=LocalCheckpointRuntime(tempfile.mktemp()))
    out = asyncio.run(_run(wf, TaskState(task="t")))
    assert out.plan == "P" and out.code == "C"


def test_parallel_write_conflict_rejected_at_construction():
    a = agent("a", PlanDelta)
    b = agent("b", ResearchDelta)  # also writes 'plan'
    with pytest.raises(ValueError):
        Parallel(a, b)


def test_iterative_refinement_converges():
    calls = {"n": 0}

    def coder(p, s):
        calls["n"] += 1
        return {"code": f"v{calls['n']}", "iteration": calls["n"]}

    def reviewer(p, s):
        # approve on 2nd iteration
        return {"review": "ok", "approved": calls["n"] >= 2}

    loop = IterativeRefinement(
        agent("coder", CodeDelta, coder),
        agent("reviewer", ReviewDelta, reviewer),
        converge=lambda st: st.approved, max_iterations=5)
    wf = Workflow(TaskState, loop, runtime=LocalCheckpointRuntime(tempfile.mktemp()))
    out = asyncio.run(_run(wf, TaskState(task="t")))
    assert out.approved and out.iteration == 2


def test_static_analysis_catches_unknown_field():
    class GhostDelta(Delta):
        writes = {"nonexistent"}
        nonexistent: str
    with pytest.raises(TypeError):
        Workflow(TaskState, agent("g", GhostDelta))


# ---- durability / crash-resume ----
def test_durable_replay_skips_recompute():
    calls = {"n": 0}

    def coder(p, s):
        calls["n"] += 1
        return {"code": "C", "iteration": 1}

    ckpt = tempfile.mktemp()
    rt1 = LocalCheckpointRuntime(ckpt)
    wf1 = Workflow(TaskState, Sequential(agent("coder", CodeDelta, coder)), runtime=rt1)
    asyncio.run(_run(wf1, TaskState(task="t")))
    assert calls["n"] == 1
    # new runtime from the SAME checkpoint file = resume; agent must NOT re-run
    rt2 = LocalCheckpointRuntime(ckpt)
    wf2 = Workflow(TaskState, Sequential(agent("coder", CodeDelta, coder)), runtime=rt2)
    out = asyncio.run(_run(wf2, TaskState(task="t")))
    assert calls["n"] == 1  # cached, not recomputed
    assert out.code == "C"


def test_composite_nesting():
    # Pattern inside Pattern inside Pattern — turtles all the way down
    inner = Parallel(agent("a", PlanDelta, lambda p, s: {"plan": "P"}),
                     agent("b", CodeDelta, lambda p, s: {"code": "C", "iteration": 1}))
    outer = Sequential(inner, agent("rev", ReviewDelta,
                                    lambda p, s: {"review": "r", "approved": True}))
    wf = Workflow(TaskState, outer, runtime=LocalCheckpointRuntime(tempfile.mktemp()))
    out = asyncio.run(_run(wf, TaskState(task="t")))
    assert out.plan == "P" and out.code == "C" and out.approved
