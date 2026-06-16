"""01 — a single durable agent. Run twice: the second run resumes from the checkpoint
and does NOT re-invoke the model (delete runs/ex01.json to force a fresh run)."""
import asyncio

from _common import log, pick_backend

from orchestra import Agent, Delta, LocalCheckpointRuntime, Sequential, State, Workflow


class TaskState(State):
    task: str
    plan: str = ""


class PlanDelta(Delta):
    writes = {"plan"}
    plan: str


async def main():
    planner = Agent("planner", pick_backend(), input_schema=TaskState,
                    output_schema=PlanDelta,
                    instruction="You are a planner. Produce a short execution plan for the task.")
    wf = Workflow(TaskState, Sequential(planner),
                  runtime=LocalCheckpointRuntime("runs/ex01.json"))
    out = await wf.run(TaskState(task="Build a CLI that converts CSV to JSON"), on_event=log)
    print("\nplan:", out.plan)
    print("ledger entries:", len(wf.ledger))


if __name__ == "__main__":
    asyncio.run(main())
