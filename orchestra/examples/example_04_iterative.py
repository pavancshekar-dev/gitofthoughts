"""04 — IterativeRefinement: coder -> reviewer loop until the reviewer approves."""
import asyncio

from _common import log, pick_backend

from orchestra import (Agent, Delta, IterativeRefinement, LocalCheckpointRuntime,
                       State, Workflow)
from orchestra.backends.agents import MockBackend


class TaskState(State):
    task: str
    code: str = ""
    review: str = ""
    approved: bool = False
    iteration: int = 0


class CodeDelta(Delta):
    writes = {"code", "iteration"}
    code: str
    iteration: int


class ReviewDelta(Delta):
    writes = {"review", "approved"}
    review: str
    approved: bool


async def main():
    be = pick_backend()
    # for the offline mock, make the reviewer approve on the 2nd pass so the loop ends
    state = {"n": 0}

    def mock_review(prompt, schema):
        state["n"] += 1
        return {"review": "looks good" if state["n"] >= 2 else "needs work",
                "approved": state["n"] >= 2}

    reviewer_be = be if not isinstance(be, MockBackend) else MockBackend(mock_review)
    loop = IterativeRefinement(
        Agent("coder", be, input_schema=TaskState, output_schema=CodeDelta,
              instruction="Write/refine the code addressing the latest review."),
        Agent("reviewer", reviewer_be, input_schema=TaskState, output_schema=ReviewDelta,
              instruction="Review the code; set approved=true only if correct."),
        converge=lambda s: s.approved, max_iterations=5)
    wf = Workflow(TaskState, loop, runtime=LocalCheckpointRuntime("runs/ex04.json"))
    out = await wf.run(TaskState(task="implement fibonacci"), on_event=log)
    print(f"\napproved={out.approved} after iteration {out.iteration}")


if __name__ == "__main__":
    asyncio.run(main())
