"""02 — the spec's hello world: planner -> coder, durable, typed, ~20 lines of user code."""
import asyncio

from _common import log, pick_backend

from orchestra import Agent, Delta, LocalCheckpointRuntime, Sequential, State, Workflow


class TaskState(State):
    task: str
    plan: str = ""
    code: str = ""


class PlanDelta(Delta):
    writes = {"plan"}
    plan: str


class CodeDelta(Delta):
    writes = {"code"}
    code: str


async def main():
    be = pick_backend()
    planner = Agent("planner", be, input_schema=TaskState, output_schema=PlanDelta,
                    instruction="Plan the implementation in 3 bullet steps.")
    coder = Agent("coder", be, input_schema=TaskState, output_schema=CodeDelta,
                  instruction="Given the plan, write the Python code.")
    wf = Workflow(TaskState, Sequential(planner, coder),
                  runtime=LocalCheckpointRuntime("runs/ex02.json"))
    out = await wf.run(TaskState(task="Build a CLI for word-count"), on_event=log)
    print("\nplan:", out.plan[:160])
    print("code:", out.code[:200])


if __name__ == "__main__":
    asyncio.run(main())
